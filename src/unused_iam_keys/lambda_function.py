"""
Lambda: unused_iam_keys
Disables IAM access keys that haven't been used in 90+ days (security risk reduction).

Upgrades over base version:
- DRY_RUN mode: when enabled, logs what WOULD be disabled without actually disabling
- Security risk report: this Lambda's value is risk reduction, not direct $ savings,
  so the summary reports risk-days-eliminated rather than a dollar figure
- Structured summary returned at the end of every run
"""
import boto3
import os
from datetime import datetime, timezone

DRY_RUN = os.environ.get("DRY_RUN", "true").lower() == "true"
UNUSED_THRESHOLD_DAYS = int(os.environ.get("UNUSED_THRESHOLD_DAYS", "90"))


def lambda_handler(event, context):
    iam = boto3.client("iam")

    now = datetime.now(timezone.utc)
    stale_keys = []

    users = iam.list_users()["Users"]
    for user in users:
        username = user["UserName"]
        keys = iam.list_access_keys(UserName=username)["AccessKeyMetadata"]

        for key in keys:
            key_id = key["AccessKeyId"]
            if key["Status"] != "Active":
                continue

            last_used_resp = iam.get_access_key_last_used(AccessKeyId=key_id)
            last_used_date = last_used_resp.get("AccessKeyLastUsed", {}).get("LastUsedDate")

            if last_used_date:
                days_unused = (now - last_used_date).days
            else:
                # Key has never been used since creation
                days_unused = (now - key["CreateDate"]).days

            if days_unused >= UNUSED_THRESHOLD_DAYS:
                stale_keys.append({
                    "username": username,
                    "access_key_id": key_id,
                    "days_unused": days_unused,
                })

    disabled = []
    for key in stale_keys:
        if DRY_RUN:
            print(f"[DRY RUN] Would disable key {key['access_key_id']} for user {key['username']} "
                  f"(unused {key['days_unused']} days)")
        else:
            iam.update_access_key(
                UserName=key["username"],
                AccessKeyId=key["access_key_id"],
                Status="Inactive",
            )
            print(f"[DISABLED] Key {key['access_key_id']} for user {key['username']} "
                  f"(unused {key['days_unused']} days)")
        disabled.append(key)

    summary = {
        "lambda": "unused_iam_keys",
        "dry_run": DRY_RUN,
        "timestamp": now.isoformat(),
        "keys_flagged": len(disabled),
        "total_risk_days_eliminated": sum(k["days_unused"] for k in disabled),
        "details": disabled,
    }

    print(f"[SUMMARY] {summary}")
    return summary
