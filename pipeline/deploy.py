"""Deploy an approved model version and verify it. Rollback is the same command with --version."""
import argparse
import json
import sys
import time

import boto3
from botocore.exceptions import ClientError

from common import ENDPOINT, MODEL_GROUP, REGION, stack_outputs

SMOKE_TESTS = {
    "I was charged twice for my order": "billing",
    "My parcel has not arrived yet": "delivery",
    "The kettle arrived broken and I want to return it": "returns",
    "I forgot my password and cannot log in": "account",
}


def choose_version(sm, version=None):
    """Return the requested version, or the newest approved one. Never an unapproved one."""
    pages = sm.get_paginator("list_model_packages").paginate(
        ModelPackageGroupName=MODEL_GROUP, SortBy="CreationTime", SortOrder="Descending")
    packages = [p for page in pages for p in page["ModelPackageSummaryList"]]
    if version is not None:
        packages = [p for p in packages if p["ModelPackageVersion"] == version]
        if not packages:
            raise SystemExit(f"Version {version} does not exist")
    approved = [p for p in packages if p["ModelApprovalStatus"] == "Approved"]
    if not approved:
        raise SystemExit("Refusing to deploy: no approved model version found")
    return max(approved, key=lambda p: p["ModelPackageVersion"])


def endpoint_state(sm):
    try:
        return sm.describe_endpoint(EndpointName=ENDPOINT)
    except ClientError as error:
        if "Could not find" in str(error):
            return None
        raise


def wait_in_service(sm, config):
    while True:
        state = sm.describe_endpoint(EndpointName=ENDPOINT)
        if state["EndpointStatus"] not in ("Creating", "Updating", "SystemUpdating", "RollingBack"):
            break
        print("  endpoint", state["EndpointStatus"], flush=True)
        time.sleep(20)
    if state["EndpointStatus"] != "InService" or state["EndpointConfigName"] != config:
        raise RuntimeError(f"endpoint is {state['EndpointStatus']}: {state.get('FailureReason', 'update did not apply')}")


def live_package(sm):
    """Follow endpoint -> config -> model to see which registry version is really live."""
    config = sm.describe_endpoint(EndpointName=ENDPOINT)["EndpointConfigName"]
    model = sm.describe_endpoint_config(EndpointConfigName=config)["ProductionVariants"][0]["ModelName"]
    details = sm.describe_model(ModelName=model)
    container = details.get("PrimaryContainer") or details["Containers"][0]
    return container["ModelPackageName"]


def verify(sm, runtime, package_arn):
    if live_package(sm) != package_arn:
        raise RuntimeError("the live model is not the version we deployed")
    for text, expected in SMOKE_TESTS.items():
        response = runtime.invoke_endpoint(
            EndpointName=ENDPOINT, ContentType="application/json", Accept="application/json",
            Body=json.dumps({"text": text}))
        answer = json.loads(response["Body"].read())
        print(f"  {expected:<9} -> {answer}")
        if answer.get("category") != expected:
            raise RuntimeError(f"smoke test failed for: {text}")


def deploy(sm, runtime, role, version=None):
    package = choose_version(sm, version)
    number, arn = package["ModelPackageVersion"], package["ModelPackageArn"]
    name = f"shopdesk-v{number}-{int(time.time())}"
    print(f"deploying version {number} as {name}")
    sm.create_model(ModelName=name, ExecutionRoleArn=role, PrimaryContainer={"ModelPackageName": arn})
    sm.create_endpoint_config(EndpointConfigName=name, ProductionVariants=[{
        "VariantName": "main", "ModelName": name,
        "ServerlessConfig": {"MemorySizeInMB": 2048, "MaxConcurrency": 2},
    }])

    current = endpoint_state(sm)
    if current and current["EndpointStatus"] == "Failed":
        sm.delete_endpoint(EndpointName=ENDPOINT)
        sm.get_waiter("endpoint_deleted").wait(EndpointName=ENDPOINT)
        current = None
    if current:
        sm.update_endpoint(EndpointName=ENDPOINT, EndpointConfigName=name)
    else:
        sm.create_endpoint(EndpointName=ENDPOINT, EndpointConfigName=name)

    try:
        wait_in_service(sm, name)
        verify(sm, runtime, arn)
    except Exception as error:
        print("verification failed:", error)
        state = endpoint_state(sm)
        if current and state["EndpointConfigName"] != current["EndpointConfigName"]:
            print("restoring the previous configuration", current["EndpointConfigName"])
            sm.update_endpoint(EndpointName=ENDPOINT, EndpointConfigName=current["EndpointConfigName"])
            wait_in_service(sm, current["EndpointConfigName"])
        raise SystemExit(1)
    print(f"verified: version {number} is live on endpoint '{ENDPOINT}'")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", type=int, help="approved version to deploy (use an older one to roll back)")
    parser.add_argument("--show", action="store_true", help="only show which version is live")
    args = parser.parse_args()
    client = boto3.client("sagemaker", region_name=REGION)
    if args.show:
        print("live model package:", live_package(client))
        sys.exit()
    deploy(client, boto3.client("sagemaker-runtime", region_name=REGION), stack_outputs()["SageMakerRoleArn"], args.version)
