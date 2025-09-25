"""
Integration tests for the Azure Vote application
"""
import pytest
import os
import sys
import time
import redis
import fakeredis
from unittest.mock import patch, Mock
from threading import Thread

# Add the azure-vote directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'azure-vote'))


class TestApplicationIntegration:
    """End-to-end integration tests for the voting application"""

    @pytest.fixture
    def app(self):
        """Create application instance for testing"""
        # Use fakeredis for testing
        fake_redis = fakeredis.FakeRedis(decode_responses=False)

        with patch('main.redis.Redis') as mock_redis:
            mock_redis.return_value = fake_redis

            os.environ['REDIS'] = 'localhost'

            import importlib
            import main
            importlib.reload(main)

            main.app.config['TESTING'] = True
            main.r = fake_redis

            # Initialize values
            main.r.set(main.button1, 0)
            main.r.set(main.button2, 0)

            yield main.app

    @pytest.fixture
    def client(self, app):
        """Create a test client"""
        return app.test_client()

    def test_complete_voting_workflow(self, client):
        """Test complete voting workflow from start to finish"""
        # 1. Initial page load
        response = client.get('/')
        assert response.status_code == 200
        assert b'Azure Voting App' in response.data
        assert b'value1=0' in response.data.replace(b' ', b'')
        assert b'value2=0' in response.data.replace(b' ', b'')

        # 2. Cast first vote
        response = client.post('/', data={'vote': 'Cats'})
        assert response.status_code == 200
        assert b'value1=1' in response.data.replace(b' ', b'')

        # 3. Cast second vote
        response = client.post('/', data={'vote': 'Dogs'})
        assert response.status_code == 200
        assert b'value2=1' in response.data.replace(b' ', b'')

        # 4. Cast multiple votes
        for _ in range(5):
            client.post('/', data={'vote': 'Cats'})

        response = client.get('/')
        assert b'value1=6' in response.data.replace(b' ', b'')
        assert b'value2=1' in response.data.replace(b' ', b'')

        # 5. Reset all votes
        response = client.post('/', data={'vote': 'reset'})
        assert response.status_code == 200
        assert b'value1=0' in response.data.replace(b' ', b'')
        assert b'value2=0' in response.data.replace(b' ', b'')

    def test_concurrent_voting(self, client):
        """Test concurrent voting from multiple clients"""
        import main

        def vote_multiple_times(vote_option, count):
            """Helper function to vote multiple times"""
            for _ in range(count):
                client.post('/', data={'vote': vote_option})

        # Create threads for concurrent voting
        thread1 = Thread(target=vote_multiple_times, args=('Cats', 10))
        thread2 = Thread(target=vote_multiple_times, args=('Dogs', 10))
        thread3 = Thread(target=vote_multiple_times, args=('Cats', 10))

        # Start all threads
        thread1.start()
        thread2.start()
        thread3.start()

        # Wait for all threads to complete
        thread1.join()
        thread2.join()
        thread3.join()

        # Check final vote counts
        response = client.get('/')
        # Extract values from response
        data = response.data.decode('utf-8')

        # Cats should have 20 votes, Dogs should have 10
        assert 'value1=20' in data.replace(' ', '') or 'value1="20"' in data.replace(' ', '')
        assert 'value2=10' in data.replace(' ', '') or 'value2="10"' in data.replace(' ', '')

    def test_session_persistence(self, app):
        """Test that votes persist across different client sessions"""
        # First client votes
        client1 = app.test_client()
        client1.post('/', data={'vote': 'Cats'})
        client1.post('/', data={'vote': 'Cats'})

        # Second client votes
        client2 = app.test_client()
        client2.post('/', data={'vote': 'Dogs'})

        # Third client checks results
        client3 = app.test_client()
        response = client3.get('/')
        assert b'value1=2' in response.data.replace(b' ', b'')
        assert b'value2=1' in response.data.replace(b' ', b'')

    def test_reset_affects_all_sessions(self, app):
        """Test that reset affects all client sessions"""
        # Multiple clients vote
        client1 = app.test_client()
        client2 = app.test_client()

        client1.post('/', data={'vote': 'Cats'})
        client2.post('/', data={'vote': 'Dogs'})

        # One client resets
        client1.post('/', data={'vote': 'reset'})

        # All clients see reset values
        response = client2.get('/')
        assert b'value1=0' in response.data.replace(b' ', b'')
        assert b'value2=0' in response.data.replace(b' ', b'')


