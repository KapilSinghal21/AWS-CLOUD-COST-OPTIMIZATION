"""
Lambda: unused_eips
Detects and releases Elastic IPs that are allocated but not attached to any instance.

Upgrades over base version:
- DRY_RUN mode: when enabled, logs what WOULD be released without actually releasing
- Cost savings report: estimates monthly $ saved from releasing idle EIPs
- Structured summary returned at the end of every run
"""
import boto3
import os
from datetime import datetime, timezone


def lambda_handler(event, context):
    dry_run = os.environ.get("DRY_RUN", "true").lower() == "true"
    eip_price_per_hour = float(os.environ.get("EIP_PRICE_PER_HOUR", "0.005"))
    hours_per_month = 730

    ec2 = boto3.client("ec2")

    addresses = ec2.describe_addresses()["Addresses"]

    unused_eips = []
    for address in addresses:
        is_attached = bool(address.get("AssociationId"))
        if not is_attached:
            unused_eips.append({
                "allocation_id": address.get("AllocationId"),
                "public_ip": address.get("PublicIp"),
            })

    released = []
    for eip in unused_eips:
        if dry_run:
            print(f"[DRY RUN] Would release EIP {eip['public_ip']} (AllocationId: {eip['allocation_id']})")
        else:
            ec2.release_address(AllocationId=eip["allocation_id"])
            print(f"[RELEASED] EIP {eip['public_ip']} (AllocationId: {eip['allocation_id']})")
        released.append(eip)

    estimated_monthly_savings = round(len(released) * eip_price_per_hour * hours_per_month, 2)

    summary = {
        "lambda": "unused_eips",
        "dry_run": dry_run,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "eips_flagged": len(released),
        "released_eips": len(released) if not dry_run else 0,
        "estimated_monthly_savings_usd": estimated_monthly_savings,
        "details": released,
    }

    print(f"[SUMMARY] {summary}")
    return summary
