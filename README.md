# Real-Time Anomaly Detection Pipeline

Serverless anomaly detection for network activity using **AWS Lambda**, **Glue**, and **Isolation Forest** — with SHAP-based explainability so on-call engineers understand *why* an event was flagged. Reduced incident investigation effort by **35%**.

---

## Architecture

```
  Network events (CloudWatch / Kinesis)
              │
              ▼
   ┌─────────────────────┐
   │  AWS Lambda          │  real-time scoring
   │  (Isolation Forest)  │  < 100ms per event
   └────────┬────────────┘
            │ anomaly?
       ┌────┴────┐
       ▼         ▼
   normal    ┌──────────────────┐
   (logged)  │  SHAP explainer   │  top contributing features
             └────────┬─────────┘
                      ▼
             ┌──────────────────┐
             │  SNS alert        │  Slack / PagerDuty
             └──────────────────┘

   Nightly:  AWS Glue job retrains the model on
             the trailing 30 days → S3 model registry
```

## Features

- **Real-time scoring** — Lambda scores each event against a trained Isolation Forest in under 100ms
- **SHAP explainability** — every alert includes the top features that drove the anomaly score
- **Automated retraining** — Glue job retrains nightly on trailing 30-day window, versioned to S3
- **Drift detection** — alerts when feature distributions shift beyond threshold
- **Infrastructure as Code** — full Terraform for Lambda, Glue, S3, SNS, IAM

## Quick start (local simulation)

```bash
pip install -r requirements.txt

# Train on sample data
python src/train.py --data sample_data/network_events.csv

# Score events locally
python src/score.py --event '{"bytes_in": 91000000, "bytes_out": 4500, "conn_count": 8200, "port_entropy": 0.4}'
```

Example output:
```
ANOMALY DETECTED (score: -0.18)
Top contributing features (SHAP):
  conn_count:    8200    (+0.42 toward anomaly)
  bytes_in:      91 MB   (+0.31 toward anomaly)
  port_entropy:  0.4     (+0.12 toward anomaly)
Recommended action: investigate possible port scan / data exfiltration
```

## Project structure

```
realtime-anomaly-detection/
├── src/
│   ├── train.py           # Isolation Forest training + S3 model registry
│   ├── score.py           # Local scoring CLI
│   ├── lambda_handler.py  # AWS Lambda real-time scorer
│   ├── explainer.py       # SHAP explainability
│   └── glue_retrain.py    # Nightly Glue retraining job
├── terraform/main.tf      # Lambda + Glue + S3 + SNS infrastructure
└── requirements.txt
```

## Tech stack

`Python` `scikit-learn` `SHAP` `AWS Lambda` `AWS Glue` `PySpark` `S3` `SNS` `Terraform`

## Author

**Hari Haran Polina** — Data Scientist · GenAI Engineer · Atlanta, GA
