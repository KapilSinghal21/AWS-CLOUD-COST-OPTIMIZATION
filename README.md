# AWS Cloud Cost Optimization

An automated cost optimization suite using AWS Lambda functions that identify and clean up stale/unused AWS resources — reducing cloud bills without any manual effort.

Each Lambda runs on a weekly schedule via EventBridge and targets a different type of wasted resource.

---

## What it does

| Lambda | Resource | Action |
|---|---|---|
| `ebs_snapshots` | EBS Snapshots | Deletes snapshots not linked to any active volume or instance |
| `unused_eips` | Elastic IPs | Releases EIPs that are allocated but not attached to any instance |
| `idle_ec2` | EC2 Instances | Tags stopped instances idle for 7+ days as `Stale` for review |
| `unused_iam_keys` | IAM Access Keys | Disables active access keys unused for 90+ days |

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
4. Under **Configuration → Permissions**, attach an IAM role with least-privilege permissions (see below)
5. Add a trigger: **EventBridge → Create new rule → Schedule expression** → `rate(7 days)`

---

## IAM permissions needed

Each Lambda needs its own execution role. Attach only what's required:

**ebs_snapshots**
```json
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
```json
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
```json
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
```json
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

```bash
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

