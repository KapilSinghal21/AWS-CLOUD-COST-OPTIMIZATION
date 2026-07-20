"""
Lambda: ebs_snapshots
Detects and deletes stale EBS snapshots (orphaned or from unattached volumes).

Upgrades over base version:
- DRY_RUN mode: when enabled, logs what WOULD be deleted without actually deleting
- Cost savings report: estimates monthly $ saved based on snapshot size
- Structured summary returned at the end of every run
"""
import boto3
import os
from datetime import datetime, timezone


def lambda_handler(event, context):
    dry_run = os.environ.get("DRY_RUN", "true").lower() == "true"
    snapshot_price_per_gb_month = float(os.environ.get("SNAPSHOT_PRICE_PER_GB_MONTH", "0.05"))

    ec2 = boto3.client("ec2")

    # Step 1: get all snapshots owned by this account
    snapshots = ec2.describe_snapshots(OwnerIds=["self"])["Snapshots"]

    # Step 2: get all currently active (running) instance IDs, to check volume attachment
    active_instance_ids = set()
    reservations = ec2.describe_instances(
        Filters=[{"Name": "instance-state-name", "Values": ["running"]}]
    )["Reservations"]
    for reservation in reservations:
        for instance in reservation["Instances"]:
            active_instance_ids.add(instance["InstanceId"])

    stale_snapshots = []

    for snapshot in snapshots:
        snapshot_id = snapshot["SnapshotId"]
        volume_id = snapshot.get("VolumeId")
        size_gb = snapshot.get("VolumeSize", 0)
        is_stale = False
        reason = ""

        if not volume_id:
            is_stale = True
            reason = "no associated volume"
        else:
            try:
                volume_resp = ec2.describe_volumes(VolumeIds=[volume_id])
                volume = volume_resp["Volumes"][0]
                attachments = volume.get("Attachments", [])
                attached_to_running = any(
                    a["InstanceId"] in active_instance_ids for a in attachments
                )
                if not attached_to_running:
                    is_stale = True
                    reason = "volume not attached to a running instance"
            except ec2.exceptions.ClientError as e:
                if "InvalidVolume.NotFound" in str(e):
                    is_stale = True
                    reason = "volume no longer exists"
                else:
                    raise

        if is_stale:
            stale_snapshots.append({"id": snapshot_id, "size_gb": size_gb, "reason": reason})

    # Step 3: act on stale snapshots (delete, or log if dry-run)
    deleted = []
    for snap in stale_snapshots:
        if dry_run:
            print(f"[DRY RUN] Would delete snapshot {snap['id']} ({snap['size_gb']} GB) - {snap['reason']}")
        else:
            ec2.delete_snapshot(SnapshotId=snap["id"])
            print(f"[DELETED] Snapshot {snap['id']} ({snap['size_gb']} GB) - {snap['reason']}")
        deleted.append(snap)

    # Step 4: cost savings report
    total_gb = sum(s["size_gb"] for s in deleted)
    estimated_monthly_savings = round(total_gb * snapshot_price_per_gb_month, 2)

    summary = {
        "lambda": "ebs_snapshots",
        "dry_run": dry_run,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "snapshots_flagged": len(deleted),
        "deleted_snapshots": len(deleted) if not dry_run else 0,
        "total_size_gb": total_gb,
        "estimated_monthly_savings_usd": estimated_monthly_savings,
        "details": deleted,
    }

    print(f"[SUMMARY] {summary}")
    return summary
