import pytest
from unittest.mock import patch, MagicMock
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src', 'unused_eips'))
from lambda_function import lambda_handler

@patch('lambda_function.boto3.client')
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

@patch('lambda_function.boto3.client')
def test_skips_associated_eip(mock_boto):
    ec2 = MagicMock()
    mock_boto.return_value = ec2

    ec2.describe_addresses.return_value = {
        'Addresses': [{'AllocationId': 'eipalloc-222', 'PublicIp': '5.6.7.8', 'AssociationId': 'eipassoc-abc'}]
    }

    result = lambda_handler({}, {})
    ec2.release_address.assert_not_called()
    assert result['released_eips'] == 0
