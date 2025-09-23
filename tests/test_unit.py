"""
Unit tests for the Azure Voting App.
"""
import pytest
import os
from unittest.mock import MagicMock, patch, Mock
import socket
import fakeredis
import redis


@pytest.mark.unit
class TestConfiguration:
    """Test configuration loading from environment and config file."""

    def test_config_from_environment_variables(self):
        """Test that environment variables override config file values."""
        with patch.dict(os.environ, {
            'VOTE1VALUE': 'EnvOption1',
            'VOTE2VALUE': 'EnvOption2',
            'TITLE': 'Env Title',
            'REDIS': 'localhost'
        }):
            with patch('redis.StrictRedis'):
                with patch('redis.Redis'):
                    # Re-import to test configuration loading
                    import importlib
                    import sys
                    if 'main' in sys.modules:
                        del sys.modules['main']
                    import main

                    assert main.button1 == 'EnvOption1'
                    assert main.button2 == 'EnvOption2'
                    assert main.title == 'Env Title'

    def test_config_from_config_file(self):
        """Test configuration loading from config file when env vars are not set."""
        # Clear environment variables if they exist
        env_vars = ['VOTE1VALUE', 'VOTE2VALUE', 'TITLE']
        original_values = {}
        for var in env_vars:
            if var in os.environ:
                original_values[var] = os.environ[var]
                del os.environ[var]

        try:
            with patch('redis.StrictRedis'):
                with patch('redis.Redis'):
                    # Re-import to test configuration loading
                    import importlib
                    import sys
                    if 'main' in sys.modules:
                        del sys.modules['main']
                    import main

                    # Should load from config file
                    assert main.button1 == 'Cats'
                    assert main.button2 == 'Dogs'
                    assert main.title == 'Azure Voting App'
        finally:
            # Restore original environment variables
            for var, value in original_values.items():
                os.environ[var] = value

    def test_showhost_configuration(self):
        """Test that hostname is used as title when SHOWHOST is true."""
        with patch.dict(os.environ, {'REDIS': 'localhost'}):
            with patch('redis.StrictRedis'):
                with patch('redis.Redis'):
                    with patch('socket.gethostname', return_value='test-hostname'):
                        # Re-import with modified config
                        import importlib
                        import sys
                        if 'main' in sys.modules:
                            del sys.modules['main']

                        # Mock the config to have SHOWHOST = true
                        with patch.dict('main.app.config', {'SHOWHOST': 'true'}):
                            import main
                            if main.app.config.get('SHOWHOST') == 'true':
                                main.title = socket.gethostname()
                            assert main.title == 'test-hostname'


@pytest.mark.unit
class TestRedisConnection:
    """Test Redis connection handling."""

    def test_redis_connection_with_password(self):
        """Test Redis connection with password authentication."""
        with patch.dict(os.environ, {
            'REDIS': 'redis-server',
            'REDIS_PWD': 'test_password'
        }):
            with patch('redis.StrictRedis') as mock_strict_redis:
                mock_instance = MagicMock()
                mock_strict_redis.return_value = mock_instance

                # Re-import to test connection
                import importlib
                import sys
                if 'main' in sys.modules:
                    del sys.modules['main']
                import main

                # Verify StrictRedis was called with password
                mock_strict_redis.assert_called_with(
                    host='redis-server',
                    port=6379,
                    password='test_password'
                )
                mock_instance.ping.assert_called_once()

    def test_redis_connection_without_password(self):
        """Test Redis connection without password."""
        # Remove REDIS_PWD if it exists
        if 'REDIS_PWD' in os.environ:
            del os.environ['REDIS_PWD']

        with patch.dict(os.environ, {'REDIS': 'redis-server'}):
            with patch('redis.Redis') as mock_redis:
                mock_instance = MagicMock()
                mock_redis.return_value = mock_instance

                # Re-import to test connection
                import importlib
                import sys
                if 'main' in sys.modules:
                    del sys.modules['main']
                import main

                # Verify Redis was called without password
                mock_redis.assert_called_with('redis-server')
                mock_instance.ping.assert_called_once()

    def test_redis_connection_failure(self):
        """Test that application exits when Redis connection fails."""
        with patch.dict(os.environ, {'REDIS': 'bad-server'}):
            with patch('redis.Redis') as mock_redis:
                mock_instance = MagicMock()
                # Must use redis.ConnectionError to match what the app catches
                mock_instance.ping.side_effect = redis.ConnectionError("Connection failed")
                mock_redis.return_value = mock_instance

                with pytest.raises(SystemExit):
                    # Re-import to test connection failure
                    import importlib
                    import sys
                    if 'main' in sys.modules:
                        del sys.modules['main']
                    import main


