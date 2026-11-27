# PhaGenome

**Integrated bacteriophage genome analysis web server**
ICAR–National Meat Research Institute (ICAR-NMRI), Hyderabad, India

Live server: https://sophievet07.github.io/PhaGenome/ *(to be replaced by the institute address once the ICAR subdomain is issued)*

## What PhaGenome does

Paste a complete bacteriophage genome in FASTA format and get one report with:

- **Identification and taxonomy:** BLAST against NCBI RefSeq Viruses (2025) with ICTV-validated family, genus and species (ICTV MSL41, 2025), using 95% (species) and 70% (genus) whole-genome identity thresholds
- **Genome annotation:** Pharokka (PHANOTATE gene calling, PHROGs, PyHMMER)
- **tRNA detection:** tRNAscan-SE 2.0
- **Lifestyle prediction:** BACPHLIP (lytic or temperate, with confidence)
- **Safety screening:** AMR genes (CARD) and virulence/toxin genes (VFDB)
- **Therapy-relevant features:** receptor-binding protein detection, depolymerase prediction, and host prediction (exploratory)
- **Circular genome map** (SVG) and a downloadable report

Every report states its software and database versions. Host and depolymerase predictions are labelled exploratory and need laboratory confirmation.

## How it is built

```
Browser (static HTML, GitHub Pages)
        |
        v
FastAPI backend on Google Cloud Run (asia-south1)
   /blast  /annotate  /trna  /safety  /lifestyle  /host-predict  /analyse  /health
        |
        v
BLAST database and reference data (Google Cloud Storage)
```

The backend runs each request in its own container instance and scales to 10 instances.

## Software and databases

| Component | Version | Licence |
| --- | --- | --- |
| BLAST+ | 2.16 | US public domain |
| Pharokka | 1.8 | GPL-3.0 (to verify) |
| tRNAscan-SE | 2.0 | To verify |
| BACPHLIP | 0.9.6 | MIT |
| taxMyPhage | | MIT |
| DePP (Depolymerase-Predictor) | | MIT |
| PhageRBPdetect | v2 | MIT |
| PHP | | To verify |
| CARD | 3.2.6 | To verify |
| VFDB | 2024 | To verify |
| ICTV VMR | MSL41 (2025) | Cite DOI 10.5281/zenodo.19154110 |
| NCBI RefSeq Viruses | 2025 (19,582 genomes) | NCBI data policy |

Full tool citations are in `THIRD-PARTY-NOTICES.md`.

## Validation

PhaGenome was tested on 116 NCBI bacteriophage genomes from 8 host bacteria and compared with VIRIDIC. See the paper and `validation/` for the data and scripts.

## Run it yourself

Requirements: Docker, and the reference BLAST database.

```bash
git clone https://github.com/sophievet07/PhaGenome.git
cd PhaGenome
docker build -t phagenome .
docker run -p 8080:8080 phagenome
```

Deploy to Google Cloud Run:

```bash
gcloud run deploy phagenome --source . --region asia-south1
```

Do not put API keys or passwords in any file in this repository. Set them as environment variables on the host.

*(The earlier Vercel / Supabase / Galaxy version is no longer used. If it is kept in the repository, it is in `legacy-vercel/`.)*

## Usage limits

The public server is free, needs no registration, and allows a small number of analyses per browser per day to prevent misuse. Contact us for higher limits.

## Licence

Code: Apache-2.0 *(pending approval by ICAR-NMRI)*. Copyright © 2026 ICAR-National Meat Research Institute, Hyderabad. See `LICENSE`. Third-party tools and databases keep their own licences (see the table above).

## Citation

If you use PhaGenome, please cite:

> [Authors]. PhaGenome: an integrated web server for bacteriophage genome analysis. *Nucleic Acids Research* (Web Server issue), [year]. [DOI]

Software citation: ICAR-NMRI. PhaGenome v[version]. Zenodo. [DOI]

## Contact

ICAR–National Meat Research Institute
Chengicherla, Hyderabad, Telangana, India
[institute email address]

Issues and suggestions: https://github.com/sophievet07/PhaGenome/issues
