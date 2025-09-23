"""
Unit tests for configuration management in Azure Vote Demo.
"""
import os
import sys
import pytest
from unittest.mock import Mock, patch, MagicMock
import tempfile

# Add the azure-vote directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'azure-vote'))

class TestConfigurationLoading:
    """Test configuration loading and environment variable precedence."""

    def test_config_file_values_used_when_no_env_vars(self, clean_env):
        """Test that config file values are used when no environment variables are set."""
        os.environ['REDIS'] = 'localhost'

        with patch('main.redis.StrictRedis') as mock_redis_class:
            mock_redis = MagicMock()
            mock_redis_class.return_value = mock_redis

            # Reload the module to apply changes
            import importlib
            import main
            importlib.reload(main)

            # Check that config file values are used
            assert main.button1 == 'Cats'
            assert main.button2 == 'Dogs'
            assert main.title == 'Azure Voting App'

    def test_env_vars_override_config_file(self, clean_env):
        """Test that environment variables override config file values."""
        os.environ['VOTE1VALUE'] = 'EnvOption1'
        os.environ['VOTE2VALUE'] = 'EnvOption2'
        os.environ['TITLE'] = 'Env Title'
        os.environ['REDIS'] = 'localhost'

        with patch('main.redis.StrictRedis') as mock_redis_class:
            mock_redis = MagicMock()
            mock_redis_class.return_value = mock_redis

            # Reload the module to apply changes
            import importlib
            import main
            importlib.reload(main)

            # Check that environment variables override config
            assert main.button1 == 'EnvOption1'
            assert main.button2 == 'EnvOption2'
            assert main.title == 'Env Title'

    def test_partial_env_override(self, clean_env):
        """Test that only specified environment variables override config."""
        os.environ['VOTE1VALUE'] = 'EnvCats'
        os.environ['REDIS'] = 'localhost'

        with patch('main.redis.StrictRedis') as mock_redis_class:
            mock_redis = MagicMock()
            mock_redis_class.return_value = mock_redis

            # Reload the module to apply changes
            import importlib
            import main
            importlib.reload(main)

            # Check mixed configuration
            assert main.button1 == 'EnvCats'  # From environment
            assert main.button2 == 'Dogs'     # From config file
            assert main.title == 'Azure Voting App'  # From config file

    def test_empty_env_vars_use_config(self, clean_env):
        """Test that empty environment variables don't override config."""
        os.environ['VOTE1VALUE'] = ''
        os.environ['REDIS'] = 'localhost'

        with patch('main.redis.StrictRedis') as mock_redis_class:
            mock_redis = MagicMock()
            mock_redis_class.return_value = mock_redis

            # Reload the module to apply changes
            import importlib
            import main
            importlib.reload(main)

            # Empty env var should not override config
            assert main.button1 == 'Cats'

    def test_showhost_true_changes_title(self, clean_env):
        """Test that SHOWHOST=true changes title to hostname."""
        os.environ['REDIS'] = 'localhost'

        with patch('main.redis.StrictRedis') as mock_redis_class, \
             patch('main.socket.gethostname', return_value='test-host'):
            mock_redis = MagicMock()
            mock_redis_class.return_value = mock_redis

            # Create a temporary config file with SHOWHOST = 'true'
            with tempfile.NamedTemporaryFile(mode='w', suffix='.cfg', delete=False) as f:
                f.write("TITLE = 'Azure Voting App'\n")
                f.write("VOTE1VALUE = 'Cats'\n")
                f.write("VOTE2VALUE = 'Dogs'\n")
                f.write("SHOWHOST = 'true'\n")
                temp_config = f.name

            try:
                with patch('main.app.config.from_pyfile') as mock_from_pyfile:
                    # Simulate loading the config with SHOWHOST = 'true'
                    def update_config(filename):
                        import main
                        main.app.config['TITLE'] = 'Azure Voting App'
                        main.app.config['VOTE1VALUE'] = 'Cats'
                        main.app.config['VOTE2VALUE'] = 'Dogs'
                        main.app.config['SHOWHOST'] = 'true'

                    mock_from_pyfile.side_effect = update_config

                    # Reload the module
                    import importlib
                    import main
                    importlib.reload(main)

                    # Title should be the hostname when SHOWHOST is true
                    assert main.title == 'test-host'
            finally:
                os.unlink(temp_config)


class TestRedisConfiguration:
    """Test Redis connection configuration."""

    def test_redis_connection_without_password(self, clean_env):
        """Test Redis connection without password."""
        os.environ['REDIS'] = 'test-redis-server'

        with patch('main.redis.Redis') as mock_redis_class:
            mock_redis = MagicMock()
            mock_redis_class.return_value = mock_redis

            # Reload the module
            import importlib
            import main
            importlib.reload(main)

            # Check that Redis was called with correct host
            mock_redis_class.assert_called_with('test-redis-server')
            mock_redis.ping.assert_called_once()

    def test_redis_connection_with_password(self, clean_env):
        """Test Redis connection with password."""
        os.environ['REDIS'] = 'test-redis-server'
        os.environ['REDIS_PWD'] = 'secret-password'

        with patch('main.redis.StrictRedis') as mock_redis_class:
            mock_redis = MagicMock()
            mock_redis_class.return_value = mock_redis

            # Reload the module
            import importlib
            import main
            importlib.reload(main)

            # Check that StrictRedis was called with password
            mock_redis_class.assert_called_with(
                host='test-redis-server',
                port=6379,
                password='secret-password'
            )
            mock_redis.ping.assert_called_once()

    def test_redis_connection_failure_exits(self, clean_env):
        """Test that Redis connection failure causes exit."""
        os.environ['REDIS'] = 'bad-redis-server'

        import redis
        with patch('main.redis.Redis') as mock_redis_class, \
             patch('main.exit') as mock_exit:
            mock_redis = MagicMock()
            mock_redis.ping.side_effect = redis.ConnectionError("Connection failed")
            mock_redis_class.return_value = mock_redis

            # Reload the module
            import importlib
            import main
            importlib.reload(main)

            # Check that exit was called with error message
            mock_exit.assert_called_with('Failed to connect to Redis, terminating.')

    def test_redis_initialization(self, clean_env):
        """Test that Redis keys are initialized if they don't exist."""
        os.environ['REDIS'] = 'localhost'

        with patch('main.redis.Redis') as mock_redis_class:
            mock_redis = MagicMock()
            mock_redis.get.return_value = None  # Keys don't exist initially
            mock_redis_class.return_value = mock_redis

            # Reload the module
            import importlib
            import main
            importlib.reload(main)

            # Check that initial values are set
            mock_redis.set.assert_any_call('Cats', 0)
            mock_redis.set.assert_any_call('Dogs', 0)

    def test_redis_existing_values_preserved(self, clean_env):
        """Test that existing Redis values are preserved."""
        os.environ['REDIS'] = 'localhost'

        with patch('main.redis.Redis') as mock_redis_class:
            mock_redis = MagicMock()
            mock_redis.get.return_value = b'10'  # Existing value
            mock_redis_class.return_value = mock_redis

            # Reload the module
            import importlib
            import main
            importlib.reload(main)

            # Check that set was not called (values already exist)
            mock_redis.set.assert_not_called()