import boto3
from datetime import datetime, timezone, timedelta

UNUSED_DAYS_THRESHOLD = 90  # Disable keys unused for more than 90 days

def lambda_handler(event, context):
    iam = boto3.client('iam')

    # Get all IAM users
    users_response = iam.list_users()
    disabled_count = 0

    for user in users_response['Users']:
        username = user['UserName']

        # Get access keys for this user
        keys_response = iam.list_access_keys(UserName=username)

        for key in keys_response['AccessKeyMetadata']:
            key_id = key['AccessKeyId']
            status = key['Status']

            if status != 'Active':
                continue  # Skip already inactive keys

            # Check last used date
            key_last_used = iam.get_access_key_last_used(AccessKeyId=key_id)
            last_used_date = key_last_used['AccessKeyLastUsed'].get('LastUsedDate')

            now = datetime.now(timezone.utc)

            if last_used_date is None:
                # Key was never used — check creation date
                created_date = key['CreateDate']
                days_since_created = (now - created_date).days
                if days_since_created > UNUSED_DAYS_THRESHOLD:
                    iam.update_access_key(UserName=username, AccessKeyId=key_id, Status='Inactive')
                    print(f"Disabled key {key_id} for user '{username}' — never used, created {days_since_created} days ago.")
                    disabled_count += 1
            else:
                days_since_used = (now - last_used_date).days
                if days_since_used > UNUSED_DAYS_THRESHOLD:
                    iam.update_access_key(UserName=username, AccessKeyId=key_id, Status='Inactive')
                    print(f"Disabled key {key_id} for user '{username}' — not used for {days_since_used} days.")
                    disabled_count += 1

    print(f"Total IAM keys disabled: {disabled_count}")
    return {"disabled_keys": disabled_count}
