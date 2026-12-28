"""Delete everything this project created. Capture your evidence first."""
import boto3
from botocore.exceptions import ClientError

from common import ENDPOINT, MODEL_GROUP, PIPELINE, REGION, STACK, stack_outputs


def attempt(label, call, **kwargs):
    try:
        call(**kwargs)
        print("deleted", label)
    except ClientError as error:
        print("skipped", label, "-", error.response["Error"]["Message"])


if __name__ == "__main__":
    if input("Delete all ShopDesk AWS resources? Type yes: ").strip() != "yes":
        raise SystemExit("cancelled")
    sm = boto3.client("sagemaker", region_name=REGION)
    bucket = stack_outputs()["BucketName"]
    attempt("endpoint", sm.delete_endpoint, EndpointName=ENDPOINT)
    for page in sm.get_paginator("list_endpoint_configs").paginate(NameContains="shopdesk-v"):
        for item in page["EndpointConfigs"]:
            attempt(item["EndpointConfigName"], sm.delete_endpoint_config, EndpointConfigName=item["EndpointConfigName"])
    for page in sm.get_paginator("list_models").paginate(NameContains="shopdesk-v"):
        for item in page["Models"]:
            attempt(item["ModelName"], sm.delete_model, ModelName=item["ModelName"])
    attempt("pipeline", sm.delete_pipeline, PipelineName=PIPELINE, ClientRequestToken="c" * 32)
    for page in sm.get_paginator("list_model_packages").paginate(ModelPackageGroupName=MODEL_GROUP):
        for item in page["ModelPackageSummaryList"]:
            attempt(item["ModelPackageArn"], sm.delete_model_package, ModelPackageName=item["ModelPackageArn"])
    boto3.resource("s3", region_name=REGION).Bucket(bucket).objects.all().delete()
    print("emptied", bucket)
    boto3.client("cloudformation", region_name=REGION).delete_stack(StackName=STACK)
    print("stack deletion started; check the CloudFormation console until it is gone")
