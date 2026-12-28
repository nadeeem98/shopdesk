"""SageMaker pipeline: train -> evaluate -> gate -> register (or stop)."""
from common import IMAGE, INSTANCE, MODEL_GROUP, REGION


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


def processing_step(name, role, script, arguments, inputs, output_name, output_path, output_uri):
    app = {"ImageUri": IMAGE, "ContainerEntrypoint": ["python3", f"/opt/ml/processing/input/code/{script}"]}
    if arguments:
        app["ContainerArguments"] = arguments
    return {
        "Name": name,
        "Type": "Processing",
        "Arguments": {
            "RoleArn": role,
            "AppSpecification": app,
            "ProcessingResources": {
                "ClusterConfig": {"InstanceType": INSTANCE, "InstanceCount": 1, "VolumeSizeInGB": 10},
            },
            "StoppingCondition": {"MaxRuntimeInSeconds": 900},
            "ProcessingInputs": inputs,
            "ProcessingOutputConfig": {"Outputs": [{
                "OutputName": output_name,
                "AppManaged": False,
                "S3Output": {"S3Uri": output_uri, "LocalPath": output_path, "S3UploadMode": "EndOfJob"},
            }]},
        },
    }


def build(bucket, role, run_prefix):
    """run_prefix is the S3 folder with this commit's code and data."""
    base = f"s3://{bucket}/{run_prefix}"
    work = "/opt/ml/processing"
    execution = get("Execution.PipelineExecutionId")
    model_folder = [f"s3://{bucket}/models", execution]
    evaluation = [f"s3://{bucket}/evaluation", execution]
    code = s3_input("code", f"{base}/code/", f"{work}/input/code")

    train = processing_step(
        "Train", role, "train.py",
        ["--train-dir", f"{work}/train", "--model-dir", f"{work}/build",
         "--archive", f"{work}/model/model.tar.gz", "--corrupt-labels", get("Parameters.CorruptLabels")],
        [s3_input("train", f"{base}/data/train.csv", f"{work}/train"), code],
        "model", f"{work}/model", join(*model_folder))
    evaluate = processing_step(
        "Evaluate", role, "evaluate.py", [],
        [s3_input("model", join(*model_folder), f"{work}/model"),
         s3_input("test", f"{base}/data/test.csv", f"{work}/test"), code],
        "evaluation", f"{work}/evaluation", join(*evaluation))
    evaluate["DependsOn"] = ["Train"]
    evaluate["PropertyFiles"] = [
        {"PropertyFileName": "Report", "OutputName": "evaluation", "FilePath": "evaluation.json"}]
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
                    "ModelDataUrl": join(*model_folder, "model.tar.gz"),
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
