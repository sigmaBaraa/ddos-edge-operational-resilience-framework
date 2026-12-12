# Supplementary Research Materials: Operational Resilience of Lightweight Machine Learning for DDoS Detection Under Intermittent Connectivity and Power

This repository provides the reproducible search metadata, verified bibliographic register, evidence extraction matrix, analytical verification scripts, discrete-time simulation cross-checks, verified output artifacts, and vector source figures accompanying the manuscript:

> **Operational Resilience of Lightweight Machine Learning for DDoS Detection Under Intermittent Connectivity and Power: A Structured Review Motivated by Yemen’s Infrastructure** (Version 2.1)  
> Authors: Al-Baraa Abdulqhani Ghurab\*, Ahmed Sami Hizam Al-Matari, Muhib Nabil Ahmed Al-Wesabi, Abdulrahman Khaldon Abdulrazzaq Anaam  
> Affiliation: Department of Cybersecurity, Faculty of Engineering and Technology, Ar-Rasheed Smart University, Sana'a, Yemen  
> Source Repository: https://github.com/sigmaBaraa/ddos-edge-operational-resilience-framework  
> Archival DOI (Zenodo `v2.1.0`): https://doi.org/10.5281/zenodo.25117098

## Repository Structure

```text
.
├── README.md
├── LICENSE-CODE                                   # MIT License for Python scripts
├── LICENSE-DATA-DOCS                              # CC BY 4.0 License for curated CSVs, outputs, SVGs, docs
├── CITATION.cff                                   # Citation File Format (CFF 1.2.0) metadata
├── .zenodo.json                                   # Zenodo GitHub archival metadata
├── .gitignore
├── code/
│   ├── requirements.txt                           # Runtime dependencies (SymPy >= 1.12)
│   ├── verify_capacity_v2_1.py                    # Analytical proofs & V2.1 parameter checks (Eqs. 1–9)
│   └── independent_event_sim_check_v2_1.py        # Independent dt=0.1 s event-simulator cross-check
├── data/
│   ├── search_log.csv                             # Database query strings, timestamps, filters & hit counts
│   ├── exploratory_search_pool_7002_metadata.csv  # Bibliographic metadata for 7,002 exploratory records (no abstracts)
│   ├── fulltext_access_triage_log.csv             # 40 pre-consolidation full-text triage/access-attempt records
│   ├── bibliographic_register_v2.1.csv            # Verified 53-source register matching Manuscript Refs [1–53]
│   └── evidence_extraction_matrix_v2.1.csv        # Extracted evidence & verified source locators ([1–53])
├── outputs/
│   ├── verify_capacity_v2_1_output.json           # Machine-verified JSON outputs matching manuscript numbers
│   └── independent_event_sim_output_v2_1.json     # Event-simulator cross-check results (0 mismatches)
└── figures/
    ├── generate_figures.py                        # Reproducible SVG/PNG figure generator aligned with V2.1
    ├── Figure_1.svg                               # Two-tier resilient edge DDoS architecture (vector source)
    └── Figure_2.svg                               # Compound outage state timeline and backlog trajectory (vector)
```

## Scope, Exclusions, and Transparency

1. **No empirical detector experiment or field capture dataset is claimed or distributed.** As stated in the manuscript, this work is a structured review combined with a conceptual framework, analytical resilience formulation, and proposed evaluation protocol. All numerical calculations verify analytical equations against illustrative baseline parameters.
2. **Copyrighted third-party materials are excluded.** Full-text publisher PDFs/HTML files, raw Elsevier/IEEE/OpenAlex/Semantic Scholar API dumps, and copyrighted article abstracts (`IEEE Xplore`, `ScienceDirect`, `SpringerLink`, `ACM DL`) are excluded to respect publisher terms of service and copyright. `data/exploratory_search_pool_7002_metadata.csv` preserves only non-copyrightable bibliographic routing metadata (`record_id`, `title`, `authors`, `year`, `doi`, `url`, `source_ids`, `source_type`, `duplicate_group`, `provisional_triage`, `fulltext_access_status`).
3. **Screening provenance is disclosed faithfully.** Consistent with Section 2.2 of the manuscript, the 7,002 preliminary candidates served only as an exploratory discovery pool rather than a dual-reviewer PRISMA screening pipeline; uncompleted independent dual-reviewer fields are preserved as empty (`""`) rather than backfilled. Final source selection across Streams 1–5 (`n = 53`) is documented directly in `data/bibliographic_register_v2.1.csv` and `data/evidence_extraction_matrix_v2.1.csv`.

## Reproducibility Quickstart

Requires Python 3.10+ and `sympy>=1.12`:

```bash
pip install -r code/requirements.txt
python code/verify_capacity_v2_1.py
python code/independent_event_sim_check_v2_1.py
```

Both scripts run without absolute path assumptions and regenerate `outputs/verify_capacity_v2_1_output.json` and `outputs/independent_event_sim_output_v2_1.json`. All SymPy symbolic checks, single-node boundary/regression assertions (including capped 4-site water-filling `4,096 s`, flash-write framing sensitivity `h = 128 B`, and cohort reconciliation `88/95 = 92.6%`), and `dt = 0.1 s` discrete-time simulation cross-checks must pass with exit code `0`.

To regenerate vector SVGs from `outputs/verify_capacity_v2_1_output.json`:

```bash
python figures/generate_figures.py
```

## Licensing

This repository uses dual open licensing tailored to artifact type:

- **Code** (`code/*.py`, `figures/generate_figures.py`): **MIT License** — see [`LICENSE-CODE`](LICENSE-CODE).
- **Original Data, Outputs, Figures, and Documentation** (`data/*.csv`, `outputs/*`, `figures/*.svg`, `README.md`): **Creative Commons Attribution 4.0 International (CC BY 4.0)** — see [`LICENSE-DATA-DOCS`](LICENSE-DATA-DOCS).
- **Third-Party Metadata Notice**: Bibliographic identifiers listed in `data/` remain factual metadata from their respective scholarly indexes and standards organizations.