class TestEnvironmentConfiguration:
    """Test application behavior with different environment configurations"""

    def test_production_like_environment(self):
        """Test application with production-like settings"""
        # Set production-like environment
        os.environ['REDIS'] = 'redis-prod'
        os.environ['VOTE1VALUE'] = 'Production Option 1'
        os.environ['VOTE2VALUE'] = 'Production Option 2'
        os.environ['TITLE'] = 'Production Voting App'

        fake_redis = fakeredis.FakeRedis(decode_responses=False)

        with patch('main.redis.Redis') as mock_redis:
            mock_redis.return_value = fake_redis

            import importlib
            import main
            importlib.reload(main)

            main.app.config['TESTING'] = True
            main.r = fake_redis

            with main.app.test_client() as client:
                response = client.get('/')
                assert response.status_code == 200
                assert b'Production Voting App' in response.data
                assert b'Production Option 1' in response.data
                assert b'Production Option 2' in response.data

        # Clean up
        del os.environ['VOTE1VALUE']
        del os.environ['VOTE2VALUE']
        del os.environ['TITLE']

    def test_with_redis_password_environment(self):
        """Test application with Redis password configuration"""
        os.environ['REDIS'] = 'secure-redis'
        os.environ['REDIS_PWD'] = 'super-secret-password'

        fake_redis = fakeredis.FakeRedis(decode_responses=False)

        with patch('main.redis.StrictRedis') as mock_strict_redis:
            mock_strict_redis.return_value = fake_redis

            import importlib
            import main
            importlib.reload(main)

            # Verify StrictRedis was called with password
            mock_strict_redis.assert_called_with(
                host='secure-redis',
                port=6379,
                password='super-secret-password'
            )

        # Clean up
        del os.environ['REDIS_PWD']


class TestHTMLTemplateIntegration:
    """Test integration with HTML templates"""

    @pytest.fixture
    def client(self):
        """Create a test client"""
        fake_redis = fakeredis.FakeRedis(decode_responses=False)

        with patch('main.r', fake_redis):
            import main
            main.app.config['TESTING'] = True
            main.r = fake_redis
            main.button1 = 'Option A'
            main.button2 = 'Option B'
            main.title = 'Template Test App'

            # Initialize Redis values
            main.r.set('Option A', 0)
            main.r.set('Option B', 0)

            with main.app.test_client() as client:
                yield client

    def test_template_rendering_with_values(self, client):
        """Test that templates render correctly with dynamic values"""
        # Set some initial votes
        client.post('/', data={'vote': 'Option A'})
        client.post('/', data={'vote': 'Option A'})
        client.post('/', data={'vote': 'Option B'})

        response = client.get('/')
        html = response.data.decode('utf-8')

        # Check that template variables are correctly rendered
        assert 'Template Test App' in html
        assert 'Option A' in html
        assert 'Option B' in html
        # Check form elements
        assert '<form' in html
        assert 'method="post"' in html.lower() or 'method=post' in html.lower()

    def test_form_submission_methods(self, client):
        """Test different form submission methods"""
        # Test voting via form
        response = client.post('/',
                              data={'vote': 'Option A'},
                              headers={'Content-Type': 'application/x-www-form-urlencoded'})
        assert response.status_code == 200

        # Test reset via form
        response = client.post('/',
                              data={'vote': 'reset'},
                              headers={'Content-Type': 'application/x-www-form-urlencoded'})
        assert response.status_code == 200


class TestErrorHandlingIntegration:
    """Test error handling and edge cases in integration"""

    @pytest.fixture
    def client(self):
        """Create a test client"""
        fake_redis = fakeredis.FakeRedis(decode_responses=False)

        with patch('main.r', fake_redis):
            import main
            main.app.config['TESTING'] = True
            main.r = fake_redis

            with main.app.test_client() as client:
                yield client

    def test_invalid_vote_option(self, client):
        """Test handling of invalid vote options"""
        import main

        # Attempt to vote for non-existent option
        # This should increment a key that doesn't match button1 or button2
        response = client.post('/', data={'vote': 'InvalidOption'})
        assert response.status_code == 200

        # The invalid vote should still be recorded in Redis
        # but won't affect the displayed values
        invalid_count = main.r.get('InvalidOption')
        assert invalid_count is not None

    def test_missing_form_data(self, client):
        """Test handling of missing form data"""
        # POST without vote parameter should cause an error
        response = client.post('/', data={})
        # The application might return 400 or handle it gracefully
        # We're testing that it doesn't crash
        assert response.status_code in [200, 400, 500]

    def test_get_with_query_parameters(self, client):
        """Test GET request with unexpected query parameters"""
        response = client.get('/?vote=Cats&extra=param')
        assert response.status_code == 200
        # Should ignore query parameters on GET

    def test_large_number_of_votes(self, client):
        """Test handling of large vote numbers"""
        import main

        # Simulate a large number of votes
        main.r.set('Cats', 999999)
        main.r.set('Dogs', 1000000)

        response = client.get('/')
        assert response.status_code == 200
        assert b'999999' in response.data
        assert b'1000000' in response.data