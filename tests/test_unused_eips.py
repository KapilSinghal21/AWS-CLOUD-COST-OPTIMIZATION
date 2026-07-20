import pytest
from unittest.mock import patch, MagicMock
import sys
import os
import importlib.util

_module_path = os.path.join(os.path.dirname(__file__), '..', 'src', 'unused_eips', 'lambda_function.py')
_spec = importlib.util.spec_from_file_location("unused_eips_lambda_function", _module_path)
lambda_function = importlib.util.module_from_spec(_spec)
sys.modules["unused_eips_lambda_function"] = lambda_function
_spec.loader.exec_module(lambda_function)
lambda_handler = lambda_function.lambda_handler


@patch.dict(os.environ, {"DRY_RUN": "false"})
@patch('unused_eips_lambda_function.boto3.client')
def test_releases_unassociated_eip(mock_boto):
    ec2 = MagicMock()
    mock_boto.return_value = ec2

    ec2.describe_addresses.return_value = {
        'Addresses': [{'AllocationId': 'eipalloc-111', 'PublicIp': '1.2.3.4'}]
        # No AssociationId = unattached
    }

    result = lambda_handler({}, {})

    ec2.release_address.assert_called_once_with(AllocationId='eipalloc-111')
    assert result['released_eips'] == 1
    assert result['dry_run'] is False


@patch.dict(os.environ, {"DRY_RUN": "false"})
@patch('unused_eips_lambda_function.boto3.client')
def test_skips_associated_eip(mock_boto):
    ec2 = MagicMock()
    mock_boto.return_value = ec2

    ec2.describe_addresses.return_value = {
        'Addresses': [{'AllocationId': 'eipalloc-222', 'PublicIp': '5.6.7.8', 'AssociationId': 'eipassoc-abc'}]
    }

    result = lambda_handler({}, {})

    ec2.release_address.assert_not_called()
    assert result['released_eips'] == 0


@patch.dict(os.environ, {"DRY_RUN": "true"})
@patch('unused_eips_lambda_function.boto3.client')
def test_dry_run_does_not_actually_release(mock_boto):
    ec2 = MagicMock()
    mock_boto.return_value = ec2

    ec2.describe_addresses.return_value = {
        'Addresses': [{'AllocationId': 'eipalloc-333', 'PublicIp': '9.9.9.9'}]
    }

    result = lambda_handler({}, {})

    # Dry run should NEVER call the real release API
    ec2.release_address.assert_not_called()
    assert result['dry_run'] is True
    assert result['eips_flagged'] == 1
    assert result['released_eips'] == 0
    assert result['estimated_monthly_savings_usd'] > 0
