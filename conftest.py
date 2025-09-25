"""
Pytest configuration and shared fixtures
"""
import pytest
import os
import sys
from unittest.mock import Mock, patch

# Add the azure-vote directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'azure-vote'))

@pytest.fixture(autouse=True)
def mock_redis_connection():
    """Automatically mock Redis for all tests"""
    with patch.dict(os.environ, {'REDIS': 'localhost'}):
        import fakeredis
        fake_redis = fakeredis.FakeRedis(decode_responses=False)

        with patch('redis.Redis') as mock_redis:
            with patch('redis.StrictRedis') as mock_strict_redis:
                # Configure mock to return fake redis instance
                mock_redis.return_value = fake_redis
                mock_strict_redis.return_value = fake_redis

                # Set default values
                fake_redis.set('Cats', 0)
                fake_redis.set('Dogs', 0)

                yield fake_redis