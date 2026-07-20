import pytest
from unittest.mock import patch, MagicMock
import sys
import os
import importlib.util

_module_path = os.path.join(os.path.dirname(__file__), '..', 'src', 'ebs_snapshots', 'lambda_function.py')
_spec = importlib.util.spec_from_file_location("ebs_snapshots_lambda_function", _module_path)
lambda_function = importlib.util.module_from_spec(_spec)
sys.modules["ebs_snapshots_lambda_function"] = lambda_function
_spec.loader.exec_module(lambda_function)
lambda_handler = lambda_function.lambda_handler


@patch.dict(os.environ, {"DRY_RUN": "false"})
@patch('ebs_snapshots_lambda_function.boto3.client')
def test_deletes_snapshot_with_no_volume(mock_boto):
    ec2 = MagicMock()
    mock_boto.return_value = ec2

    ec2.describe_snapshots.return_value = {
        'Snapshots': [{'SnapshotId': 'snap-111', 'VolumeId': '', 'VolumeSize': 40}]
    }
    ec2.describe_instances.return_value = {'Reservations': []}

    result = lambda_handler({}, {})

    ec2.delete_snapshot.assert_called_once_with(SnapshotId='snap-111')
    assert result['deleted_snapshots'] == 1
    assert result['dry_run'] is False


@patch.dict(os.environ, {"DRY_RUN": "false"})
@patch('ebs_snapshots_lambda_function.boto3.client')
def test_no_snapshots_deleted_when_attached_to_running_instance(mock_boto):
    ec2 = MagicMock()
    mock_boto.return_value = ec2

    ec2.describe_snapshots.return_value = {
        'Snapshots': [{'SnapshotId': 'snap-222', 'VolumeId': 'vol-abc', 'VolumeSize': 20}]
    }
    # i-123 IS in the running instances list this time, so the volume counts as attached
    ec2.describe_instances.return_value = {
        'Reservations': [{'Instances': [{'InstanceId': 'i-123'}]}]
    }
    ec2.describe_volumes.return_value = {
        'Volumes': [{'Attachments': [{'InstanceId': 'i-123'}]}]
    }

    result = lambda_handler({}, {})

    ec2.delete_snapshot.assert_not_called()
    assert result['deleted_snapshots'] == 0


@patch.dict(os.environ, {"DRY_RUN": "true"})
@patch('ebs_snapshots_lambda_function.boto3.client')
def test_dry_run_does_not_actually_delete(mock_boto):
    ec2 = MagicMock()
    mock_boto.return_value = ec2

    ec2.describe_snapshots.return_value = {
        'Snapshots': [{'SnapshotId': 'snap-333', 'VolumeId': '', 'VolumeSize': 15}]
    }
    ec2.describe_instances.return_value = {'Reservations': []}

    result = lambda_handler({}, {})

    # Dry run should NEVER call the real delete API
    ec2.delete_snapshot.assert_not_called()
    assert result['dry_run'] is True
    assert result['snapshots_flagged'] == 1
    assert result['deleted_snapshots'] == 0
    assert result['estimated_monthly_savings_usd'] > 0
