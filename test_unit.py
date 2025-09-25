"""
Unit tests for the Azure Vote application
"""
import pytest
import os
import sys
import tempfile
from unittest.mock import Mock, patch, MagicMock
import fakeredis

# Add the azure-vote directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'azure-vote'))

class TestConfiguration:
    """Test configuration loading and environment variable handling"""

    @patch('main.redis.StrictRedis')
    @patch('main.redis.Redis')
    def test_config_from_file(self, mock_redis, mock_strict_redis):
        """Test loading configuration from config file"""
        mock_redis_instance = Mock()
        mock_redis_instance.ping.return_value = True
        mock_redis_instance.get.return_value = None
        mock_redis.return_value = mock_redis_instance

        # Set minimal environment for Redis
        os.environ['REDIS'] = 'localhost'

        import main

        assert main.app.config['TITLE'] == 'Azure Voting App'
        assert main.app.config['VOTE1VALUE'] == 'Cats'
        assert main.app.config['VOTE2VALUE'] == 'Dogs'
        assert main.app.config['SHOWHOST'] == 'false'

    @patch('main.redis.StrictRedis')
    @patch('main.redis.Redis')
    def test_env_override_vote_values(self, mock_redis, mock_strict_redis):
        """Test environment variables override config file values"""
        mock_redis_instance = Mock()
        mock_redis_instance.ping.return_value = True
        mock_redis_instance.get.return_value = None
        mock_redis.return_value = mock_redis_instance

        # Set environment variables
        os.environ['REDIS'] = 'localhost'
        os.environ['VOTE1VALUE'] = 'Pizza'
        os.environ['VOTE2VALUE'] = 'Burgers'
        os.environ['TITLE'] = 'Food Voting'

        # Reload the module to pick up new environment variables
        import importlib
        import main
        importlib.reload(main)

        assert main.button1 == 'Pizza'
        assert main.button2 == 'Burgers'
        assert main.title == 'Food Voting'

        # Clean up
        del os.environ['VOTE1VALUE']
        del os.environ['VOTE2VALUE']
        del os.environ['TITLE']

    @patch('main.socket.gethostname')
    @patch('main.redis.StrictRedis')
    @patch('main.redis.Redis')
    def test_showhost_config(self, mock_redis, mock_strict_redis, mock_hostname):
        """Test SHOWHOST configuration changes title to hostname"""
        mock_redis_instance = Mock()
        mock_redis_instance.ping.return_value = True
        mock_redis_instance.get.return_value = None
        mock_redis.return_value = mock_redis_instance
        mock_hostname.return_value = 'test-host-123'

        os.environ['REDIS'] = 'localhost'

        # Create a temporary config file with SHOWHOST = 'true'
        with tempfile.NamedTemporaryFile(mode='w', suffix='.cfg', delete=False) as f:
            f.write("TITLE = 'Azure Voting App'\n")
            f.write("VOTE1VALUE = 'Cats'\n")
            f.write("VOTE2VALUE = 'Dogs'\n")
            f.write("SHOWHOST = 'true'\n")
            temp_config = f.name

        # Patch the config file loading
        with patch('main.app.config.from_pyfile') as mock_config:
            mock_config.side_effect = lambda x: main.app.config.update({
                'TITLE': 'Azure Voting App',
                'VOTE1VALUE': 'Cats',
                'VOTE2VALUE': 'Dogs',
                'SHOWHOST': 'true'
            })

            import importlib
            import main
            importlib.reload(main)

            assert main.title == 'test-host-123'

        # Clean up
        os.unlink(temp_config)


class TestRedisConnection:
    """Test Redis connection handling"""

    @patch('main.redis.StrictRedis')
    def test_redis_with_password(self, mock_strict_redis):
        """Test Redis connection with password"""
        mock_redis_instance = Mock()
        mock_redis_instance.ping.return_value = True
        mock_redis_instance.get.return_value = None
        mock_strict_redis.return_value = mock_redis_instance

        os.environ['REDIS'] = 'redis-server'
        os.environ['REDIS_PWD'] = 'secret123'

        import importlib
        import main
        importlib.reload(main)

        mock_strict_redis.assert_called_with(
            host='redis-server',
            port=6379,
            password='secret123'
        )

        # Clean up
        del os.environ['REDIS_PWD']

    @patch('main.redis.Redis')
    def test_redis_without_password(self, mock_redis):
        """Test Redis connection without password"""
        mock_redis_instance = Mock()
        mock_redis_instance.ping.return_value = True
        mock_redis_instance.get.return_value = None
        mock_redis.return_value = mock_redis_instance

        os.environ['REDIS'] = 'redis-server'
        if 'REDIS_PWD' in os.environ:
            del os.environ['REDIS_PWD']

        import importlib
        import main
        importlib.reload(main)

        mock_redis.assert_called_with('redis-server')

    @patch('sys.exit')
    @patch('main.redis.Redis')
    def test_redis_connection_failure(self, mock_redis, mock_exit):
        """Test handling of Redis connection failure"""
        import redis
        mock_redis.side_effect = redis.ConnectionError()

        os.environ['REDIS'] = 'invalid-server'

        import importlib
        import main

        # The module should call exit on connection failure
        mock_exit.assert_called_with('Failed to connect to Redis, terminating.')


