import boto3

def lambda_handler(event, context):
    ec2 = boto3.client('ec2')

    # Get all Elastic IPs in the account
    response = ec2.describe_addresses()

    released_count = 0

    for address in response['Addresses']:
        allocation_id = address.get('AllocationId')
        association_id = address.get('AssociationId')
        public_ip = address.get('PublicIp')

        # If no AssociationId, the EIP is not attached to anything — costs money for nothing
        if not association_id:
            ec2.release_address(AllocationId=allocation_id)
            print(f"Released Elastic IP {public_ip} (AllocationId: {allocation_id}) — was not associated with any instance.")
            released_count += 1

    print(f"Total Elastic IPs released: {released_count}")
    return {"released_eips": released_count}
