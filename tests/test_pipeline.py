import io
import json

import pytest

import deploy
from definition import build


def test_only_the_gate_can_reach_registration():
    steps = build("bucket", "role", "runs/1")["Steps"]
    assert [s["Name"] for s in steps] == ["Train", "Evaluate", "QualityGate"]
    gate = steps[2]["Arguments"]
    assert gate["IfSteps"][0]["Arguments"]["ModelApprovalStatus"] == "PendingManualApproval"
    assert gate["ElseSteps"][0]["Type"] == "Fail"


class FakeSageMaker:
    """A tiny in-memory SageMaker with three versions; version 3 is not approved."""

    def __init__(self):
        self.packages = [{"ModelPackageVersion": v, "ModelPackageArn": f"arn:{v}", "ModelApprovalStatus": s}
                         for v, s in ((3, "PendingManualApproval"), (2, "Approved"), (1, "Approved"))]
        self.models, self.configs, self.live = {}, {}, None

    def get_paginator(self, _):
        return self

    def paginate(self, **_):
        return [{"ModelPackageSummaryList": self.packages}]

    def create_model(self, ModelName, PrimaryContainer, **_):
        self.models[ModelName] = PrimaryContainer

    def create_endpoint_config(self, EndpointConfigName, ProductionVariants):
        self.configs[EndpointConfigName] = ProductionVariants

    def create_endpoint(self, EndpointName, EndpointConfigName):
        self.live = EndpointConfigName

    update_endpoint = create_endpoint

    def describe_endpoint(self, EndpointName):
        if self.live is None:
            raise deploy.ClientError({"Error": {"Code": "ValidationException", "Message": "Could not find endpoint"}}, "DescribeEndpoint")
        return {"EndpointStatus": "InService", "EndpointConfigName": self.live}

    def describe_endpoint_config(self, EndpointConfigName):
        return {"ProductionVariants": self.configs[EndpointConfigName]}

    def describe_model(self, ModelName):
        return {"PrimaryContainer": self.models[ModelName]}


class FakeRuntime:
    def __init__(self, broken=False):
        self.broken = broken

    def invoke_endpoint(self, Body, **_):
        category = "billing" if self.broken else deploy.SMOKE_TESTS[json.loads(Body)["text"]]
        return {"Body": io.BytesIO(json.dumps({"category": category, "confidence": 0.9}).encode())}


def test_newest_approved_version_is_deployed_then_rolled_back():
    sm = FakeSageMaker()
    deploy.deploy(sm, FakeRuntime(), "role")
    assert deploy.live_package(sm) == "arn:2"
    deploy.deploy(sm, FakeRuntime(), "role", version=1)
    assert deploy.live_package(sm) == "arn:1"


@pytest.mark.parametrize("version", [3, 99])
def test_unapproved_or_missing_version_is_refused(version):
    with pytest.raises(SystemExit):
        deploy.deploy(FakeSageMaker(), FakeRuntime(), "role", version=version)


def test_failed_check_restores_previous_model():
    sm = FakeSageMaker()
    deploy.deploy(sm, FakeRuntime(), "role", version=1)
    with pytest.raises(SystemExit):
        deploy.deploy(sm, FakeRuntime(broken=True), "role", version=2)
    assert deploy.live_package(sm) == "arn:1"