class TestFlaskRoutes:
    """Test Flask application routes"""

    @pytest.fixture
    def client(self):
        """Create a test client for the Flask app"""
        # Use fakeredis for testing
        fake_redis = fakeredis.FakeRedis()

        with patch('main.r', fake_redis):
            import main
            main.app.config['TESTING'] = True
            main.r = fake_redis
            main.button1 = 'Cats'
            main.button2 = 'Dogs'
            main.title = 'Test App'

            # Initialize Redis values
            main.r.set('Cats', 0)
            main.r.set('Dogs', 0)

            with main.app.test_client() as client:
                yield client

    def test_index_get(self, client):
        """Test GET request to index page"""
        response = client.get('/')
        assert response.status_code == 200
        assert b'Test App' in response.data
        assert b'Cats' in response.data
        assert b'Dogs' in response.data

    def test_vote_for_button1(self, client):
        """Test voting for button1 (Cats)"""
        response = client.post('/', data={'vote': 'Cats'})
        assert response.status_code == 200
        assert b'value1=1' in response.data.replace(b' ', b'')
        assert b'value2=0' in response.data.replace(b' ', b'')

    def test_vote_for_button2(self, client):
        """Test voting for button2 (Dogs)"""
        response = client.post('/', data={'vote': 'Dogs'})
        assert response.status_code == 200
        assert b'value1=0' in response.data.replace(b' ', b'')
        assert b'value2=1' in response.data.replace(b' ', b'')

    def test_multiple_votes(self, client):
        """Test multiple votes accumulate correctly"""
        # Vote for Cats 3 times
        for _ in range(3):
            client.post('/', data={'vote': 'Cats'})

        # Vote for Dogs 2 times
        for _ in range(2):
            client.post('/', data={'vote': 'Dogs'})

        response = client.get('/')
        assert response.status_code == 200
        assert b'value1=3' in response.data.replace(b' ', b'')
        assert b'value2=2' in response.data.replace(b' ', b'')

    def test_reset_votes(self, client):
        """Test resetting votes to zero"""
        # Add some votes
        client.post('/', data={'vote': 'Cats'})
        client.post('/', data={'vote': 'Dogs'})

        # Reset votes
        response = client.post('/', data={'vote': 'reset'})
        assert response.status_code == 200
        assert b'value1=0' in response.data.replace(b' ', b'')
        assert b'value2=0' in response.data.replace(b' ', b'')

    def test_vote_persistence(self, client):
        """Test that votes persist between requests"""
        # Vote once
        client.post('/', data={'vote': 'Cats'})

        # Check the vote persisted
        response = client.get('/')
        assert b'value1=1' in response.data.replace(b' ', b'')

        # Vote again
        client.post('/', data={'vote': 'Cats'})

        # Check accumulated votes
        response = client.get('/')
        assert b'value1=2' in response.data.replace(b' ', b'')


class TestRedisInitialization:
    """Test Redis initialization behavior"""

    @patch('main.redis.Redis')
    def test_initialize_empty_redis(self, mock_redis):
        """Test that empty Redis keys are initialized to 0"""
        mock_redis_instance = Mock()
        mock_redis_instance.ping.return_value = True
        mock_redis_instance.get.return_value = None
        mock_redis.return_value = mock_redis_instance

        os.environ['REDIS'] = 'localhost'

        import importlib
        import main
        importlib.reload(main)

        # Check that set was called for both buttons
        mock_redis_instance.set.assert_any_call(main.button1, 0)
        mock_redis_instance.set.assert_any_call(main.button2, 0)

    @patch('main.redis.Redis')
    def test_preserve_existing_redis_values(self, mock_redis):
        """Test that existing Redis values are preserved"""
        mock_redis_instance = Mock()
        mock_redis_instance.ping.return_value = True
        # Simulate existing values
        mock_redis_instance.get.side_effect = [b'10', b'20']
        mock_redis.return_value = mock_redis_instance

        os.environ['REDIS'] = 'localhost'

        import importlib
        import main
        importlib.reload(main)

        # Check that set was NOT called (values already exist)
        mock_redis_instance.set.assert_not_called()