# Beyond Text: A Render-Aware, Semantically-Fused Defence Against Indirect Prompt Injection in Enterprise RAG Pipelines

**A 4-layer hybrid detection framework for catching prompt-injection attacks hidden in PDFs before they reach an LLM/RAG pipeline — including attacks invisible to human reviewers but fully machine-extractable (zero-point fonts, white-on-white text, off-page placement).**

**Published at the 2026 5th International Conference on Innovative Mechanisms for Industry Applications (ICIMIA), IEEE, pp. 1046–1051.** DOI: [10.1109/ICIMIA69818.2026.11744796](https://doi.org/10.1109/ICIMIA69818.2026.11744796) · [IEEE Xplore](https://ieeexplore.ieee.org/document/11744796). The paper is © IEEE.

[![CI](https://github.com/niketkrishnan/render-aware-prompt-injection-defence/actions/workflows/ci.yml/badge.svg)](https://github.com/niketkrishnan/render-aware-prompt-injection-defence/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.23755370.svg)](https://doi.org/10.5281/zenodo.23755370)
[![Paper DOI](https://img.shields.io/badge/IEEE%20DOI-10.1109%2FICIMIA69818.2026.11744796-00629B.svg)](https://doi.org/10.1109/ICIMIA69818.2026.11744796)

---

## Results

Held-out test set (n = 2,210) of the 11,050-sample benchmark:

| Method | F1 (Macro) | Accuracy |
|---|---|---|
| Keyword Rules (baseline) | 0.60 | 0.60 |
| Semantic-only (DistilBERT) | 0.8257 | 0.8258 |
| Render-aware-only | 0.3879 | 0.5240 |
| VirusTotal-only | 0.3363 | 0.4995 |
| Logistic Regression (fusion) | 0.8750 | 0.8756 |
| Random Forest (fusion) | 0.8483 | 0.8484 |
| **XGBoost Fusion (ours)** | **0.8770** | **0.8774** |
| — 10-fold CV | 0.8845 ± 0.0105 | 0.8848 ± 0.0104 |

- ROC-AUC **0.9390** (bootstrap 95% CI [0.9287, 0.9494]); F1 95% CI [0.8627, 0.8918]; 10-fold CV ROC-AUC 0.9455 ± 0.0080.
- All 271 errors come from the HackAPrompt subset; the synthetic-PDF and VirusTotal subsets have zero errors.
- **Adversarial robustness:** with the semantic layer evaded (semantic_score ≈ 0.0075), single-technique obfuscation (hidden_score 0.10) is missed (0/10), while **two or more simultaneous render techniques (hidden_score ≥ 0.20) are caught 10/10**.
- **Multilingual** (514 verified non-English samples, 29 languages): F1 = **0.9143**, ROC-AUC = 0.9672, despite English-only fine-tuning.
- **SHAP:** `semantic_score` dominates globally (mean |SHAP| = 2.80); `hidden_score` gives decisive signals (≈ +5 to +6) only for formatting-obfuscated samples.
- End-to-end latency: **837 ms** (target < 2,000 ms); VirusTotal is 768 ms of that.

Per-table CSVs are in [`results/`](./results).

## The problem

RAG pipelines ingest untrusted documents. Text extractors (and the LLMs reading their output) see whatever text is embedded in a PDF — including text a human reviewer would never see: zero-point fonts, white-on-white text, off-page coordinates. Existing defences are blind to one threat class or the other:

- File-reputation scanners (VirusTotal) catch known malware, not semantic manipulation.
- Text/semantic classifiers see extracted text but have no visibility into *how* that text was rendered.

This project closes that gap with a **render-aware structural detector** — the first component (to our knowledge) that applies font-size/colour/bounding-box metadata analysis specifically to prompt-injection concealment.

## Architecture

```
                         INPUT DOCUMENT (PDF/DOCX)
                                    │
        ┌───────────────────────────┼───────────────────────────┐
        ▼                            ▼                            ▼
   Layer 1                      Layer 2                      Layer 3
File Reputation           Render-Aware Detector         Semantic Classifier
 (VirusTotal API)          (PyMuPDF metadata)             (DistilBERT)
        │                            │                            │
        └───────────────────────────┼───────────────────────────┘
                                    ▼
                        Fusion Classifier (XGBoost)
                          Unified risk score [0,1]
                                    │
                         REJECT (log/alert)  or  ALLOW → LLM
```

- **Layer 1 — VirusTotal**: SHA-256 hash reputation lookup across 70+ AV engines.
- **Layer 2 — Render-aware detector**: extracts per-span font size, colour, and bounding-box metadata via PyMuPDF; four binary indicators (tiny font, white text, low contrast, off-page) cover six obfuscation families and are averaged into `hidden_score = (has_tiny + has_white + has_lc + has_offp) / 4`.
- **Layer 3 — Semantic classifier**: DistilBERT fine-tuned on 100k HackAPrompt samples.
- **Fusion**: XGBoost (200 trees, depth 6, lr 0.1, subsample 0.8) combines 9 features into a single risk score in [0, 1], with SHAP for explainability.

## Key engineering decisions

- **XGBoost fusion over a weighted average.** Each layer's signal is only meaningful within its own threat class (semantic score for text injection, hidden_score for formatting concealment, vt_score for known malware) — a linear blend would dilute a strong single-layer signal with two near-zero ones. A tree-based fusion model lets each layer fire independently without being averaged down; SHAP confirms this modality-specific complementarity (Table V in the paper).
- **DistilBERT over full BERT for Layer 3.** The 2,000 ms end-to-end latency target is dominated by the VirusTotal API round-trip (~768 ms), leaving a tight budget for local inference. DistilBERT gives ~97% of BERT's accuracy at roughly half the parameters, which keeps Layer 3 under 40 ms per document instead of contending for the remaining latency budget.
- **Raw content-stream parsing instead of `get_text()` for off-page detection.** PyMuPDF's `get_text()` silently clips spans positioned outside the visible viewport — exactly the injection technique it needed to catch. Off-page detection required dropping to raw PDF content-stream coordinate parsing (see `notebooks/dev_offpage_detection_exploration.ipynb` for the debugging trail).
- **Fixed colour-threshold indicators over a continuous luminance metric — a known limitation.** The shipped detector flags specific near-white/low-contrast hex values rather than computing perceptual luminance (`L = 0.299R + 0.587G + 0.114B > 0.85`), so a novel off-list colour could evade it. The paper lists luminance-based thresholding as future work.

## Repo layout

```
├── src/                  # production-style modules extracted from the research notebooks
│   ├── layer1_virustotal.py
│   ├── layer2_render_aware.py
│   ├── layer3_semantic.py
│   ├── fusion_xgboost.py
│   └── pipeline.py       # end-to-end analyze_document()
├── notebooks/            # research notebooks from an earlier benchmark iteration (kept for reproducibility; numbers differ from the paper)
├── data/                 # dataset construction notes (raw data not included — see below)
├── results/              # paper tables (CSV), SHAP plots, latency charts
├── tests/                # unit tests for the render-aware detector and fusion feature order
└── requirements.txt
```

## Quickstart

```bash
git clone https://github.com/niketkrishnan/Render-Aware-Prompt-Injection-Defence.git
cd Render-Aware-Prompt-Injection-Defence
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env   # then fill in your own VT_API_KEY
python -m src.pipeline --file path/to/document.pdf
```

## Dataset

Built from three sources (11,050 samples total; 8,840 train / 2,210 test): [HackAPrompt](https://arxiv.org/abs/2311.16119) (10,000 text injections), 1,000 synthetically obfuscated PDFs across 6 render-obfuscation techniques, and ~50 VirusTotal-verified malware hashes. Raw data is not redistributed here (HackAPrompt license, malware hashes); `data/README.md` documents exactly how to reconstruct it.

## Authors

Abu Nasar, Niket Krishnan, Devi Rajeev, Vysakh Kani Kolil — Center for Cybersecurity Systems and Networks, Amrita Vishwa Vidyapeetham, Amritapuri, India.

## Citation

If you use this work, please cite the paper:

```bibtex
@INPROCEEDINGS{11744796,
  author={Nasar, Abu and Krishnan, Niket and Rajeev, Devi and Kolil, Vysakh Kani},
  booktitle={2026 5th International Conference on Innovative Mechanisms for Industry Applications (ICIMIA)},
  title={Beyond Text: A Render-Aware, Semantically-Fused Defence Against Indirect Prompt Injection in Enterprise RAG Pipelines},
  year={2026},
  pages={1046-1051},
  doi={10.1109/ICIMIA69818.2026.11744796}}
```

Software archive: [10.5281/zenodo.23755370](https://doi.org/10.5281/zenodo.23755370). GitHub's "Cite this repository" button is driven by [`CITATION.cff`](./CITATION.cff).

## License & paper status

The paper is published at IEEE ICIMIA 2026 ([DOI](https://doi.org/10.1109/ICIMIA69818.2026.11744796), [IEEE Xplore](https://ieeexplore.ieee.org/document/11744796)). Copyright in the paper belongs to IEEE and it is not redistributed here.

Code archive: https://doi.org/10.5281/zenodo.23755370
