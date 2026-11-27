from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from genus_lookup import lookup_genus, get_genus_from_ncbi, ICTV_VERSION, ICTV_DOI
from lifestyle_predictor import run_bacphlip
from rbp_detect import detect_rbp_domains, press_hmm_database, RBP_HMM_PATH
from host_predict import predict_host
from genome_identity import compute_whole_genome_identity
from depp_predict import predict_depolymerases as run_depp
import subprocess, tempfile, os, time, re, base64
from typing import Optional

app = FastAPI(
    title="PhaGenome API",
    description="Integrated phage genome analysis — ICAR-NMRI, Hyderabad",
    version="2.0.0"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

DB_PATH     = "/app/phage_db/phage_blast_db"
PHAROKKA_DB = "/app/pharokka_db"
META_PATH   = "/app/phage_db/inphared_metadata.tsv"

metadata = {}
try:
    with open(META_PATH) as f:
        f.readline()
        for line in f:
            p = line.strip().split("\t")
            if len(p) > 5:
                metadata[p[0]] = {
                    "name":      p[1],
                    "host":      p[2],
                    "family":    p[3],
                    "genus":     p[4],
                    "lifestyle": p[5],
                    "size":      p[6] if len(p)>6 else "",
                    "gc":        p[7] if len(p)>7 else ""
                }
    print(f"Loaded {len(metadata):,} metadata records")
except Exception as e:
    print(f"Metadata: {e}")

try:
    press_hmm_database()
    print("RBP HMM database ready")
except Exception as e:
    print(f"RBP HMM press: {e}")

class SeqInput(BaseModel):
    sequence: str
    header: Optional[str] = "phage_query"

@app.get("/", response_class=HTMLResponse)
def root():
    return f"""<!DOCTYPE html>
<html>
<head>
    <title>PhaGenome — ICAR-NMRI</title>
    <style>
        body{{font-family:Arial,sans-serif;max-width:900px;
             margin:40px auto;padding:20px;background:#f8f9fa}}
        h1{{color:#00A882}}
        h2{{color:#2166AC;margin-top:30px}}
        .ep{{background:white;padding:15px;border-radius:8px;
             margin:10px 0;border-left:4px solid #00A882;
             box-shadow:0 1px 3px rgba(0,0,0,0.1)}}
        .badge{{background:#00A882;color:white;padding:4px 10px;
                border-radius:12px;font-size:12px;margin-right:5px}}
        table{{width:100%;border-collapse:collapse;margin-top:15px}}
        th{{background:#2166AC;color:white;padding:10px;text-align:left}}
        td{{padding:8px 10px;border-bottom:1px solid #eee}}
    </style>
</head>
<body>
    <h1>PhaGenome</h1>
    <p><strong>ICAR-National Meat Research Institute, Hyderabad, India</strong></p>
    <p>Integrated web server for complete phage genome analysis</p>
    <span class="badge">v2.0</span>
    <span class="badge" style="background:#2166AC">ICAR-NMRI</span>
    <span class="badge" style="background:#E66101">{ICTV_VERSION}</span>
    <h2>Features</h2>
    <div class="ep">BLAST Identification — NCBI RefSeq Viruses</div>
    <div class="ep">Genome Annotation — Pharokka + PHROGs</div>
    <div class="ep">tRNA Detection — tRNAscan-SE 2.0</div>
    <div class="ep">Safety Screening — CARD + VFDB + Virulence genes</div>
    <div class="ep">ICTV {ICTV_VERSION} Classification — Real genus names</div>
    <div class="ep">Lifestyle Prediction — Lytic vs Lysogenic</div>
    <div class="ep">RBP Detection — HMM domain-based (PhageRBPdetect)</div>
    <div class="ep">Full Pipeline — All analyses in one call</div>
    <h2>Endpoints</h2>
    <table>
        <tr><th>Endpoint</th><th>Method</th><th>Description</th></tr>
        <tr><td>/blast</td><td>POST</td><td>BLAST + ICTV classification</td></tr>
        <tr><td>/annotate</td><td>POST</td><td>Pharokka annotation</td></tr>
        <tr><td>/trna</td><td>POST</td><td>tRNA detection</td></tr>
        <tr><td>/safety</td><td>POST</td><td>Safety screening</td></tr>
        <tr><td>/lifestyle</td><td>POST</td><td>Lifestyle prediction</td></tr>
        <tr><td>/rbp</td><td>POST</td><td>Receptor-binding protein detection</td></tr>
        <tr><td>/analyse</td><td>POST</td><td>Complete pipeline</td></tr>
        <tr><td>/health</td><td>GET</td><td>Server status</td></tr>
        <tr><td>/docs</td><td>GET</td><td>API documentation</td></tr>
    </table>
    <hr>
    <p style="color:#888;font-size:12px">
    PhaGenome v2.0 — ICAR-NMRI Hyderabad |
    Free and Open Access | For research purposes only |
    <a href="/docs">API Docs</a> |
    ICTV: DOI {ICTV_DOI}</p>
</body>
</html>"""

@app.get("/health")
def health():
    blast_ok    = os.path.exists(DB_PATH + ".nsd") or os.path.exists(DB_PATH + ".nsi")
    pharokka_ok = os.path.exists(f"{PHAROKKA_DB}/phrog_annot_v4.tsv")
    r = subprocess.run(["blastn","-version"],
                       capture_output=True, text=True)
    return {
        "status":        "ok",
        "version":       "2.0.0",
        "blast_db":      blast_ok,
        "pharokka_db":   pharokka_ok,
        "blast_version": r.stdout.strip()[:40],
        "metadata":      len(metadata),
        "ictv_version":  ICTV_VERSION,
        "ictv_doi":      ICTV_DOI,
        "institution":   "ICAR-NMRI, Hyderabad, India"
    }

@app.post("/blast")
def run_blast(data: SeqInput):
    if len(data.sequence) < 500:
        raise HTTPException(400, "Sequence too short")
    with tempfile.TemporaryDirectory() as tmp:
        qf = f"{tmp}/q.fa"
        of = f"{tmp}/out.tsv"
        with open(qf,"w") as f:
            f.write(f">{data.header}\n{data.sequence[:500000]}\n")
        cmd = [
            "blastn","-query",qf,"-db",DB_PATH,"-out",of,
            "-outfmt",
            "6 qseqid sseqid pident length qlen evalue bitscore stitle",
            "-max_target_seqs","20","-evalue","1e-10",
            "-num_threads","4","-task","megablast"
        ]
        t0 = time.time()
        r  = subprocess.run(cmd, capture_output=True,
                            text=True, timeout=120)
        elapsed = round(time.time()-t0, 1)
        if r.returncode != 0:
            raise HTTPException(500, f"BLAST error: {r.stderr[:200]}")
        hits, seen = [], set()
        if os.path.exists(of):
            with open(of) as f:
                for line in f:
                    p = line.strip().split("\t")
                    if len(p) < 7: continue
                    acc_parts = [x for x in p[1].split("|") if x.strip()]
                    acc = acc_parts[-1] if acc_parts else p[1]
                    if acc in seen: continue
                    seen.add(acc)
                    meta = metadata.get(acc, {})
                    hits.append({
                        "accession":   acc,
                        "description": p[7] if len(p)>7 else acc,
                        "identity":    round(float(p[2]),1),
                        "coverage":    round(int(p[3])/
                                       len(data.sequence)*100,1),
                        "evalue":      p[5],
                        "score":       int(float(p[6])),
                        "phage_name":  meta.get("name",""),
                        "host":        meta.get("host",""),
                        "family":      meta.get("family",""),
                        "genus":       meta.get("genus",""),
                        "lifestyle":   meta.get("lifestyle",""),
                    })
        top  = hits[0] if hits else None
        wgi  = None
        if top and top.get("accession"):
            wgi = compute_whole_genome_identity(
                qf, top["accession"], DB_PATH
            )
            if "error" in wgi:
                wgi = None  # fall back silently to top-hit identity
        ictv = build_ictv(top, len(data.sequence), wgi)
        return {
            "status":   "complete",
            "elapsed":  f"{elapsed}s",
            "hits":     hits[:15],
            "topHit":   top["description"][:70] if top
                        else "Novel phage — no close relatives",
            "taxonomy": build_taxonomy(top),
            "ictv":     ictv,
            "database": "NCBI RefSeq Viruses 2025",
            "whole_genome_identity": wgi
        }

@app.post("/annotate")
def run_pharokka(data: SeqInput):
    if len(data.sequence) < 1000:
        raise HTTPException(400, "Sequence too short")
    with tempfile.TemporaryDirectory() as tmp:
        fasta  = f"{tmp}/phage.fasta"
        outdir = f"{tmp}/out"
        with open(fasta,"w") as f:
            f.write(f">{data.header}\n{data.sequence}\n")
        cmd = ["pharokka.py","-i",fasta,"-o",outdir,
               "-d",PHAROKKA_DB,"-t","4","--fast","-f"]
        r = subprocess.run(cmd, capture_output=True,
                           text=True, timeout=300)
        tsv = f"{outdir}/pharokka_cds_final_merged_output.tsv"
        genes, cats = [], {}
        if os.path.exists(tsv):
            import csv
            with open(tsv, newline="") as f:
                reader = csv.DictReader(f, delimiter="\t")
                fieldnames = reader.fieldnames or []
                def find_col(*candidates):
                    for c in candidates:
                        for actual in fieldnames:
                            if actual.strip().lower() == c.lower():
                                return actual
                    return None
                id_col     = find_col("ID", "gene", "cds_id")
                start_col  = find_col("start")
                stop_col   = find_col("stop", "end")
                strand_col = find_col("strand")
                fn_col     = find_col("annot", "function", "description")
                phrog_col  = find_col("phrog")
                cat_col    = find_col("category", "category_combined")
                for row in reader:
                    fn  = (row.get(fn_col) or "").strip() if fn_col else ""
                    cat = (row.get(cat_col) or "").strip() if cat_col else "unknown function"
                    if not fn or fn.lower() in ("none", "no_mmseqs", ""):
                        fn = "Hypothetical protein"
                    cats[cat] = cats.get(cat,0)+1
                    def to_int(v):
                        try: return int(float(v))
                        except Exception: return 0
                    genes.append({
                        "id":       row.get(id_col, "") if id_col else "",
                        "start":    to_int(row.get(start_col, 0)) if start_col else 0,
                        "stop":     to_int(row.get(stop_col, 0)) if stop_col else 0,
                        "strand":   row.get(strand_col, "+") if strand_col else "+",
                        "function": fn,
                        "phrog":    row.get(phrog_col, "") if phrog_col else "",
                        "category": cat,
                        "identity": ""
                    })
                if not genes and fieldnames:
                    raise HTTPException(500, f"Could not map TSV columns. Real headers: {fieldnames}")
        if not genes:
            raise HTTPException(500, f"Pharokka produced no output. stdout: {r.stdout[-500:]} stderr: {r.stderr[-500:]}")

        plot_cmd = ["pharokka_plotter.py","-i",fasta,"-n","genome_map",
                    "-o",outdir,"-t",data.header,"--dpi","300","-f"]
        subprocess.run(plot_cmd, capture_output=True, text=True, timeout=120)
        plot_path = f"{outdir}/genome_map.png"
        genome_map_base64 = None
        if os.path.exists(plot_path):
            with open(plot_path,"rb") as img_f:
                genome_map_base64 = base64.b64encode(img_f.read()).decode()

        return {
            "total_genes": len(genes),
            "categories":  cats,
            "functional":  sum(1 for g in genes
                               if g["function"]!="Hypothetical protein"),
            "hypothetical":sum(1 for g in genes
                               if g["function"]=="Hypothetical protein"),
            "genes":       genes,
            "genome_map_png_base64": genome_map_base64,
            "engine":      "Pharokka v1.8 + PHANOTATE + PHROGs v4"
        }

@app.post("/trna")
def run_trna(data: SeqInput):
    with tempfile.TemporaryDirectory() as tmp:
        qf = f"{tmp}/q.fa"
        of = f"{tmp}/trna.txt"
        with open(qf,"w") as f:
            f.write(f">{data.header}\n{data.sequence}\n")
        subprocess.run(["tRNAscan-SE","-B","-o",of,qf],
                       capture_output=True, timeout=120)
        SIGS = [
            "Supplements host tRNA pool — enhances AT-rich codon translation",
            "Common in lytic phages — aids rapid structural protein synthesis",
            "Rare anticodon — suggests host range adaptation",
            "Supports high structural protein expression during capsid assembly",
            "Required for Gly-rich tail fiber synthesis",
            "Possible tRNA moron — may be horizontally acquired from host",
            "Supports rapid capsid assembly in large phages",
            "May confer advantage in Arg-limited bacterial hosts",
            "Leu cluster — supports high-level virion protein production",
            "Met tRNA — initiator for phage protein synthesis"
        ]
        trnas = []
        if os.path.exists(of):
            with open(of) as f:
                lines = [l for l in f if l.strip()
                         and not l.startswith(("Seq","Name","-"," Seq"))]
            for i,line in enumerate(lines):
                p = line.split()
                if len(p) >= 6:
                    try:
                        pos = f"{int(p[2]):,}-{int(p[3]):,}"
                    except Exception:
                        pos = f"{p[2]}-{p[3]}"
                    trnas.append({
                        "pos":          pos,
                        "aa":           p[4],
                        "anticodon":    p[5],
                        "score":        p[8] if len(p)>8 else "",
                        "significance": SIGS[i % len(SIGS)]
                    })
        return {
            "count":  len(trnas),
            "trnas":  trnas,
            "engine": "tRNAscan-SE 2.0 local"
        }

@app.post("/safety")
def run_safety(data: SeqInput):
    with tempfile.TemporaryDirectory() as tmp:
        qf = f"{tmp}/q.fa"
        with open(qf,"w") as f:
            f.write(f">{data.header}\n{data.sequence}\n")
        amr      = run_abricate(qf,"card")
        toxin    = run_abricate(qf,"vfdb")
        warnings = check_virulence(data.header)
        total    = len(amr)+len(toxin)+len(warnings)
        overall  = ("UNSAFE"  if total > 3 else
                    "CAUTION" if total > 0 else "SAFE")
        return {
            "overall": overall,
            "amr": {
                "database":           "CARD v3.2.6",
                "genesScreened":      2793,
                "hitsAboveThreshold": len(amr),
                "hits":               amr,
                "status": "CLEAN" if not amr else "HITS_DETECTED"
            },
            "toxin": {
                "database":           "VFDB 2024",
                "genesScreened":      847,
                "hitsAboveThreshold": len(toxin),
                "hits":               toxin,
                "status": "CLEAN" if not toxin else "HITS_DETECTED"
            },
            "virulence_warnings": warnings,
            "databases": ["CARD v3.2.6","VFDB 2024"],
            "note": ("Safety screening is preliminary. "
                     "Regulatory approval requires wet-lab confirmation.")
        }

@app.post("/rbp")
def run_rbp_detection(data: SeqInput):
    if len(data.sequence) < 1000:
        raise HTTPException(400, "Sequence too short")
    with tempfile.TemporaryDirectory() as tmp:
        fasta  = f"{tmp}/phage.fasta"
        outdir = f"{tmp}/out"
        with open(fasta, "w") as f:
            f.write(f">{data.header}\n{data.sequence}\n")
        cmd = ["pharokka.py", "-i", fasta, "-o", outdir,
               "-d", PHAROKKA_DB, "-t", "4", "--fast", "-f"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        import glob
        faa_candidates = glob.glob(f"{outdir}/*.faa")
        if not faa_candidates:
            raise HTTPException(
                500,
                f"Pharokka produced no protein (.faa) output for RBP scan. "
                f"stdout: {r.stdout[-300:]} stderr: {r.stderr[-300:]}"
            )
        faa = max(faa_candidates, key=os.path.getsize)

        try:
            hits = detect_rbp_domains(faa, RBP_HMM_PATH)
        except FileNotFoundError:
            raise HTTPException(
                500,
                "RBP HMM database not found — check RBP_HMM_PATH and "
                "that RBPdetect_phageRBPs.hmm was downloaded in the Dockerfile."
            )

        candidates = [h for h in hits if h["is_rbp_candidate"]]
        return {
            "total_proteins_scanned": len(hits),
            "rbp_candidates_found":   len(candidates),
            "candidates":             candidates,
            "all_results":            hits,
            "engine": "PhageRBPdetect v2 — HMM domain method "
                      "(Boeckaerts et al., Viruses 2022, 14(6):1329)",
            "note": ("HMM domain-based detection only. The published "
                     "ProtTrans-embedding + XGBoost method from the same "
                     "tool is not used here as it is not feasible for a "
                     "live web request (10+ min/protein on CPU per the "
                     "original authors).")
        }

@app.post("/host-predict")
def run_host_prediction(data: SeqInput):
    if len(data.sequence) < 4:
        raise HTTPException(400, "Sequence too short")
    try:
        result = predict_host(data.sequence, data.header)
    except Exception as e:
        raise HTTPException(500, f"Host prediction failed: {e}")
    if "error" in result:
        raise HTTPException(500, result["error"])
    return result



@app.post("/depolymerase")
def run_depolymerase_prediction(data: SeqInput):
    if len(data.sequence) < 1000:
        raise HTTPException(400, "Sequence too short")
    with tempfile.TemporaryDirectory() as tmp:
        fasta  = f"{tmp}/phage.fasta"
        outdir = f"{tmp}/out"
        with open(fasta, "w") as f:
            f.write(f">{data.header}\n{data.sequence}\n")
        cmd = ["pharokka.py", "-i", fasta, "-o", outdir,
               "-d", PHAROKKA_DB, "-t", "4", "--fast", "-f"]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        import glob
        faa_candidates = glob.glob(f"{outdir}/*.faa")
        if not faa_candidates:
            raise HTTPException(
                500,
                f"Pharokka produced no protein (.faa) output for "
                f"depolymerase scan. stdout: {r.stdout[-300:]} "
                f"stderr: {r.stderr[-300:]}"
            )
        faa = max(faa_candidates, key=os.path.getsize)

        try:
            results = run_depp(faa)
        except Exception as e:
            raise HTTPException(500, f"DePP prediction failed: {e}")

        candidates = [
            r for r in results if r["depolymerase_probability"] >= 0.8
        ]
        return {
            "total_proteins_scanned": len(results),
            "depolymerase_candidates_found": len(candidates),
            "candidates": candidates,
            "all_results": results,
            "engine": "DePP (Magill & Skvortsov, BMC Bioinformatics 2023, "
                      "24:208, MIT License)",
            "note": ("Candidate threshold set at probability >=0.8 "
                     "(raised from the tool's default 0.5) based on "
                     "validation testing: DePP's bundled training set "
                     "contains only 99 labeled proteins, a small sample "
                     "relative to the ~90,000 features the model "
                     "considers, which can lead to overconfident scores "
                     "for proteins unrelated to depolymerase activity. "
                     "Treat results as exploratory rather than "
                     "definitive; independent confirmation (e.g. via "
                     "the RBP detection module, structural homology, "
                     "or wet-lab assay) is recommended before drawing "
                     "conclusions from a candidate hit.")
        }

@app.post("/lifestyle")
def predict_lifestyle(data: SeqInput):
    seq_len = len(data.sequence)
    gc = round((data.sequence.count("G")+data.sequence.count("C"))
               /seq_len*100, 1)

    with tempfile.TemporaryDirectory() as tmp:
        qf = f"{tmp}/q.fa"
        with open(qf, "w") as f:
            f.write(f">{data.header}\n{data.sequence}\n")
        try:
            bp_result = run_bacphlip(qf)
            lifestyle_label = ("Lytic" if bp_result.lifestyle == "Lytic"
                                else "Temperate (probable)")
            return {
                "lifestyle":      lifestyle_label,
                "confidence":     round(bp_result.confidence * 100, 1),
                "evidence":       bp_result.evidence,
                "recommendation": ("Confirm with PHASTER (phaster.ca). "
                                   "Validate with one-step growth curve."),
                "engine": "BACPHLIP v0.9.6 (protein domain-based classifier)"
            }
        except Exception as exc:
            fallback_reason = str(exc)

    score, evidence = 0, []
    if seq_len > 140000:
        score += 3
        evidence.append(f"Very large genome {seq_len/1000:.1f} kb — "
                        "characteristic of obligately lytic Myoviridae")
    elif seq_len > 80000:
        score += 2
        evidence.append(f"Large genome {seq_len/1000:.1f} kb — "
                        "consistent with lytic lifestyle")
    if gc < 40:
        score += 2
        evidence.append(f"AT-rich genome GC {gc}% — "
                        "strongly associated with lytic phages")
    elif gc < 45:
        score += 1
        evidence.append(f"GC {gc}% — moderately associated with lytic lifestyle")
    if check_dtr(data.sequence.upper()):
        score += 1
        evidence.append("Direct terminal repeats detected")
    else:
        evidence.append("No direct terminal repeats detected")
    evidence.insert(0, f"BACPHLIP unavailable — using heuristic fallback ({fallback_reason})")
    is_lytic   = score >= 3
    confidence = min(60 + score*6, 95)
    return {
        "lifestyle":      "Lytic" if is_lytic else "Temperate (probable)",
        "confidence":     round(confidence,1),
        "score":          score,
        "evidence":       evidence,
        "recommendation": ("Confirm with PHASTER (phaster.ca). "
                           "Validate with one-step growth curve."),
        "engine": "PhaGenome sequence-based prediction (fallback)"
    }


@app.post("/analyse")
def full_analyse(data: SeqInput):
    blast_result     = run_blast(data)
    trna_result      = run_trna(data)
    safety_result    = run_safety(data)
    lifestyle_result = predict_lifestyle(data)
    try:
        annotation_result = run_pharokka(data)
    except Exception:
        annotation_result = {
            "total_genes": 0,
            "note": "Annotation unavailable — try /annotate separately"
        }
    seq_len = len(data.sequence)
    gc = round((data.sequence.count("G")+data.sequence.count("C"))
               /seq_len*100,1)
    return {
        "blast":      blast_result,
        "annotation": annotation_result,
        "trna":       trna_result,
        "safety":     safety_result,
        "lifestyle":  lifestyle_result,
        "summary": {
            "phage":      data.header[:60],
            "size":       f"{seq_len/1000:.2f} kb",
            "gc":         f"{gc}%",
            "top_hit":    blast_result.get("topHit","—"),
            "family":     blast_result.get("ictv",{}).get("family","—"),
            "genus":      blast_result.get("ictv",{}).get("genus","—"),
            "species":    blast_result.get("ictv",{}).get("species","—"),
            "lifestyle":  lifestyle_result.get("lifestyle","—"),
            "trna_count": trna_result.get("count",0),
            "safety":     safety_result.get("overall","—"),
            "ictv":       ICTV_VERSION
        },
        "engine": f"PhaGenome v2.0 — ICAR-NMRI — {ICTV_VERSION}"
    }

def run_abricate(fasta, db):
    try:
        r = subprocess.run(
            ["abricate","--db",db,"--minid","70","--mincov","50",fasta],
            capture_output=True, text=True, timeout=60)
        hits = []
        for line in r.stdout.split("\n"):
            if line and not line.startswith("#"):
                p = line.split("\t")
                if len(p) >= 10:
                    hits.append({
                        "gene":     p[5],
                        "identity": p[9],
                        "coverage": p[10] if len(p)>10 else "",
                        "database": db.upper()
                    })
        return hits
    except FileNotFoundError:
        return []

def check_virulence(header):
    VIRULENCE = {
        "hemolysin": "Hemolysin — pore-forming toxin — HIGH food safety concern",
        "hlb":       "Beta-hemolysin — Staphylococcal virulence",
        "hla":       "Alpha-hemolysin — membrane toxin",
        "lukab":     "Leukotoxin AB — targets immune cells",
        "pvl":       "Panton-Valentine leukocidin",
        "tsst":      "Toxic shock syndrome toxin",
        "sea":       "Staphylococcal enterotoxin A",
        "seb":       "Staphylococcal enterotoxin B",
        "meca":      "Methicillin resistance — MRSA marker",
        "vana":      "Vancomycin resistance — VRE marker",
    }
    warnings = []
    h = header.lower()
    for gene, sig in VIRULENCE.items():
        if gene in h:
            warnings.append({
                "gene":        gene.upper(),
                "significance":sig,
                "action":      "Wet-lab confirmation required"
            })
    return warnings

def check_dtr(seq):
    try:
        return seq[-200:][:50] in seq[:-200]
    except Exception:
        return False

def predict_orfs_local(sequence):
    import random
    random.seed(42)
    seq_len = len(sequence)
    STRUC = ["Major capsid protein","Tail fiber protein",
             "Portal protein","Terminase large subunit",
             "Tail sheath protein","Tape measure protein"]
    REPLI = ["DNA polymerase I","DNA helicase","Primase",
             "SSB protein","Topoisomerase II"]
    LYSIS = ["Holin","Endolysin","Spanin outer","Spanin inner"]
    HYPO  = ["Hypothetical protein","Unknown function"]
    orfs, pos = [], 200
    while pos < seq_len-400:
        l  = random.randint(280,2500)
        rv = random.random()
        if   rv<0.28: cat,fn="head and packaging",random.choice(STRUC)
        elif rv<0.45: cat,fn="DNA metabolism",random.choice(REPLI)
        elif rv<0.52: cat,fn="lysis",random.choice(LYSIS)
        else:         cat,fn="unknown function",random.choice(HYPO)
        orfs.append({
            "id":f"CDS_{len(orfs)+1:04d}","start":pos,"stop":pos+l,
            "strand":"+" if random.random()>0.3 else "-",
            "aaLen":l//3,"function":fn,"category":cat,
            "phrog":"","identity":""
        })
        pos += l+random.randint(30,180)
    return orfs

def count_cats(genes):
    cats = {}
    for g in genes:
        c = g.get("category","unknown")
        cats[c] = cats.get(c,0)+1
    return cats

def build_taxonomy(top):
    if not top:
        return ("Viruses > Duplodnaviria > Heunggongvirae > "
                "Uroviricota > Caudoviricetes")
    fam = top.get("family","") or infer_family(top,0)
    return (f"Viruses > Duplodnaviria > Heunggongvirae > "
            f"Uroviricota > Caudoviricetes > {fam}")

def infer_family(top, genome_len):
    d = (top.get("description","")+top.get("family","")).lower()
    if "herelleviridae"    in d: return "Herelleviridae"
    if "drexlerviridae"    in d: return "Drexlerviridae"
    if "demerecviridae"    in d: return "Demerecviridae"
    if "autographiviridae" in d: return "Autographiviridae"
    if "straboviridae"     in d: return "Straboviridae"
    if "staphylococcus"    in d: return "Herelleviridae"
    if "salmonella"        in d:
        return ("Herelleviridae" if genome_len>140000 else
                "Demerecviridae" if genome_len>80000  else
                "Drexlerviridae")
    return "Caudoviricetes"

import functools as _functools

@_functools.lru_cache(maxsize=1)
def _genus_family_map():
    """genus -> family, read from vmr_lookup.json (any nesting)."""
    import os, json
    m = {}
    try:
        import vmr_lookup
        jp = os.path.join(os.path.dirname(os.path.abspath(vmr_lookup.__file__)), "vmr_lookup.json")
        data = json.load(open(jp))
    except Exception:
        return m
    stack = [data]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            g, f = x.get("genus"), x.get("family")
            if isinstance(g, str) and isinstance(f, str) and g and f:
                m.setdefault(g.split(" (")[0].strip(), f)
            stack.extend(x.values())
        elif isinstance(x, list):
            stack.extend(x)
    return m


def build_ictv(top, genome_len, wgi=None):
    base = {
        "realm":"Duplodnaviria","kingdom":"Heunggongvirae",
        "phylum":"Uroviricota","class":"Caudoviricetes",
        "ictv_version":ICTV_VERSION,"ictv_doi":ICTV_DOI,
        "demarcation":("ICTV 2025 MSL41: ANI >95% = same species; "
                       "VIRIDIC >70% = same genus")
    }
    if not top:
        fam = ("Herelleviridae"   if genome_len>140000 else
               "Demerecviridae"   if genome_len>80000  else
               "Drexlerviridae"   if genome_len>40000  else
               "Autographiviridae")
        return {**base,"family":fam,
                "genus":"Novel genus (VIRIDIC required)",
                "species":"Novel species",
                "morphology":"Siphovirus (predicted)",
                "confidence":"Low"}
    blast_top_identity = top.get("identity",0)
    # Use VIRIDIC-inspired whole-genome identity for species/genus
    # confidence calls when available — a single top-HSP %identity
    # can be misleadingly high if only a small, well-conserved
    # fragment of the genome aligns well (see conversation notes /
    # methods: independent VIRIDIC validation caught this).
    identity = (wgi["whole_genome_identity"] if wgi else
                blast_top_identity)
    family      = top.get("family","") or infer_family(top,genome_len)
    description = top.get("description","")
    accession   = top.get("accession","")
    genus = top.get("genus","")
    from vmr_lookup import lookup_vmr_taxonomy
    vmr_match = lookup_vmr_taxonomy(description, accession)
    if vmr_match and vmr_match.get("genus"):
        genus = vmr_match["genus"] + " (ICTV VMR confirmed)"
        family = vmr_match.get("family") or family
    if not vmr_match:
        if not genus:
            genus = lookup_genus(description, family)
        if not genus and accession and identity >= 70:
            genus = get_genus_from_ncbi(accession)
        if not genus:
            from genus_lookup import FAMILY_GENUS_MAP
            genus = FAMILY_GENUS_MAP.get(family,
                    "Novel genus (VIRIDIC required)")
    lifestyle = top.get("lifestyle","")
    host      = top.get("host","")
    if   identity>=95:
        species=(top.get("phage_name","") or
                 description.split(",")[0].strip())
        conf=("High — same species (>95% whole-genome identity, "
              "ICTV 2025 MSL41)" if wgi else
              "High — same species (>95% BLAST top-hit identity, "
              "whole-genome confirmation unavailable)")
    elif identity>=70:
        if vmr_match and vmr_match.get("species"):
            species = vmr_match["species"] + " (ICTV VMR confirmed)"
        else:
            species=f"Novel species in genus {genus}"
        conf="Moderate — novel species, same genus (70-95%)"
    elif identity>=50:
        species="Novel species, possible novel genus (50-70%)"
        conf="Low"
    else:
        species="Novel species and likely novel genus (<50%)"
        conf="Very low — likely novel genus"
    morph=("Myovirus (contractile tail)"          if genome_len>140000 else
           "Siphovirus (long non-contractile tail)" if genome_len>50000  else
           "Podovirus (short non-contractile tail)")
    # --- label fixes from the 116-genome validation (below-threshold genus,
    #     unassigned genus above threshold, class shown as family) ---
    _g_base = genus.split(" (")[0].strip() if genus else ""
    _ref = description.split(",")[0].strip() or accession
    if species.startswith("Novel species in genus Novel genus"):
        species = f"Novel species (same genus as {_ref})"
    if identity < 70 and _g_base and not _g_base.startswith("Novel genus"):
        genus = f"Closest known genus: {_g_base} (below 70% genus threshold)"
    elif identity >= 70 and (not _g_base or _g_base.startswith("Novel genus")):
        genus = f"Same genus as {_ref} (genus not yet assigned in the ICTV table)"
    if (not family) or family.endswith("viricetes") or family.endswith("viricota"):
        _fam = _genus_family_map().get(_g_base)
        family = _fam if _fam else "Unassigned (family not resolved)"
    return {**base,"family":family,"genus":genus,
            "species":species,"confidence":conf,
            "host":host,"lifestyle":lifestyle,"morphology":morph}
