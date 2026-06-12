"""AWS Lambda handler: real-time anomaly scoring with SNS alerting."""
import json
import os

import boto3

from score import score_event

SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN", "")
MODEL_PATH = os.environ.get("MODEL_PATH", "/opt/model/model.joblib")

sns = boto3.client("sns")


def handler(event, context):
    """Triggered by Kinesis / EventBridge with network event payloads."""
    records = event.get("Records", [event])
    results = []

    for record in records:
        payload = record.get("body") or record.get("detail") or record
        if isinstance(payload, str):
            payload = json.loads(payload)

        result = score_event(payload, MODEL_PATH)
        results.append(result)

        if result["is_anomaly"] and SNS_TOPIC_ARN:
            features_text = "\n".join(
                f"  {f['feature']}: {f['value']:.1f} (shap: {f['shap']:+.3f})"
                for f in result.get("top_features", [])
            )
            sns.publish(
                TopicArn=SNS_TOPIC_ARN,
                Subject="Network anomaly detected",
                Message=(
                    f"Anomaly score: {result['score']}\n\n"
                    f"Top contributing features:\n{features_text}\n\n"
                    f"Raw event: {json.dumps(payload, default=str)[:500]}"
                ),
            )

    return {
        "statusCode": 200,
        "body": json.dumps({
            "processed": len(results),
            "anomalies": sum(1 for r in results if r["is_anomaly"]),
        }),
    }
