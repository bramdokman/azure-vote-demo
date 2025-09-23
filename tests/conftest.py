"""
Test configuration and fixtures for Azure Vote Demo tests.
"""
import os
import sys
import pytest
from unittest.mock import Mock, patch, MagicMock
import fakeredis

# Add the azure-vote directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'azure-vote'))

@pytest.fixture(autouse=True)
def setup_environment():
    """Ensure REDIS environment variable is set for all tests."""
    if 'REDIS' not in os.environ:
        os.environ['REDIS'] = 'localhost'
    yield
    # Cleanup is handled by clean_env fixture when needed

@pytest.fixture
def mock_redis():
    """Create a fake Redis instance for testing."""
    fake_redis = fakeredis.FakeRedis(decode_responses=False)
    return fake_redis

@pytest.fixture
def mock_redis_connection(mock_redis):
    """Mock the Redis connection in the main module."""
    with patch('redis.StrictRedis', return_value=mock_redis), \
         patch('redis.Redis', return_value=mock_redis):
        yield mock_redis

@pytest.fixture
def test_config():
    """Provide test configuration values."""
    return {
        'TITLE': 'Test Voting App',
        'VOTE1VALUE': 'Option1',
        'VOTE2VALUE': 'Option2',
        'SHOWHOST': 'false',
        'REDIS': 'localhost'
    }

@pytest.fixture
def app_with_redis(test_config):
    """Create a Flask test client with mocked Redis."""
    # Set environment variables for the app
    os.environ['REDIS'] = test_config['REDIS']

    # Mock Redis before importing main
    with patch('redis.Redis') as mock_redis_class, \
         patch('redis.StrictRedis') as mock_strict_redis_class:

        # Create a fake Redis instance
        fake_redis = fakeredis.FakeRedis(decode_responses=False)
        mock_redis_class.return_value = fake_redis
        mock_strict_redis_class.return_value = fake_redis

        # Now import main with mocked Redis
        import main
        import importlib
        importlib.reload(main)

        # Configure the app for testing
        main.app.config['TESTING'] = True
        main.app.config.update(test_config)

        # Reset Redis values
        fake_redis.set(test_config['VOTE1VALUE'], 0)
        fake_redis.set(test_config['VOTE2VALUE'], 0)

        # Update main module variables to use test config
        main.button1 = test_config['VOTE1VALUE']
        main.button2 = test_config['VOTE2VALUE']
        main.title = test_config['TITLE']
        main.r = fake_redis

        client = main.app.test_client()
        client.redis = fake_redis
        yield client

@pytest.fixture
def clean_env():
    """Clean environment variables before and after tests."""
    env_vars = ['VOTE1VALUE', 'VOTE2VALUE', 'TITLE', 'REDIS', 'REDIS_PWD']

    # Store original values
    original = {}
    for var in env_vars:
        if var in os.environ:
            original[var] = os.environ[var]

    # Set default REDIS if not present
    if 'REDIS' not in os.environ:
        os.environ['REDIS'] = 'localhost'

    yield

    # Restore original values
    for var in env_vars:
        if var in original:
            os.environ[var] = original[var]
        elif var in os.environ and var != 'REDIS':  # Keep REDIS for other tests
            del os.environ[var]