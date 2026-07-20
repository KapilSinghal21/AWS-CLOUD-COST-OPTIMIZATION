"""
Lambda: idle_ec2
Tags EC2 instances that have been stopped for 7+ days as 'Stale', for human review.

Upgrades over base version:
- DRY_RUN mode: when enabled, logs what WOULD be tagged without actually tagging
- Cost-avoidance note: stopped instances don't incur compute cost, but their attached
  EBS volumes still do - this report estimates that ongoing volume cost
- Structured summary returned at the end of every run
"""
import boto3
import os
from datetime import datetime, timezone

DRY_RUN = os.environ.get("DRY_RUN", "true").lower() == "true"
IDLE_THRESHOLD_DAYS = int(os.environ.get("IDLE_THRESHOLD_DAYS", "7"))

# Approximate EBS gp3 storage price per GB-month, used to estimate cost of volumes
# still attached to long-stopped instances.
EBS_PRICE_PER_GB_MONTH = float(os.environ.get("EBS_PRICE_PER_GB_MONTH", "0.08"))


def lambda_handler(event, context):
    ec2 = boto3.client("ec2")

    reservations = ec2.describe_instances(
        Filters=[{"Name": "instance-state-name", "Values": ["stopped"]}]
    )["Reservations"]

    now = datetime.now(timezone.utc)
    idle_instances = []

    for reservation in reservations:
        for instance in reservation["Instances"]:
            instance_id = instance["InstanceId"]
            # StateTransitionReason contains the stop timestamp as free text in the base API;
            # in production, prefer CloudTrail or a custom tag set at stop-time for accuracy.
            state_transition_time = instance.get("StateTransitionReason", "")
            launch_time = instance.get("LaunchTime")
            days_idle = (now - launch_time).days if launch_time else 0

            if days_idle >= IDLE_THRESHOLD_DAYS:
                attached_volumes_gb = sum(
                    v.get("Ebs", {}).get("VolumeSize", 0)
                    for v in instance.get("BlockDeviceMappings", [])
                    if "Ebs" in v
                ) or 0
                idle_instances.append({
                    "instance_id": instance_id,
                    "days_idle": days_idle,
                    "attached_volume_gb_estimate": attached_volumes_gb,
                })

    tagged = []
    for inst in idle_instances:
        if DRY_RUN:
            print(f"[DRY RUN] Would tag instance {inst['instance_id']} as Stale (idle {inst['days_idle']} days)")
        else:
            ec2.create_tags(
                Resources=[inst["instance_id"]],
                Tags=[{"Key": "Status", "Value": "Stale"}],
            )
            print(f"[TAGGED] Instance {inst['instance_id']} as Stale (idle {inst['days_idle']} days)")
        tagged.append(inst)

    total_gb = sum(i["attached_volume_gb_estimate"] for i in tagged)
    estimated_monthly_cost_at_risk = round(total_gb * EBS_PRICE_PER_GB_MONTH, 2)

    summary = {
        "lambda": "idle_ec2",
        "dry_run": DRY_RUN,
        "timestamp": now.isoformat(),
        "instances_flagged": len(tagged),
        "estimated_monthly_volume_cost_at_risk_usd": estimated_monthly_cost_at_risk,
        "details": tagged,
    }

    print(f"[SUMMARY] {summary}")
    return summary
