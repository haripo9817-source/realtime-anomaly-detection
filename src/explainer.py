"""SHAP explainability for anomaly scores."""
import joblib
import numpy as np
import shap


class AnomalyExplainer:
    def __init__(self, model_path: str = "model.joblib"):
        bundle = joblib.load(model_path)
        self.model = bundle["model"]
        self.scaler = bundle["scaler"]
        self.features = bundle["features"]
        self.explainer = shap.TreeExplainer(self.model)

    def explain(self, event: dict, top_n: int = 3) -> list[dict]:
        """Return the top features pushing this event toward anomaly."""
        x = np.array([[event[f] for f in self.features]])
        x_scaled = self.scaler.transform(x)

        shap_values = self.explainer.shap_values(x_scaled)[0]

        contributions = sorted(
            zip(self.features, shap_values, x[0]),
            key=lambda t: t[1],  # most negative SHAP = strongest anomaly push
        )[:top_n]

        return [
            {"feature": f, "value": float(v), "shap": float(s)}
            for f, s, v in contributions
        ]
