# ShopDesk: safe message triage for an online shop

ShopDesk helps support agents at an online shop. A custom ML model sorts each customer message into **billing**, **delivery**, **returns** or **account**. A managed foundation model then writes a short summary and a draft reply. A person always reviews the draft before anything is sent.

![Architecture](docs/architecture.png)

- [Proposal](docs/PROPOSAL.md)
- [Technical decision note](docs/TECHNICAL_DECISION_NOTE.pdf) (one page)
- [Evidence for each marking criterion](docs/EVIDENCE.md)

## What is in the repository

| Path | What it does |
|---|---|
| `ml/` | Training, evaluation, release gate thresholds, serving code and the local failure test |
| `pipeline/` | SageMaker pipeline definition, deployment, rollback and cleanup |
| `app/` | The triage app: masking, model calls, output checks and fallback |
| `infra/template.yaml` | CloudFormation: storage, model registry, guardrail and IAM roles |
| `.github/workflows/` | 1 - Tests, 2 - Train and register, 3 - Deploy approved model |
| `data/` | Synthetic messages and the script that makes them |
| `tests/` | Automated tests, no AWS account needed |

## Run it locally (no AWS needed)

```bash
pip install -r requirements.txt
python data/generate_data.py     # optional, the data is already included
python ml/local_gate_test.py     # good model passes, bad model is blocked
pytest -q
```

## Run it on AWS

Everything runs in **ap-south-1** (Mumbai). Nova 2 Lite is reached there through its global inference profile, so Bedrock may process the masked text in another region. Use an account you are allowed to create IAM roles in. The commands below work in AWS CloudShell, which is already signed in.

### 1. Push this repository to GitHub

The workflows run from the `main` branch.

### 2. Get your GitHub identity prefix

New GitHub repositories include numeric ids in the identity they present to AWS. For a public repository:

```bash
python3 -c "import json,sys,urllib.request as u; r=json.load(u.urlopen('https://api.github.com/repos/'+sys.argv[1])); print('repo:%s@%s/%s@%s' % (r['owner']['login'], r['owner']['id'], r['name'], r['id']))" OWNER/REPO
```

For a private repository, run `gh api repos/OWNER/REPO/actions/oidc/customization/sub` and use `sub_claim_prefix`. Repositories created before 15 July 2026 use `repo:OWNER/REPO`.

### 3. Create the AWS resources

```bash
aws cloudformation deploy --region ap-south-1 --stack-name shopdesk \
  --template-file infra/template.yaml --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides GitHubSubjectPrefix="PASTE_THE_PREFIX"

aws cloudformation describe-stacks --region ap-south-1 --stack-name shopdesk --query "Stacks[0].Outputs" --output table
```

If the account already has a GitHub OIDC provider, add `CreateGitHubProvider=no` to the overrides.

### 4. Tell GitHub which role to use

In the GitHub repository, open Settings > Secrets and variables > Actions > Variables. Add `AWS_ROLE_ARN` with the `GitHubRoleArn` value from step 3. This is a role name, not a secret. No AWS keys are stored in GitHub.

### 5. Train and register

In GitHub, open Actions > **2 - Train and register** > Run workflow. If the model passes the gate, version 1 appears in the registry as *PendingManualApproval*.

Run it a second time to get version 2, so there is a version to roll back to.

### 6. Approve

GitHub Actions is not allowed to approve models. Approve in SageMaker Studio, or with your own AWS identity:

```bash
aws sagemaker list-model-packages --region ap-south-1 --model-package-group-name shopdesk-classifier \
  --query "ModelPackageSummaryList[].[ModelPackageVersion,ModelApprovalStatus,ModelPackageArn]" --output table

aws sagemaker update-model-package --region ap-south-1 --model-approval-status Approved \
  --approval-description "Passed the gate, metrics reviewed" --model-package-arn "PASTE_THE_ARN"
```

### 7. Deploy

Run **3 - Deploy approved model**. It deploys the newest approved version, checks which version is live and sends four test messages.

### 8. Use it

```bash
pip install -r requirements.txt
python app/check_auth.py                              # unsigned call is refused, signed call works
python app/triage.py --ticket T1                      # full flow, with personal data masked
python app/triage.py --ticket T3                      # prompt injection attempt
python app/triage.py --ticket T1 --simulate fm-down
python app/triage.py --ticket T1 --simulate ml-down
python app/triage.py --ticket T1 --simulate unsafe-output
python app/triage.py --ticket T1 --simulate bad-output
```

`fm-down` and `ml-down` cause a real connection or service error. `unsafe-output` and `bad-output` feed a fixed bad answer to the validator, because a real model cannot be relied on to misbehave on request.

### 9. Roll back

Run workflow 3 with an older approved version number, such as `1`. Then check it with `python pipeline/deploy.py --show`.

### 10. Clean up

Capture your evidence first, then:

```bash
python pipeline/cleanup.py
```

Also delete the `/aws/sagemaker/` log groups in CloudWatch if you do not need them.

## Costs

Training and evaluation each use one small `ml.t3.medium` machine for a few minutes per run. The endpoint is serverless, so it does not charge for compute while idle, and Bedrock charges per token. Set an AWS budget alert before you start.

## If something fails

| Message | Fix |
|---|---|
| `Not authorized to perform sts:AssumeRoleWithWebIdentity` | The prefix from step 2 does not match. Check it and run step 3 again. |
| `ResourceLimitExceeded` for a machine type | Your account's limit for it is 0. Choose a type your account allows in `pipeline/common.py`, or ask for an increase in Service Quotas. |
| `ResourceLimitExceeded` for serverless memory or concurrency | Lower `MemorySizeInMB` or `MaxConcurrency` in `pipeline/deploy.py`. |
| `AccessDeniedException` from Bedrock | Check that your identity can use Bedrock and that Nova 2 Lite opens in the Bedrock playground. |

## Known limits

- The data is synthetic and small, so the score does not predict results on real messages. Test phrases are kept out of the training set to make the score fairer.
- Pattern-based masking can miss unusual names or addresses. The guardrail adds a second check for emails, phone numbers and cards.
- `ml-down` and `fm-down` protect the agent from errors, but do not retry the message later.

## Contributions and reused code

**My work**

- Set up the AWS account, the GitHub repository and the keyless connection between them, and created the cloud resources from the CloudFormation template.
- Ran the training pipeline on AWS. The first runs failed because the new account had a limit of 0 for the chosen machine type, and then because no GPU machine was available. I checked the account's limits and job status, and moved training to a machine type the account allows.
- Reviewed the evaluation results and approved model versions 1 and 2.
- Deployed both versions through the deployment workflow, rolled back to version 1 and confirmed which version was live.
- Tested the live system: authenticated and unauthenticated calls, personal data masking, a prompt attack, unsafe and badly formatted output, and an outage of each model.
- Collected the evidence.

**AI assistance**

- The use case, code, tests and documents were drafted with an AI assistant (Claude), which also guided the setup and troubleshooting.

**Reused code**

- No workshop code was copied. The project uses scikit-learn, boto3, Amazon SageMaker AI and Amazon Bedrock.
