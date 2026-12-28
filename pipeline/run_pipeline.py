"""Upload this commit's code and data, update the SageMaker pipeline and run it."""
import argparse
import io
import json
import os
import sys
import tarfile
import time
import uuid
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

from common import MODEL_GROUP, PIPELINE, REGION, stack_outputs
from definition import build

ROOT = Path(__file__).resolve().parents[1]


def upload(s3, bucket, prefix):
    for name in ("train.csv", "test.csv"):
        s3.upload_file(str(ROOT / "data" / name), bucket, f"{prefix}/data/{name}")
    for name in ("evaluate.py", "gate.json"):
        s3.upload_file(str(ROOT / "ml" / name), bucket, f"{prefix}/code/{name}")
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name in ("train.py", "inference.py"):
            tar.add(str(ROOT / "ml" / name), arcname=name)
    s3.put_object(Bucket=bucket, Key=f"{prefix}/sourcedir.tar.gz", Body=buffer.getvalue())


def save_pipeline(sm, definition, role):
    body = {"PipelineName": PIPELINE, "PipelineDefinition": json.dumps(definition), "RoleArn": role}
    try:
        sm.update_pipeline(**body)
    except ClientError as error:
        if error.response["Error"]["Code"] not in ("ResourceNotFound", "ValidationException"):
            raise
        sm.create_pipeline(ClientRequestToken=uuid.uuid4().hex, **body)  # first run


def wait(sm, arn):
    while True:
        run = sm.describe_pipeline_execution(PipelineExecutionArn=arn)
        if run["PipelineExecutionStatus"] not in ("Executing", "Stopping"):
            break
        print("  running...", flush=True)
        time.sleep(30)
    steps = sm.list_pipeline_execution_steps(PipelineExecutionArn=arn, SortOrder="Ascending")["PipelineExecutionSteps"]
    for step in steps:
        print(f"  {step['StepName']:<12} {step['StepStatus']}  {step.get('FailureReason', '')}")
    return run["PipelineExecutionStatus"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--corrupt-labels", action="store_true", help="train a bad model to show the gate rejecting it")
    args = parser.parse_args()

    out = stack_outputs()
    prefix = f"runs/{os.environ.get('GITHUB_SHA', 'local')[:8]}-{int(time.time())}"
    upload(boto3.client("s3", region_name=REGION), out["BucketName"], prefix)
    sm = boto3.client("sagemaker", region_name=REGION)
    save_pipeline(sm, build(out["BucketName"], out["SageMakerRoleArn"], prefix), out["SageMakerRoleArn"])
    arn = sm.start_pipeline_execution(
        PipelineName=PIPELINE,
        ClientRequestToken=uuid.uuid4().hex,
        PipelineParameters=[{"Name": "CorruptLabels", "Value": "yes" if args.corrupt_labels else "no"}],
    )["PipelineExecutionArn"]
    print("started", arn)
    status = wait(sm, arn)
    print("pipeline", status)
    if status == "Succeeded":
        print(f"New version in '{MODEL_GROUP}' is waiting for manual approval.")
    return 0 if status == "Succeeded" else 1


if __name__ == "__main__":
    sys.exit(main())
