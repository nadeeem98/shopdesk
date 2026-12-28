# Evidence for each marking criterion

**Demo video:** _add your video link here_

GitHub Actions runs: [tests](https://github.com/nadeeem98/shopdesk/actions/workflows/ci.yml), [training](https://github.com/nadeeem98/shopdesk/actions/workflows/train.yml), [deployment](https://github.com/nadeeem98/shopdesk/actions/workflows/deploy.yml)

## A. Model deployment and inference

| Criterion | Marks | Code | Evidence |
|---|---|---|---|
| Automated cloud ML pipeline | 10 | [definition.py](../pipeline/definition.py), [train.yml](../.github/workflows/train.yml) | [Training workflow run](2_training.png), [all pipeline steps succeeded](3_pipeline_steps.png) |
| Registration gate and failure test | 10 | [gate.json](../ml/gate.json), [evaluate.py](../ml/evaluate.py), [local_gate_test.py](../ml/local_gate_test.py) | [Good model passes, bad model is blocked](4_gate_test.png), [score measured on AWS](5_scores.png) |
| Registry, versioning and approval | 10 | [definition.py](../pipeline/definition.py) | [Version 2 pending](6_pending.png), [both versions approved](7_approved_models.png) |
| Separate CI/CD deployment | 10 | [deploy.yml](../.github/workflows/deploy.yml), [deploy.py](../pipeline/deploy.py) | [Deployment workflow run](8_deploy.png) |
| Authenticated inference and verification | 7 | [check_auth.py](../app/check_auth.py) | [403 without credentials, answer with credentials](9_auth.png) |
| Rollback strategy | 3 | [deploy.py](../pipeline/deploy.py), [decision note](TECHNICAL_DECISION_NOTE.pdf) | [Rollback run to version 1](10_rollback_model1.png) |

## B. Foundation model integration

| Criterion | Marks | Code | Evidence |
|---|---|---|---|
| FM integration and relevance | 10 | [clients.py](../app/clients.py), [triage.py](../app/triage.py) | [Ticket T1, full flow](11_ticket_t1.png) |
| Output validation | 8 | [validation.py](../app/validation.py) | [Badly formatted output rejected](12_bad_output.png) |
| Sensitive data and PII | 8 | [privacy.py](../app/privacy.py) | [Ticket T1, masked before the model calls](11_ticket_t1.png) |
| Output safety and guardrails | 8 | [template.yaml](../infra/template.yaml), [validation.py](../app/validation.py) | [Guardrail settings](13_guardrails.png), [unsafe output rejected](14_unsafe_output.png), [real prompt attack blocked](15_attack_blocked.png) |
| Dependency failure handling | 6 | [triage.py](../app/triage.py) | [Foundation model down](16_fm_down.png), [ML model down](17_ml_down.png) |

## C. Documentation

| Criterion | Marks | Evidence |
|---|---|---|
| Architecture diagram | 3 | [Diagram](architecture.png) |
| Repository and instructions | 3 | [README](../README.md), [automated tests pass](1_Tests.png) |
| Demo and evidence | 4 | Video link above, and this page |
