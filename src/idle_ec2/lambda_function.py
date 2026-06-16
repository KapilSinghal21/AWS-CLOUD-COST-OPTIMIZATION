import boto3
from datetime import datetime, timezone, timedelta

IDLE_DAYS_THRESHOLD = 7  # Tag instances stopped for more than 7 days

def lambda_handler(event, context):
    ec2 = boto3.client('ec2')

    # Get all stopped instances
    response = ec2.describe_instances(
        Filters=[{'Name': 'instance-state-name', 'Values': ['stopped']}]
    )

    now = datetime.now(timezone.utc)
    tagged_count = 0

    for reservation in response['Reservations']:
        for instance in reservation['Instances']:
            instance_id = instance['InstanceId']
            launch_time = instance['LaunchTime']

            # Check how long the instance has been around
            days_old = (now - launch_time).days

            if days_old > IDLE_DAYS_THRESHOLD:
                # Tag it as stale so the team knows to review/terminate it
                ec2.create_tags(
                    Resources=[instance_id],
                    Tags=[
                        {'Key': 'Status', 'Value': 'Stale'},
                        {'Key': 'StaleReason', 'Value': f'Stopped for more than {IDLE_DAYS_THRESHOLD} days'},
                        {'Key': 'FlaggedOn', 'Value': str(now.date())}
                    ]
                )
                print(f"Tagged instance {instance_id} as Stale — stopped and {days_old} days old.")
                tagged_count += 1

    print(f"Total idle instances tagged: {tagged_count}")
    return {"tagged_instances": tagged_count}