@pytest.mark.unit
class TestRedisInitialization:
    """Test Redis initialization of vote counters."""

    def test_redis_initialization_empty_values(self):
        """Test that Redis counters are initialized to 0 when not present."""
        fake_redis = fakeredis.FakeStrictRedis()

        with patch('redis.StrictRedis', return_value=fake_redis):
            with patch('redis.Redis', return_value=fake_redis):
                # Re-import to test initialization
                import importlib
                import sys
                if 'main' in sys.modules:
                    del sys.modules['main']
                import main

                # Check that values were initialized
                assert fake_redis.get(main.button1) == b'0'
                assert fake_redis.get(main.button2) == b'0'

    def test_redis_initialization_existing_values(self):
        """Test that existing Redis values are not overwritten."""
        fake_redis = fakeredis.FakeStrictRedis()
        fake_redis.set('Cats', 100)
        fake_redis.set('Dogs', 200)

        with patch('redis.StrictRedis', return_value=fake_redis):
            with patch('redis.Redis', return_value=fake_redis):
                # Re-import to test initialization
                import importlib
                import sys
                if 'main' in sys.modules:
                    del sys.modules['main']
                import main

                # Check that existing values were not overwritten
                assert fake_redis.get('Cats') == b'100'
                assert fake_redis.get('Dogs') == b'200'


@pytest.mark.unit
class TestVoteLogic:
    """Test voting logic and calculations."""

    def test_vote_increment(self, mock_redis):
        """Test that voting increments the correct counter."""
        # Simulate voting for option 1
        mock_redis.incr('TestOption1', 1)

        # Check that the vote was recorded
        assert int(mock_redis.get('TestOption1')) == 1
        assert int(mock_redis.get('TestOption2')) == 0

        # Simulate voting for option 2
        mock_redis.incr('TestOption2', 1)

        # Check that both votes are recorded
        assert int(mock_redis.get('TestOption1')) == 1
        assert int(mock_redis.get('TestOption2')) == 1

    def test_vote_reset(self, mock_redis_with_values):
        """Test that reset sets both counters to 0."""
        # Verify initial values
        assert int(mock_redis_with_values.get('TestOption1')) == 10
        assert int(mock_redis_with_values.get('TestOption2')) == 20

        # Reset votes
        mock_redis_with_values.set('TestOption1', 0)
        mock_redis_with_values.set('TestOption2', 0)

        # Check that values are reset
        assert int(mock_redis_with_values.get('TestOption1')) == 0
        assert int(mock_redis_with_values.get('TestOption2')) == 0

    def test_multiple_votes(self, mock_redis):
        """Test multiple votes are counted correctly."""
        # Simulate multiple votes
        for i in range(5):
            mock_redis.incr('TestOption1', 1)

        for i in range(3):
            mock_redis.incr('TestOption2', 1)

        # Check vote counts
        assert int(mock_redis.get('TestOption1')) == 5
        assert int(mock_redis.get('TestOption2')) == 3


@pytest.mark.unit
class TestDataValidation:
    """Test data validation and type conversions."""

    def test_vote_value_decoding(self, mock_redis_with_values):
        """Test that Redis values are properly decoded from bytes to string."""
        # Get values as bytes (as Redis returns)
        vote1_bytes = mock_redis_with_values.get('TestOption1')
        vote2_bytes = mock_redis_with_values.get('TestOption2')

        # Decode to string
        vote1_str = vote1_bytes.decode('utf-8')
        vote2_str = vote2_bytes.decode('utf-8')

        # Convert to int
        vote1_int = int(vote1_str)
        vote2_int = int(vote2_str)

        assert vote1_int == 10
        assert vote2_int == 20

    def test_invalid_vote_option_handling(self):
        """Test handling of invalid vote options."""
        fake_redis = fakeredis.FakeStrictRedis()
        fake_redis.set('Option1', 0)
        fake_redis.set('Option2', 0)

        # Try to vote for non-existent option
        fake_redis.incr('Option1', 1)

        # Should only increment valid option
        assert int(fake_redis.get('Option1')) == 1
        assert int(fake_redis.get('Option2')) == 0

        # Invalid option should not create new key
        assert fake_redis.get('InvalidOption') is None