# Results

Metrics from the published paper (IEEE ICIMIA 2026; held-out test set n = 2,210
of the 11,050-sample benchmark, unless stated otherwise).

| File | Paper reference |
|---|---|
| `baseline_comparison.csv` | Table II |
| `per_modality.csv` | Table IV |
| `feature_importance.csv` | Table V |
| `adversarial_robustness.csv` | Table VI |
| `multilingual_results.csv` | Table VII |
| `latency_results.csv` | Table VIII |
| `feature_importance.png`, `shap_summary.png`, `latency_chart.png` | Figs. 3–5 |

Headline: macro F1 0.8770, ROC-AUC 0.9390 (bootstrap 95% CI F1 [0.8627, 0.8918],
AUC [0.9287, 0.9494]); 10-fold CV F1 0.8845 ± 0.0105, ROC-AUC 0.9455 ± 0.0080.

Note: the notebooks in `notebooks/` are from an earlier, smaller benchmark
iteration (1,056-sample test split, F1 ≈ 0.911) and do not reproduce these
numbers exactly.
