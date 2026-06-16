import pytest
from unittest.mock import patch, MagicMock
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'ebs_snapshots'))
from lambda_function import lambda_handler

@patch('lambda_function.boto3.client')
def test_deletes_snapshot_with_no_volume(mock_boto):
    ec2 = MagicMock()
    mock_boto.return_value = ec2

    ec2.describe_snapshots.return_value = {
        'Snapshots': [{'SnapshotId': 'snap-111', 'VolumeId': ''}]
    }
    ec2.describe_instances.return_value = {'Reservations': []}

    result = lambda_handler({}, {})
    ec2.delete_snapshot.assert_called_once_with(SnapshotId='snap-111')
    assert result['deleted_snapshots'] == 1

@patch('lambda_function.boto3.client')
def test_no_snapshots_deleted_when_all_attached(mock_boto):
    ec2 = MagicMock()
    mock_boto.return_value = ec2

    ec2.describe_snapshots.return_value = {
        'Snapshots': [{'SnapshotId': 'snap-222', 'VolumeId': 'vol-abc'}]
    }
    ec2.describe_instances.return_value = {'Reservations': []}
    ec2.describe_volumes.return_value = {
        'Volumes': [{'Attachments': [{'InstanceId': 'i-123'}]}]
    }

    result = lambda_handler({}, {})
    ec2.delete_snapshot.assert_not_called()
    assert result['deleted_snapshots'] == 0
