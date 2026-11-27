# Third-party software, data and licences

PhaGenome's own code is licensed under Apache-2.0 (pending approval by ICAR-NMRI; see `LICENSE`).
It calls or includes the third-party components below, each under its own licence.

**Status key:** *Confirmed* = checked against the project's licence file. *To verify* = believed from memory, check the project's current page before publishing. Versions come from the PhaGenome `Dockerfile` and `requirements.txt`.

## Annotation and analysis tools

| Component | Version | Licence | Status | Citation |
| --- | --- | --- | --- | --- |
| BLAST+ | 2.16 (as installed from the package) | US public domain | To verify | Camacho et al. 2009, BMC Bioinformatics |
| Pharokka | 1.7.5 | GPL-3.0 | To verify | Bouras et al. 2023, Bioinformatics 39(1):btac776 |
| PHANOTATE | latest at build | GPL-3.0 | To verify | McNair et al. 2019, Bioinformatics |
| tRNAscan-SE | 2.0 (apt package) | GPL-3.0 | To verify | Chan et al. 2021, Nucleic Acids Research |
| ARAGORN | apt package | To verify | To verify | Laslett and Canback 2004, Nucleic Acids Research |
| MinCED | 0.4.2 | GPL-3.0 | To verify | Bland et al. 2007 (CRT), BMC Bioinformatics |
| MMseqs2 | 13-45111 | GPL-3.0 | To verify | Steinegger and Söding 2017, Nature Biotechnology |
| HMMER | apt package | BSD-3-Clause | To verify | Eddy 2011, PLoS Computational Biology |
| Mash | apt package | BSD-3-Clause | To verify | Ondov et al. 2016, Genome Biology |
| dnaapler | latest at build | MIT | To verify | TODO |
| pyCirclize | latest at build | MIT | To verify | TODO |
| BACPHLIP | 0.9.6 | MIT | **Confirmed** | Hockenberry and Wilke 2021, PeerJ |
| PhageRBPdetect (HMM and standalone script, in `backend/third_party/PhageRBPdetect/`) | v2 | MIT, Copyright (c) 2021 dimiboeckaerts | **Confirmed** (LICENSE file of github.com/dimiboeckaerts/PhageRBPdetection) | Boeckaerts et al. 2022, Viruses 14(6):1329 |
| PHP (host prediction) | model files | TODO | To verify | TODO |
| DePP (Depolymerase-Predictor) | repository version | MIT | To verify | TODO |
| Java runtime (default-jre-headless) | apt package | GPL-2.0 with Classpath Exception (OpenJDK) | To verify | n/a |

## Databases and data

| Data | Version | Terms | Status | Citation |
| --- | --- | --- | --- | --- |
| NCBI RefSeq Viruses | 2025 (19,582 genomes) | NCBI data policy | To verify | NCBI RefSeq |
| ICTV Virus Metadata Resource | MSL41 (2025) | Cite the release | To verify | DOI 10.5281/zenodo.19154110 |
| CARD | 3.2.6 (via Pharokka) | Free for academic use; check terms for commercial or redistributed use | To verify | Alcock et al. 2020, Nucleic Acids Research |
| VFDB | 2024 (via Pharokka) | Check terms | To verify | Chen et al. 2005, Nucleic Acids Research |
| PHROGs | v4 | Check terms | To verify | Terzian et al. 2021 |
| INPHARED | Pharokka release | Check terms | To verify | Cook et al. 2021 |
| DePP training set and utils | hosted copy | Check redistribution terms | To verify | TODO |
| PHP host model | hosted copy | Check redistribution terms | To verify | TODO |

Several datasets above are downloaded at build time from the public bucket `phagenome-databases`. Before publishing the repository, confirm each upstream licence allows this redistribution.

## Python packages (from `requirements.txt`)

| Package | Version | Licence |
| --- | --- | --- |
| fastapi | 0.104.1 | MIT |
| uvicorn | 0.24.0 | BSD-3-Clause |
| biopython | 1.81 | Biopython License / BSD-3-Clause |
| requests | 2.31.0 | Apache-2.0 |
| pydantic | 2.5.0 | MIT |
| python-multipart | 0.0.6 | Apache-2.0 |
| aiofiles | 23.2.1 | Apache-2.0 |
| openpyxl | 3.1.2 | MIT |
| pandas | 2.1.0 | BSD-3-Clause |
| numpy (<2) | latest 1.x at build | BSD-3-Clause |
| scikit-learn | 1.2.2 | BSD-3-Clause |
| joblib | latest at build | BSD-3-Clause |
| pyarrow | latest at build | Apache-2.0 |

All package licences above are believed correct but not yet checked.

## Note on the GPL components

Pharokka, PHANOTATE, MMseqs2, MinCED and tRNAscan-SE are believed to be GPL-3.0. PhaGenome calls them as separate programs, which is normally compatible with licensing PhaGenome's own code under Apache-2.0. The Docker image that bundles them is a combined distribution: if you publish the image, include their licence texts and offer their source, or share only the Dockerfile and let users build it. Ask the institute's IP cell or a licensing adviser if unsure.
