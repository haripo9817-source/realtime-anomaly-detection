"""AWS Glue job: nightly retraining on trailing 30-day window with PySpark."""
import sys
from datetime import datetime

from awsglue.context import GlueContext
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext

args = getResolvedOptions(sys.argv, ["JOB_NAME", "events_path", "model_bucket"])

sc = SparkContext()
glue = GlueContext(sc)
spark = glue.spark_session

# 1. Load trailing 30 days of events from S3 (parquet)
events = (
    spark.read.parquet(args["events_path"])
    .filter("event_date >= date_sub(current_date(), 30)")
)
print(f"Loaded {events.count()} events for retraining")

# 2. Aggregate to feature vectors per connection
features = events.groupBy("connection_id").agg(
    {"bytes_in": "sum", "bytes_out": "sum", "port": "approx_count_distinct",
     "failed_auth": "sum", "duration_sec": "avg"}
)

# 3. Convert to pandas for sklearn training (sampled if huge)
pdf = features.sample(fraction=min(1.0, 500_000 / max(features.count(), 1))).toPandas()

# 4. Train and version the model to S3
import boto3
import joblib
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

feature_cols = [c for c in pdf.columns if c != "connection_id"]
scaler = StandardScaler()
X = scaler.fit_transform(pdf[feature_cols])

model = IsolationForest(n_estimators=200, contamination=0.02, random_state=42)
model.fit(X)

version = datetime.utcnow().strftime("%Y%m%d-%H%M")
local_path = f"/tmp/model-{version}.joblib"
joblib.dump({"model": model, "scaler": scaler, "features": feature_cols}, local_path)

s3 = boto3.client("s3")
s3.upload_file(local_path, args["model_bucket"], f"models/model-{version}.joblib")
s3.upload_file(local_path, args["model_bucket"], "models/model-latest.joblib")

print(f"Model version {version} uploaded to s3://{args['model_bucket']}/models/")
