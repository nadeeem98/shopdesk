"""Names and settings shared by the pipeline, the deployment and the app."""
import os

import boto3

REGION = "ap-south-1"  # fixed, so the console or shell region cannot send commands elsewhere
STACK = "shopdesk"
PIPELINE = "shopdesk-training"
MODEL_GROUP = "shopdesk-classifier"
ENDPOINT = "shopdesk-classifier"
# New AWS accounts have a limit of 0 for many machine types. These two are allowed by default
# on the account used here. The model does not need the GPU that ml.g5.xlarge has.
TRAIN_INSTANCE = os.environ.get("SHOPDESK_TRAIN_INSTANCE", "ml.g5.xlarge")
EVALUATE_INSTANCE = os.environ.get("SHOPDESK_EVALUATE_INSTANCE", "ml.t3.medium")
# The scikit-learn image that AWS publishes for ap-south-1.
IMAGE = "720646828776.dkr.ecr.ap-south-1.amazonaws.com/sagemaker-scikit-learn:1.2-1-cpu-py3"


def stack_outputs():
    stack = boto3.client("cloudformation", region_name=REGION).describe_stacks(StackName=STACK)["Stacks"][0]
    return {o["OutputKey"]: o["OutputValue"] for o in stack["Outputs"]}
