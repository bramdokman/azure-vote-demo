"""
Pytest configuration file for test fixtures and setup.
"""
import os
import sys
import pytest
from unittest.mock import MagicMock, patch
import fakeredis

# Add the azure-vote directory to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'azure-vote')))

# Set environment variables for testing
os.environ['REDIS'] = 'localhost'
os.environ['VOTE1VALUE'] = 'TestOption1'
os.environ['VOTE2VALUE'] = 'TestOption2'
os.environ['TITLE'] = 'Test Voting App'

@pytest.fixture
def app():
    """Create and configure a test app instance."""
    # Create a fake redis instance
    fake_redis = fakeredis.FakeStrictRedis()
    fake_redis.set('TestOption1', 0)
    fake_redis.set('TestOption2', 0)

    # Mock Redis before importing the app
    with patch('redis.StrictRedis') as mock_strict_redis, \
         patch('redis.Redis') as mock_redis:

        mock_strict_redis.return_value = fake_redis
        mock_redis.return_value = fake_redis

        # Import main and get the app, replacing the redis connection
        import main
        main.r = fake_redis  # Replace the redis connection
        main.button1 = 'TestOption1'
        main.button2 = 'TestOption2'
        main.title = 'Test Voting App'

        flask_app = main.app
        flask_app.config['TESTING'] = True
        flask_app.config['WTF_CSRF_ENABLED'] = False

        # Store the fake redis instance and main module for tests to use
        flask_app.fake_redis = fake_redis
        flask_app.main_module = main

        yield flask_app

@pytest.fixture
def client(app):
    """Create a test client for the app."""
    return app.test_client()

@pytest.fixture
def runner(app):
    """Create a test runner for the app."""
    return app.test_cli_runner()

@pytest.fixture
def mock_redis():
    """Create a mock Redis instance for unit tests."""
    fake_redis = fakeredis.FakeStrictRedis()
    fake_redis.set('TestOption1', 0)
    fake_redis.set('TestOption2', 0)
    return fake_redis

@pytest.fixture
def mock_redis_with_values():
    """Create a mock Redis instance with preset values."""
    fake_redis = fakeredis.FakeStrictRedis()
    fake_redis.set('TestOption1', 10)
    fake_redis.set('TestOption2', 20)
    return fake_redis

@pytest.fixture
def mock_redis_connection_error():
    """Create a mock that raises ConnectionError."""
    mock = MagicMock()
    mock.ping.side_effect = Exception("Connection failed")
    return mock