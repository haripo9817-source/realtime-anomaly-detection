"""Score a single event locally and explain the result."""
import argparse
import json

import joblib
import numpy as np

from explainer import AnomalyExplainer


def score_event(event: dict, model_path: str = "model.joblib") -> dict:
    bundle = joblib.load(model_path)
    model, scaler, features = bundle["model"], bundle["scaler"], bundle["features"]

    # Fill missing features with 0
    x = np.array([[event.get(f, 0) for f in features]])
    x_scaled = scaler.transform(x)

    score = float(model.decision_function(x_scaled)[0])
    is_anomaly = bool(model.predict(x_scaled)[0] == -1)

    result = {"score": round(score, 4), "is_anomaly": is_anomaly}

    if is_anomaly:
        explainer = AnomalyExplainer(model_path)
        result["top_features"] = explainer.explain(event)

    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--event", required=True, help="JSON event")
    args = parser.parse_args()

    result = score_event(json.loads(args.event))
    if result["is_anomaly"]:
        print(f"ANOMALY DETECTED (score: {result['score']})")
        print("Top contributing features (SHAP):")
        for f in result["top_features"]:
            print(f"  {f['feature']}: {f['value']:.1f}  (shap: {f['shap']:+.3f})")
    else:
        print(f"Normal event (score: {result['score']})")
