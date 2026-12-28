# Evidence for each marking criterion

Save screenshots in `docs/evidence/` and link them here. **Capture them before cleanup.** Hide your AWS account number if the repository is public.

| Criterion | Marks | Where it is implemented | What to capture | Link |
|---|---|---|---|---|
| Automated cloud ML pipeline | 10 | `pipeline/definition.py`, `train.yml` | Pipeline graph with all steps green, and the workflow 2 run | |
| Registration gate and failure test | 10 | `ml/gate.json`, `ml/evaluate.py`, `ml/local_gate_test.py` | Output of the local gate test. Optional: workflow 2 with *corrupt_labels* ticked, stopping at RejectModel | |
| Registry, versioning and approval | 10 | Register step, README step 6 | Versions 1 and 2, first pending and then approved, with metrics | |
| Separate CI/CD deployment | 10 | `deploy.yml`, `pipeline/deploy.py` | Workflow 3 run, with the smoke tests visible | |
| Authenticated inference and verification | 7 | `app/check_auth.py`, `deploy.py` | 403 without credentials, answer with credentials, "verified: version N is live" | |
| Rollback strategy | 3 | `deploy.py --version`, decision note | Decision note. Optional: a rollback run | |
| FM integration and relevance | 10 | `app/clients.py`, `app/triage.py` | Output of ticket T1 with `draft_source: foundation model` | |
| Output validation | 8 | `app/validation.py` | `--simulate bad-output` and the test results | |
| PII handling | 8 | `app/privacy.py`, guardrail | Ticket T1 showing `masked_message` and `masked_items` | |
| Output safety and guardrails | 8 | `infra/template.yaml`, `app/validation.py` | Guardrail settings page, `--simulate unsafe-output`, ticket T3 | |
| Dependency failure handling | 6 | `app/triage.py` | `--simulate fm-down` and `--simulate ml-down` | |
| Architecture diagram | 3 | `docs/architecture.png` | Already in the README | |
| Repository and instructions | 3 | `README.md` | Workflow 1 run, green | |
| Demo and evidence | 4 | This page | Video link: | |
