# AWS Cloud Cost Optimization

An automated cost optimization suite using AWS Lambda functions that identify and clean up stale/unused AWS resources — reducing cloud bills without any manual effort.

Each Lambda runs on a weekly schedule via EventBridge and targets a different type of wasted resource. Every Lambda supports a **dry-run mode** and produces a **cost savings report** on every run.

---

## What it does

| Lambda | Resource | Action |
|---|---|---|
| `ebs_snapshots` | EBS Snapshots | Deletes snapshots not linked to any active volume or instance |
| `unused_eips` | Elastic IPs | Releases EIPs that are allocated but not attached to any instance |
| `idle_ec2` | EC2 Instances | Tags stopped instances idle for 7+ days as `Stale` for review |
| `unused_iam_keys` | IAM Access Keys | Disables active access keys unused for 90+ days |

---

## Safety first: Dry-run mode

Every Lambda checks a `DRY_RUN` environment variable, which **defaults to `true`**. In dry-run mode, each function logs exactly what it *would* delete/release/tag/disable, without taking any real action:

```
[DRY RUN] Would delete snapshot snap-0123abcd (40 GB) - volume no longer exists
```

Once you've reviewed a few weeks of dry-run logs and are confident in the logic, set `DRY_RUN=false` on the Lambda's environment variables to let it take real action. This is the same review-before-automate practice used for any automation that touches production infrastructure.

---

## Cost savings reporting

Every Lambda returns a structured summary at the end of each run:

```json
{
  "lambda": "ebs_snapshots",
  "dry_run": true,
  "timestamp": "2026-07-20T10:00:00+00:00",
  "snapshots_flagged": 4,
  "total_size_gb": 120,
  "estimated_monthly_savings_usd": 6.0,
  "details": [...]
}
```

- `ebs_snapshots` and `unused_eips` report an estimated dollar savings per month.
- `idle_ec2` reports the estimated monthly cost still being incurred by volumes attached to long-stopped instances (since stopping an instance doesn't delete its storage).
- `unused_iam_keys` reports `total_risk_days_eliminated` instead of a dollar figure, since its value is security risk reduction rather than direct cost savings.

These summaries can be forwarded to SNS/email/Slack, or aggregated across all four Lambdas into a single weekly cost-optimization report.

---

## Configuration

All thresholds and pricing assumptions are environment-configurable, not hardcoded:

| Variable | Used by | Default |
|---|---|---|
| `DRY_RUN` | All Lambdas | `true` |
| `SNAPSHOT_PRICE_PER_GB_MONTH` | ebs_snapshots | `0.05` |
| `EIP_PRICE_PER_HOUR` | unused_eips | `0.005` |
| `EBS_PRICE_PER_GB_MONTH` | idle_ec2 | `0.08` |
| `IDLE_THRESHOLD_DAYS` | idle_ec2 | `7` |
| `UNUSED_THRESHOLD_DAYS` | unused_iam_keys | `90` |

Adjust these per your AWS region's actual pricing or your organization's preferred staleness windows, without touching any code.

---

## Architecture

```
EventBridge (weekly schedule)
        │
        ├──▶ Lambda: ebs_snapshots    ──▶ Deletes stale EBS snapshots
        ├──▶ Lambda: unused_eips      ──▶ Releases unattached Elastic IPs
        ├──▶ Lambda: idle_ec2         ──▶ Tags idle stopped EC2 instances
        └──▶ Lambda: unused_iam_keys  ──▶ Disables old IAM access keys
```

---

## Project structure

```
aws-cost-optimization/
├── src/
│   ├── ebs_snapshots/
│   │   └── lambda_function.py
│   ├── unused_eips/
│   │   └── lambda_function.py
│   ├── idle_ec2/
│   │   └── lambda_function.py
│   └── unused_iam_keys/
│       └── lambda_function.py
├── tests/
│   ├── test_ebs_snapshots.py
│   └── test_unused_eips.py
├── .gitignore
└── README.md
```

---

## How to deploy each Lambda

1. Go to **AWS Console → Lambda → Create function**
2. Choose **Author from scratch**, runtime **Python 3.12**
3. Copy-paste the code from the relevant `src/` folder
4. Under **Configuration → Environment variables**, set `DRY_RUN=true` to start (recommended), plus any threshold/pricing overrides you need
5. Under **Configuration → Permissions**, attach an IAM role with least-privilege permissions (see below)
6. Add a trigger: **EventBridge → Create new rule → Schedule expression** → `rate(7 days)`
7. After reviewing a few dry-run reports in CloudWatch Logs, set `DRY_RUN=false` to enable real cleanup

---

## IAM permissions needed

Each Lambda needs its own execution role. Attach only what's required (principle of least privilege):

**ebs_snapshots**
```
{
  "Effect": "Allow",
  "Action": [
    "ec2:DescribeSnapshots",
    "ec2:DescribeInstances",
    "ec2:DescribeVolumes",
    "ec2:DeleteSnapshot"
  ],
  "Resource": "*"
}
```

**unused_eips**
```
{
  "Effect": "Allow",
  "Action": [
    "ec2:DescribeAddresses",
    "ec2:ReleaseAddress"
  ],
  "Resource": "*"
}
```

**idle_ec2**
```
{
  "Effect": "Allow",
  "Action": [
    "ec2:DescribeInstances",
    "ec2:CreateTags"
  ],
  "Resource": "*"
}
```

**unused_iam_keys**
```
{
  "Effect": "Allow",
  "Action": [
    "iam:ListUsers",
    "iam:ListAccessKeys",
    "iam:GetAccessKeyLastUsed",
    "iam:UpdateAccessKey"
  ],
  "Resource": "*"
}
```

---

## Running tests locally

```
pip install pytest boto3
pytest tests/
```

---

## Technologies used

- AWS Lambda (Python 3.12)
- AWS EventBridge (scheduled triggers)
- boto3 (AWS SDK for Python)
- pytest + unittest.mock (local testing without hitting real AWS)

---

## 👨‍💻 Author

Kapil Singhal <br>
Data & Cloud Engineer
