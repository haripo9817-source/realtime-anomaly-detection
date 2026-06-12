"""Train an Isolation Forest on network event features and save the model."""
import argparse

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

FEATURES = ["bytes_in", "bytes_out", "conn_count", "port_entropy", "failed_auth", "duration_sec"]


def generate_sample_data(n: int = 10000, anomaly_rate: float = 0.02) -> pd.DataFrame:
    """Generate synthetic network event data with injected anomalies."""
    rng = np.random.default_rng(42)
    n_anomalies = int(n * anomaly_rate)
    n_normal = n - n_anomalies

    normal = pd.DataFrame({
        "bytes_in": rng.lognormal(10, 1.2, n_normal),
        "bytes_out": rng.lognormal(9, 1.0, n_normal),
        "conn_count": rng.poisson(40, n_normal),
        "port_entropy": rng.beta(8, 2, n_normal),
        "failed_auth": rng.poisson(0.3, n_normal),
        "duration_sec": rng.exponential(120, n_normal),
    })

    anomalies = pd.DataFrame({
        "bytes_in": rng.lognormal(15, 1.5, n_anomalies),       # exfiltration-scale transfers
        "bytes_out": rng.lognormal(8, 1.0, n_anomalies),
        "conn_count": rng.poisson(5000, n_anomalies),           # port scan behavior
        "port_entropy": rng.beta(2, 8, n_anomalies),            # concentrated ports
        "failed_auth": rng.poisson(25, n_anomalies),            # brute force
        "duration_sec": rng.exponential(5, n_anomalies),
    })

    return pd.concat([normal, anomalies], ignore_index=True).sample(frac=1, random_state=42)


def train(df: pd.DataFrame, contamination: float = 0.02):
    scaler = StandardScaler()
    X = scaler.fit_transform(df[FEATURES])

    model = IsolationForest(
        n_estimators=200,
        contamination=contamination,
        random_state=42,
        n_jobs=-1,
    )
    model.fit(X)

    joblib.dump({"model": model, "scaler": scaler, "features": FEATURES}, "model.joblib")
    print(f"Trained on {len(df)} events. Model saved to model.joblib")

    scores = model.decision_function(X)
    flagged = (model.predict(X) == -1).sum()
    print(f"Flagged {flagged} events ({flagged/len(df):.1%}) | score range [{scores.min():.3f}, {scores.max():.3f}]")
    return model


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", help="CSV of network events (omit to use synthetic data)")
    args = parser.parse_args()

    df = pd.read_csv(args.data) if args.data else generate_sample_data()
    train(df)
