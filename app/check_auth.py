"""Show that the ML endpoint rejects unsigned calls and accepts signed ones."""
import json
import sys

import boto3
from botocore import UNSIGNED
from botocore.config import Config
from botocore.exceptions import ClientError

import clients


def main():
    anonymous = boto3.client("sagemaker-runtime", region_name=clients.REGION, config=Config(signature_version=UNSIGNED))
    try:
        anonymous.invoke_endpoint(EndpointName=clients.ENDPOINT, ContentType="application/json",
                                  Body=json.dumps({"text": "Where is my parcel"}))
    except ClientError as error:
        status = error.response["ResponseMetadata"]["HTTPStatusCode"]
        print("without AWS credentials:", status, error.response["Error"]["Code"])
        if status != 403:
            return 1
    else:
        print("PROBLEM: the endpoint accepted an unsigned call")
        return 1
    print("caller:", boto3.client("sts", region_name=clients.REGION).get_caller_identity()["Arn"])
    print("with AWS credentials:   ", clients.classify("Where is my parcel"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
