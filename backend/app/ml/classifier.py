import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.pipeline import Pipeline

from app.core.config import get_settings
from app.core.database import VALID_CATEGORY_NAMES, utc_now
from app.ml.dataset_generator import generate_evaluation_dataset, generate_training_dataset
from app.ml.text_cleaner import build_classifier_feature_text

HIGH_CONFIDENCE_THRESHOLD = 0.55
MEDIUM_CONFIDENCE_THRESHOLD = 0.30


class TransactionClassifier:
    def __init__(self, artifacts_dir: Optional[str] = None) -> None:
        settings = get_settings()
        self.artifacts_dir = Path(artifacts_dir or settings.ML_ARTIFACTS_DIR)
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)
        self.model_path = self.artifacts_dir / "transaction_classifier_latest.joblib"
        self.meta_path = self.artifacts_dir / "transaction_classifier_meta.json"
        self.pipeline: Optional[Pipeline] = None
        self.version: str = "1.0.0"
        self.metadata: Dict[str, Any] = {}

    def _build_pipeline(self) -> Pipeline:
        return Pipeline(
            steps=[
                (
                    "tfidf",
                    TfidfVectorizer(
                        ngram_range=(1, 2),
                        min_df=1,
                        max_features=5000,
                        sublinear_tf=True,
                    ),
                ),
                (
                    "clf",
                    LogisticRegression(
                        max_iter=1000,
                        C=3.0,
                        class_weight="balanced",
                        random_state=42,
                    ),
                ),
            ]
        )

    def train_and_evaluate(
        self,
        user_corrections: Optional[List[Dict[str, Any]]] = None,
        version: Optional[str] = None,
    ) -> Dict[str, Any]:
        train_data = generate_training_dataset()
        correction_count = 0
        if user_corrections:
            for item in user_corrections:
                cat = item.get("category")
                if cat in VALID_CATEGORY_NAMES:
                    # Controlled weighting (2x) so verified corrections guide future predictions
                    for _ in range(2):
                        train_data.append(
                            {
                                "description": item.get("description", ""),
                                "merchant": item.get("merchant", ""),
                                "amount": float(item.get("amount", 0.0)),
                                "transaction_type": item.get("transaction_type", "debit"),
                                "category": cat,
                            }
                        )
                    correction_count += 1

        eval_data = generate_evaluation_dataset()

        x_train = [
            build_classifier_feature_text(
                r["description"], r["merchant"], float(r["amount"]), r["transaction_type"]
            )
            for r in train_data
        ]
        y_train = [r["category"] for r in train_data]

        x_eval = [
            build_classifier_feature_text(
                r["description"], r["merchant"], float(r["amount"]), r["transaction_type"]
            )
            for r in eval_data
        ]
        y_eval = [r["category"] for r in eval_data]

        pipeline = self._build_pipeline()
        pipeline.fit(x_train, y_train)
        y_pred = pipeline.predict(x_eval)

        cm = confusion_matrix(y_eval, y_pred, labels=VALID_CATEGORY_NAMES)
        metrics = {
            "accuracy": round(float(accuracy_score(y_eval, y_pred)), 4),
            "precision_macro": round(float(precision_score(y_eval, y_pred, average="macro", zero_division=0)), 4),
            "recall_macro": round(float(recall_score(y_eval, y_pred, average="macro", zero_division=0)), 4),
            "f1_macro": round(float(f1_score(y_eval, y_pred, average="macro", zero_division=0)), 4),
            "labels": VALID_CATEGORY_NAMES,
            "confusion_matrix": cm.tolist(),
        }

        if version is None:
            prev_ver = self.metadata.get("version", "1.0.0")
            try:
                major, minor, patch = [int(x) for x in prev_ver.split(".")]
                version = f"{major}.{minor}.{patch + 1}" if self.model_path.exists() else "1.0.0"
            except Exception:
                version = "1.0.0"

        self.pipeline = pipeline
        self.version = version
        self.metadata = {
            "model_name": "transaction_classifier",
            "algorithm": "TF-IDF + Logistic Regression",
            "version": version,
            "metrics": metrics,
            "training_samples": len(train_data),
            "eval_samples": len(eval_data),
            "user_corrections_included": correction_count,
            "thresholds": {
                "high": HIGH_CONFIDENCE_THRESHOLD,
                "medium": MEDIUM_CONFIDENCE_THRESHOLD,
            },
            "trained_at": utc_now().isoformat(),
            "artifact_path": str(self.model_path),
        }

        joblib.dump({"pipeline": pipeline, "version": version}, self.model_path)
        self.meta_path.write_text(json.dumps(self.metadata, indent=2), encoding="utf-8")
        return self.metadata

    def ensure_loaded(self) -> None:
        if self.pipeline is not None:
            return
        if self.model_path.exists() and self.meta_path.exists():
            saved = joblib.load(self.model_path)
            self.pipeline = saved["pipeline"]
            self.version = saved.get("version", "1.0.0")
            self.metadata = json.loads(self.meta_path.read_text(encoding="utf-8"))
        else:
            self.train_and_evaluate(version="1.0.0")

    def predict(
        self,
        description: str,
        merchant: str,
        amount: float,
        transaction_type: str,
    ) -> Tuple[str, str, float, str, bool, str]:
        """
        Returns: (assigned_category, predicted_category, confidence, tier, needs_verification, model_version)
        """
        self.ensure_loaded()
        assert self.pipeline is not None

        feature_text = build_classifier_feature_text(description, merchant, amount, transaction_type)
        probs = self.pipeline.predict_proba([feature_text])[0]
        classes = list(self.pipeline.classes_)
        best_idx = int(probs.argmax())
        predicted_category = str(classes[best_idx])
        confidence = round(float(probs[best_idx]), 4)

        if confidence >= HIGH_CONFIDENCE_THRESHOLD:
            tier = "high"
            assigned_category = predicted_category
            needs_verification = False
        elif confidence >= MEDIUM_CONFIDENCE_THRESHOLD:
            tier = "medium"
            assigned_category = predicted_category
            needs_verification = True
        else:
            tier = "low"
            assigned_category = "Uncategorized"
            needs_verification = True

        return (
            assigned_category,
            predicted_category,
            confidence,
            tier,
            needs_verification,
            self.version,
        )

    def get_metadata(self) -> Dict[str, Any]:
        self.ensure_loaded()
        return self.metadata
