# Operational Resilience of Lightweight Machine Learning for Edge DDoS Detection

Supplementary research materials, search records, evidence matrices, analytical verification scripts, numerical outputs, and vector figures accompanying the manuscript:

> **Operational Resilience of Lightweight Machine Learning for DDoS Detection Under Intermittent Connectivity and Power: A Structured Review Motivated by Yemen’s Infrastructure**  
> Al-Baraa Abdulqhani Ghurab\*, Ahmed Sami Hizam Al-Matari, Muhib Nabil Ahmed Al-Wesabi, Abdulrahman Khaldon Abdulrazzaq Anaam  
> Department of Cybersecurity, Faculty of Engineering and Technology, Ar-Rasheed Smart University, Sana'a, Yemen  
> Repository: https://github.com/sigmaBaraa/ddos-edge-operational-resilience-framework  
> Archival DOI (`v2.2.0`): https://doi.org/10.5281/zenodo.25121368 (Concept DOI: https://doi.org/10.5281/zenodo.25117097)

## Package Contents

```text
.
├── README.md
├── LICENSE-CODE                        # MIT License for Python scripts
├── LICENSE-DATA-DOCS                   # CC BY 4.0 License for curated CSVs, results, SVGs, and documentation
├── CITATION.cff                        # Standardized citation metadata
├── .zenodo.json                        # Archival deposit metadata
├── .gitignore
├── data/
│   ├── search_strategy.csv             # Database search queries, dates, filters, and retrieval counts
│   ├── exploratory_records.csv         # Non-abstract bibliographic metadata for 7,002 candidate records
│   ├── included_sources.csv            # Final 53 sources cited in the review (with full-text/abstract access level)
│   └── evidence_matrix.csv             # Extracted evidence, operational coverage, limits, and primary locators
├── code/
│   ├── requirements.txt                # Python dependencies (SymPy >= 1.12)
│   ├── analytical_model.py             # Symbolic proofs and numerical checks for Eqs. (1)-(9)
│   └── discrete_time_check.py          # Independent 0.1 s step simulation cross-checking closed forms
├── results/
│   ├── analytical_checks.json          # Verified closed-form and cohort-balance numerical outputs
│   └── simulation_crosschecks.json     # Step-simulation vs closed-form comparison summary
└── figures/
    ├── generate_figures.py             # Vector figure generator driven by results/analytical_checks.json
    ├── figure1_architecture.svg        # Two-tier operational resilience architecture (Figure 1)
    └── figure2_outage_timeline.svg     # Compound outage timeline and queue backlog curve (Figure 2)
```

## Scope and Licensing Notes

- **Conceptual and analytical scope:** No live detector implementation, model training, hardware fault-injection testbed, or branch traffic dataset is distributed. Numerical checks verify mathematical identities and illustrative baseline parameters from Section 4.3 and Section 5.2 of the manuscript.
- **Third-party copyright boundaries:** Publisher-owned full texts, raw search API dumps, and copyrighted article abstracts are excluded. `data/exploratory_records.csv` contains bibliographic routing identifiers (`record_id`, `title`, `authors`, `year`, `doi`, `url`, `query_ids`) only.
- **Source appraisal transparency:** `data/included_sources.csv` documents which of the 53 included sources were evaluated in full (`full_text`, `n = 47`) versus from official bibliographic and published abstract records (`abstract_only`, `n = 6`), matching Section 2.3 of the manuscript.
- **Dual licensing:** Code files under `code/` and `figures/generate_figures.py` are released under the **MIT License** ([`LICENSE-CODE`](LICENSE-CODE)). Original curated tables, verification outputs, vector figures, and documentation are released under **CC BY 4.0** ([`LICENSE-DATA-DOCS`](LICENSE-DATA-DOCS)). Factual bibliographic identifiers remain metadata of their respective indexing services and standards bodies.

## Reproduction Instructions

Requires Python 3.10+ and `sympy >= 1.12`:

```bash
pip install -r code/requirements.txt
python code/analytical_model.py
python code/discrete_time_check.py
```

Both scripts execute using repository-relative paths and regenerate `results/analytical_checks.json` and `results/simulation_crosschecks.json` with exit code `0`. Vector diagrams can be regenerated from `results/analytical_checks.json` via:

```bash
python figures/generate_figures.py
```

Rasterizing SVG diagrams to PNG additionally requires `pymupdf >= 1.24.0` and `pillow >= 10.0.0` (`python figures/generate_figures.py --png-dir <output_dir>`).
