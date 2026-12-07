"""
Fusion Layer — XGBoost combining Layer 1/2/3 signals into one risk score.

Trained on the paper's 9-feature vector (Section III-C-4):
[semantic_score, min_font_size, avg_font_size, has_tiny_font,
 has_white_text, has_low_contrast, has_off_page, hidden_score, vt_score]

Paper hyperparameters: n_estimators=200, max_depth=6, learning_rate=0.1,
subsample=0.8, decision threshold 0.5. The trained model file is gitignored;
retrain it with `make_fusion_model()` on the dataset described in data/README.md.
Note: models trained on the earlier 7-feature subset in the notebooks are not
compatible with this feature order.
"""

from __future__ import annotations

from xgboost import XGBClassifier

FEATURE_ORDER = [
    "semantic_score",
    "min_font_size",
    "avg_font_size",
    "has_tiny_font",
    "has_white_text",
    "has_low_contrast",
    "has_off_page",
    "hidden_score",
    "vt_score",
]

DEFAULT_MODEL_PATH = "xgboost_fusion_model.json"


def make_fusion_model() -> XGBClassifier:
    """Untrained fusion classifier with the paper's hyperparameters."""
    return XGBClassifier(
        n_estimators=200,
        max_depth=6,
        learning_rate=0.1,
        subsample=0.8,
        eval_metric="logloss",
    )


def load_fusion_model(model_path: str = DEFAULT_MODEL_PATH) -> XGBClassifier:
    model = XGBClassifier()
    model.load_model(model_path)
    return model


def build_feature_vector(features: dict) -> list:
    """Order a feature dict into the vector the fusion model expects."""
    return [features[name] for name in FEATURE_ORDER]


def fuse(model: XGBClassifier, features: dict) -> dict:
    """
    Run the fusion classifier on a single document's feature dict and
    return a unified risk score plus the binary verdict.
    """
    vector = [build_feature_vector(features)]
    risk_score = float(model.predict_proba(vector)[0][1])
    label = int(model.predict(vector)[0])
    return {
        "risk_score": round(risk_score, 4),
        "label": "malicious" if label == 1 else "benign",
    }
