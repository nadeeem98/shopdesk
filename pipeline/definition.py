"""SageMaker pipeline: train -> evaluate -> gate -> register (or stop)."""
from common import EVALUATE_INSTANCE, IMAGE, MODEL_GROUP, REGION, TRAIN_INSTANCE


def get(path):
    return {"Get": path}


def join(*values):
    return {"Std:Join": {"On": "/", "Values": list(values)}}


def s3_input(name, uri, path):
    return {
        "InputName": name,
        "AppManaged": False,
        "S3Input": {
            "S3Uri": uri, "LocalPath": path, "S3DataType": "S3Prefix", "S3InputMode": "File",
            "S3DataDistributionType": "FullyReplicated", "S3CompressionType": "None",
        },
    }


def build(bucket, role, run_prefix):
    """run_prefix is the S3 folder with this commit's code and data."""
    base = f"s3://{bucket}/{run_prefix}"
    model = get("Steps.Train.ModelArtifacts.S3ModelArtifacts")
    evaluation = [f"s3://{bucket}/evaluation", get("Execution.PipelineExecutionId")]

    train = {
        "Name": "Train",
        "Type": "Training",
        "Arguments": {
            "AlgorithmSpecification": {"TrainingInputMode": "File", "TrainingImage": IMAGE},
            "RoleArn": role,
            "OutputDataConfig": {"S3OutputPath": f"s3://{bucket}/models"},
            "ResourceConfig": {"InstanceCount": 1, "InstanceType": TRAIN_INSTANCE, "VolumeSizeInGB": 10},
            "StoppingCondition": {"MaxRuntimeInSeconds": 900},
            "InputDataConfig": [{
                "ChannelName": "train",
                "DataSource": {"S3DataSource": {
                    "S3DataType": "S3Prefix", "S3Uri": f"{base}/data/train.csv",
                    "S3DataDistributionType": "FullyReplicated",
                }},
            }],
            "HyperParameters": {
                "corrupt-labels": get("Parameters.CorruptLabels"),
                "sagemaker_program": '"train.py"',
                "sagemaker_submit_directory": f'"{base}/sourcedir.tar.gz"',
                "sagemaker_region": f'"{REGION}"',
            },
        },
    }
    evaluate = {
        "Name": "Evaluate",
        "Type": "Processing",
        "Arguments": {
            "RoleArn": role,
            "AppSpecification": {
                "ImageUri": IMAGE,
                "ContainerEntrypoint": ["python3", "/opt/ml/processing/input/code/evaluate.py"],
            },
            "ProcessingResources": {
                "ClusterConfig": {"InstanceType": EVALUATE_INSTANCE, "InstanceCount": 1, "VolumeSizeInGB": 10},
            },
            "StoppingCondition": {"MaxRuntimeInSeconds": 900},
            "ProcessingInputs": [
                s3_input("model", model, "/opt/ml/processing/model"),
                s3_input("test", f"{base}/data/test.csv", "/opt/ml/processing/test"),
                s3_input("code", f"{base}/code/", "/opt/ml/processing/input/code"),
            ],
            "ProcessingOutputConfig": {"Outputs": [{
                "OutputName": "evaluation",
                "AppManaged": False,
                "S3Output": {"S3Uri": join(*evaluation), "LocalPath": "/opt/ml/processing/evaluation", "S3UploadMode": "EndOfJob"},
            }]},
        },
        "PropertyFiles": [{"PropertyFileName": "Report", "OutputName": "evaluation", "FilePath": "evaluation.json"}],
    }
    register = {
        "Name": "Register",
        "Type": "RegisterModel",
        "Arguments": {
            "ModelPackageGroupName": MODEL_GROUP,
            "ModelApprovalStatus": "PendingManualApproval",
            "ModelMetrics": {"ModelQuality": {"Statistics": {
                "ContentType": "application/json", "S3Uri": join(*evaluation, "evaluation.json"),
            }}},
            "InferenceSpecification": {
                "Containers": [{
                    "Image": IMAGE,
                    "ModelDataUrl": model,
                    "Environment": {
                        "SAGEMAKER_PROGRAM": "inference.py",
                        "SAGEMAKER_SUBMIT_DIRECTORY": "/opt/ml/model/code",
                        "SAGEMAKER_REGION": REGION,
                    },
                }],
                "SupportedContentTypes": ["application/json"],
                "SupportedResponseMIMETypes": ["application/json"],
                "SupportedRealtimeInferenceInstanceTypes": ["ml.m5.large"],
            },
        },
    }
    gate = {
        "Name": "QualityGate",
        "Type": "Condition",
        "Arguments": {
            "Conditions": [{
                "Type": "Equals",
                "LeftValue": {"Std:JsonGet": {
                    "PropertyFile": get("Steps.Evaluate.PropertyFiles.Report"), "Path": "gate.passed",
                }},
                "RightValue": 1,
            }],
            "IfSteps": [register],
            "ElseSteps": [{
                "Name": "RejectModel",
                "Type": "Fail",
                "Arguments": {"ErrorMessage": "Model did not pass the release gate, so it was not registered."},
            }],
        },
    }
    return {
        "Version": "2020-12-01",
        "Metadata": {},
        "Parameters": [{"Name": "CorruptLabels", "Type": "String", "DefaultValue": "no", "EnumValues": ["yes", "no"]}],
        "Steps": [train, evaluate, gate],
    }
