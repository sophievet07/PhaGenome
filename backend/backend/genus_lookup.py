# ── PhaGenome Genus Lookup ──
# ICTV 2025 Master Species List 41 (MSL41)
# Ratified February 2026
# DOI: 10.5281/zenodo.19154110

ICTV_VERSION = "MSL41 (2025)"
ICTV_DOI     = "10.5281/zenodo.19154110"

GENUS_MAP = {
    # ── SALMONELLA PHAGES ──
    "sse-121":          "Felixounavirus",
    "sse121":           "Felixounavirus",
    "felix":            "Felixounavirus",
    "felixo":           "Felixounavirus",
    "seuna":            "Seunavirus",
    "seunavirus":       "Seunavirus",
    "phi68":            "Jerseyvirus",
    "se2":              "Jerseyvirus",
    "ssyf":             "Jerseyvirus",
    "phb14":            "Jerseyvirus",
    "vb_sens":          "Jerseyvirus",
    "jerseyvirus":      "Jerseyvirus",
    "epsilon34":        "Jerseylikevirus",
    "p22":              "Jerseylikevirus",
    "es18":             "Jerseylikevirus",
    "jerseylikevirus":  "Jerseylikevirus",
    "det7":             "Vequintavirus",
    "vequintavirus":    "Vequintavirus",
    "spn3us":           "Agtrevirus",
    "phisan":           "Agtrevirus",
    "agtrevirus":       "Agtrevirus",
    "chi":              "Chivirus",
    "chivirus":         "Chivirus",
    "sp6":              "Sp6virus",
    "sp6virus":         "Sp6virus",
    "fels-1":           "Lambdalikevirus",
    "gifsy":            "Lambdalikevirus",
    "lambdalikevirus":  "Lambdalikevirus",
    "ks14":             "Ks14virus",
    "ks14virus":        "Ks14virus",

    # ── STAPHYLOCOCCUS PHAGES ──
    "isp":              "Kayvirus",
    "kayvirus":         "Kayvirus",
    "gm98":             "Kayvirus",
    "77":               "Kayvirus",
    "812":              "Kayvirus",
    "2638a":            "Kayvirus",
    "sb1":              "Kayvirus",
    "b236":             "Kayvirus",
    "twort":            "Twortvirus",
    "twortvirus":       "Twortvirus",
    "phi11":            "Triavirus",
    "triavirus":        "Triavirus",
    "phieta":           "Phietavirus",
    "phimr11":          "Phietavirus",
    "phietavirus":      "Phietavirus",
    "sa":               "Savirus",
    "savirus":          "Savirus",

    # ── E. COLI PHAGES ──
    "t4":               "Tequatrovirus",
    "ayo145":           "Tequatrovirus",
    "rb69":             "Tequatrovirus",
    "rb14":             "Tequatrovirus",
    "rb43":             "Tequatrovirus",
    "tequatrovirus":    "Tequatrovirus",
    "t7":               "Teseptimavirus",
    "t3":               "Teseptimavirus",
    "teseptimavirus":   "Teseptimavirus",
    "t1":               "Tunalikevirus",
    "tunalikevirus":    "Tunalikevirus",
    "t5":               "Demerecviridae",
    "lambda":           "Lambdalikevirus",
    "p1":               "P1virus",
    "p1virus":          "P1virus",
    "p2":               "Peduovirus",
    "peduovirus":       "Peduovirus",
    "mu":               "Muvirus",
    "muvirus":          "Muvirus",
    "n4":               "Enquatrovirus",
    "enquatrovirus":    "Enquatrovirus",
    "vb_ecom":          "Tequatrovirus",
    "vb_ecop":          "Teseptimavirus",
    "vb_ecob":          "Lambdalikevirus",

    # ── KLEBSIELLA PHAGES ──
    "kp34":             "Drulisvirus",
    "kp36":             "Drulisvirus",
    "drulisvirus":      "Drulisvirus",
    "km18p":            "Webervirus",
    "webervirus":       "Webervirus",

    # ── LISTERIA PHAGES ──
    "a511":             "Twortlikevirus",
    "p100":             "Twortlikevirus",
    "twortlikevirus":   "Twortlikevirus",

    # ── CAMPYLOBACTER PHAGES ──
    "cp220":            "Fletchervirus",
    "cp30a":            "Fletchervirus",
    "fletchervirus":    "Fletchervirus",

    # ── PSEUDOMONAS PHAGES ──
    "lkd16":            "Pbunavirus",
    "pb1":              "Pbunavirus",
    "pbunavirus":       "Pbunavirus",
    "lma2":             "Luz24likevirus",
    "phikmv":           "Phikmvvirus",
    "phikmvvirus":      "Phikmvvirus",

    # ── GENUS NAMES DIRECTLY IN DESCRIPTION ──
    "felixounavirus":   "Felixounavirus",
    "pbunavirus":       "Pbunavirus",
    "peduovirus":       "Peduovirus",
    "twortlikevirus":   "Twortlikevirus",
}

# Family to probable genus (when genus not determinable)
FAMILY_GENUS_MAP = {
    "Herelleviridae":    "Kayvirus (probable — VIRIDIC confirmation needed)",
    "Demerecviridae":    "Jerseyvirus (probable — VIRIDIC confirmation needed)",
    "Drexlerviridae":    "Novel genus — VIRIDIC required for demarcation",
    "Autographiviridae": "Novel genus — VIRIDIC required for demarcation",
    "Straboviridae":     "Tequatrovirus (probable)",
    "Schitoviridae":     "Teseptimavirus (probable)",
    "Zobellviridae":     "Novel genus — VIRIDIC required",
}

def lookup_genus(description, family=""):
    """Quick lookup from description and family"""
    d = description.lower()
    for key, genus in GENUS_MAP.items():
        if key in d:
            return genus
    if family and family in FAMILY_GENUS_MAP:
        return FAMILY_GENUS_MAP[family]
    return None

def get_genus_from_ncbi(accession):
    """
    Fetch real genus directly from NCBI Taxonomy API
    Uses accession number from BLAST hit
    Returns ICTV-approved genus name
    """
    import urllib.request
    import json
    import xml.etree.ElementTree as ET

    try:
        # Step 1: Get taxonomy ID from accession
        url1 = (
            f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
            f"esummary.fcgi?db=nuccore&id={accession}&retmode=json"
        )
        req1 = urllib.request.Request(url1)
        req1.add_header("User-Agent", "PhaGenome/2.0 (ICAR-NMRI)")
        with urllib.request.urlopen(req1, timeout=8) as r:
            data = json.loads(r.read())

        result = data.get("result", {})
        uids   = result.get("uids", [])
        if not uids:
            return None

        taxid = result.get(uids[0], {}).get("taxid", "")
        if not taxid:
            return None

        # Step 2: Get full taxonomy from taxid
        url2 = (
            f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
            f"efetch.fcgi?db=taxonomy&id={taxid}&retmode=xml"
        )
        req2 = urllib.request.Request(url2)
        req2.add_header("User-Agent", "PhaGenome/2.0 (ICAR-NMRI)")
        with urllib.request.urlopen(req2, timeout=8) as r:
            tree = ET.parse(r)

        root = tree.getroot()

        # Walk full lineage to find genus rank
        for lineage in root.iter("LineageEx"):
            for taxon in lineage.iter("Taxon"):
                rank = taxon.findtext("Rank", "")
                name = taxon.findtext("ScientificName", "")
                if rank == "genus" and name:
                    return name

        # Also check current taxon rank
        for taxon in root.iter("Taxon"):
            rank = taxon.findtext("Rank", "")
            name = taxon.findtext("ScientificName", "")
            if rank == "genus" and name:
                return name

    except Exception:
        pass
    return None

def update_from_ictv_msl(msl_path):
    """
    Auto-update genus lookup from downloaded ICTV MSL Excel file
    Run yearly after new ICTV release
    Usage: update_from_ictv_msl('/app/ictv/MSL41.xlsx')
    """
    try:
        import pandas as pd
        df = pd.read_excel(msl_path, sheet_name="MSL")

        # Filter phage-related genera
        phage_keywords = [
            "phage", "virus", "viridae", "virales"
        ]
        new_entries = {}

        for _, row in df.iterrows():
            genus = str(row.get("Genus", "")).strip()
            family = str(row.get("Family", "")).strip()
            host = str(row.get("Host source", "")).strip().lower()

            if not genus or genus == "nan":
                continue

            # Include bacterial virus genera
            if any(k in host for k in ["bacteria", "archaea"]):
                key = genus.lower().replace("virus", "")
                new_entries[key] = genus

        print(f"Found {len(new_entries)} phage genera in MSL")
        return new_entries

    except Exception as e:
        print(f"MSL update error: {e}")
        return {}
