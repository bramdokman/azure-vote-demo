"""
Edge case tests for the Azure Vote application
"""
import pytest
import os
import sys
from unittest.mock import patch, Mock
import fakeredis
import redis

# Add the azure-vote directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'azure-vote'))


class TestEdgeCases:
    """Test edge cases and boundary conditions"""

    @pytest.fixture
    def client(self):
        """Create a test client"""
        fake_redis = fakeredis.FakeRedis(decode_responses=False)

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

    def test_empty_vote_parameter(self, client):
        """Test POST with empty vote parameter"""
        response = client.post('/', data={'vote': ''})
        assert response.status_code == 200
        # Empty vote should not crash the app

    def test_whitespace_vote_parameter(self, client):
        """Test POST with whitespace in vote parameter"""
        response = client.post('/', data={'vote': '  '})
        assert response.status_code == 200

        response = client.post('/', data={'vote': '\t\n'})
        assert response.status_code == 200

    def test_special_characters_in_vote(self, client):
        """Test voting with special characters"""
        special_votes = [
            '"><script>alert(1)</script>',  # XSS attempt
            "'; DROP TABLE votes; --",  # SQL injection attempt
            '../../../etc/passwd',  # Path traversal attempt
            '\x00\x01\x02',  # Null bytes
            '😀🎉🚀',  # Unicode/Emoji
            'a' * 10000,  # Very long string
        ]

        for vote in special_votes:
            response = client.post('/', data={'vote': vote})
            assert response.status_code == 200

    def test_unicode_in_environment_variables(self):
        """Test Unicode characters in configuration"""
        os.environ['REDIS'] = 'localhost'
        os.environ['VOTE1VALUE'] = '猫 (Cats)'
        os.environ['VOTE2VALUE'] = '犬 (Dogs)'
        os.environ['TITLE'] = '投票アプリ'

        fake_redis = fakeredis.FakeRedis(decode_responses=False)

        with patch('main.redis.Redis') as mock_redis:
            mock_redis.return_value = fake_redis

            import importlib
            import main
            importlib.reload(main)

            main.app.config['TESTING'] = True

            with main.app.test_client() as client:
                response = client.get('/')
                assert response.status_code == 200
                # Check that Unicode is handled properly
                assert '猫 (Cats)'.encode('utf-8') in response.data
                assert '犬 (Dogs)'.encode('utf-8') in response.data

        # Clean up
        del os.environ['VOTE1VALUE']
        del os.environ['VOTE2VALUE']
        del os.environ['TITLE']

    def test_negative_vote_values(self, client):
        """Test handling of negative values in Redis"""
        import main

        # Manually set negative values
        main.r.set('Cats', -5)
        main.r.set('Dogs', -10)

        response = client.get('/')
        assert response.status_code == 200
        assert b'value1=-5' in response.data.replace(b' ', b'')
        assert b'value2=-10' in response.data.replace(b' ', b'')

    def test_very_large_vote_values(self, client):
        """Test handling of very large numbers"""
        import main

        # Set extremely large values
        main.r.set('Cats', 2**31 - 1)  # Max 32-bit signed int
        main.r.set('Dogs', 2**63 - 1)  # Max 64-bit signed int

        response = client.get('/')
        assert response.status_code == 200
        assert str(2**31 - 1).encode() in response.data
        assert str(2**63 - 1).encode() in response.data

    def test_float_vote_values(self, client):
        """Test handling of float values in Redis"""
        import main

        # Redis stores everything as strings, but let's test float-like strings
        main.r.set('Cats', '3.14')
        main.r.set('Dogs', '2.718')

        # This should cause an error when converting to int
        with pytest.raises(ValueError):
            response = client.get('/')

    def test_non_numeric_redis_values(self, client):
        """Test handling of non-numeric values in Redis"""
        import main

        # Set non-numeric values
        main.r.set('Cats', 'not a number')
        main.r.set('Dogs', 'also not a number')

        # This should cause an error when converting to int
        with pytest.raises(ValueError):
            response = client.get('/')

    def test_missing_redis_environment_variable(self):
        """Test behavior when REDIS environment variable is missing"""
        # Remove REDIS environment variable
        if 'REDIS' in os.environ:
            del os.environ['REDIS']

        with pytest.raises(KeyError):
            import importlib
            import main
            importlib.reload(main)

    def test_malformed_config_file(self):
        """Test handling of malformed configuration file"""
        import tempfile

        # Create a malformed config file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.cfg', delete=False) as f:
            f.write("This is not valid Python config\n")
            f.write("TITLE = \n")  # Invalid syntax
            temp_config = f.name

        os.environ['REDIS'] = 'localhost'

        with patch('main.app.config.from_pyfile') as mock_config:
            mock_config.side_effect = SyntaxError("Invalid config")

            with pytest.raises(SyntaxError):
                import importlib
                import main
                importlib.reload(main)

        # Clean up
        os.unlink(temp_config)

    def test_concurrent_reset_and_vote(self, client):
        """Test race condition between reset and vote operations"""
        import threading
        import time

        def reset_votes():
            client.post('/', data={'vote': 'reset'})

        def vote_cats():
            for _ in range(10):
                client.post('/', data={'vote': 'Cats'})
                time.sleep(0.001)

        # Start voting and resetting concurrently
        thread1 = threading.Thread(target=vote_cats)
        thread2 = threading.Thread(target=reset_votes)

        thread1.start()
        time.sleep(0.005)  # Let some votes happen
        thread2.start()

        thread1.join()
        thread2.join()

        # Final state should be consistent (no crashes)
        response = client.get('/')
        assert response.status_code == 200

    def test_http_methods(self, client):
        """Test different HTTP methods on the endpoint"""
        # Test unsupported methods
        response = client.put('/')
        assert response.status_code == 405  # Method not allowed

        response = client.delete('/')
        assert response.status_code == 405

        response = client.patch('/')
        assert response.status_code == 405

        # HEAD should work (same as GET but without body)
        response = client.head('/')
        assert response.status_code == 200

    def test_content_type_variations(self, client):
        """Test different content types in POST requests"""
        # JSON content type (should not work properly as app expects form data)
        response = client.post('/',
                              json={'vote': 'Cats'},
                              headers={'Content-Type': 'application/json'})
        # App expects form data, so this might not work as intended
        assert response.status_code in [200, 400]

        # Multipart form data
        response = client.post('/',
                              data={'vote': 'Dogs'},
                              headers={'Content-Type': 'multipart/form-data'})
        assert response.status_code == 200


class TestRedisEdgeCases:
    """Test Redis-specific edge cases"""

    def test_redis_connection_timeout(self):
        """Test handling of Redis connection timeout"""
        os.environ['REDIS'] = 'timeout-server'

        with patch('main.redis.Redis') as mock_redis:
            mock_instance = Mock()
            mock_instance.ping.side_effect = redis.TimeoutError("Connection timed out")
            mock_redis.return_value = mock_instance

            with pytest.raises(redis.TimeoutError):
                import importlib
                import main
                importlib.reload(main)

    def test_redis_memory_error(self, client):
        """Test handling of Redis memory errors"""
        import main

        with patch.object(main.r, 'incr') as mock_incr:
            mock_incr.side_effect = redis.ResponseError("OOM command not allowed when used memory > 'maxmemory'")

            # This should handle the Redis memory error gracefully
            with pytest.raises(redis.ResponseError):
                client.post('/', data={'vote': 'Cats'})

    def test_redis_key_expiration(self):
        """Test behavior with Redis key expiration"""
        fake_redis = fakeredis.FakeRedis(decode_responses=False)

        with patch('main.r', fake_redis):
            import main
            main.r = fake_redis

            # Set values with expiration
            main.r.setex('Cats', 1, 10)  # Expires in 1 second
            main.r.setex('Dogs', 1, 5)

            # Values should exist initially
            assert main.r.get('Cats') == b'10'
            assert main.r.get('Dogs') == b'5'

    def test_redis_decode_error(self, client):
        """Test handling of Redis decode errors"""
        import main

        # Set binary data that can't be decoded as UTF-8
        main.r.set('Cats', b'\x80\x81\x82')

        # This should cause a decode error
        with pytest.raises(UnicodeDecodeError):
            response = client.get('/')


class TestSecurityEdgeCases:
    """Test security-related edge cases"""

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

    def test_header_injection(self, client):
        """Test protection against header injection"""
        response = client.get('/',
                             headers={
                                 'X-Forwarded-For': '127.0.0.1\r\nX-Injected: true',
                                 'User-Agent': 'Mozilla/5.0\r\nSet-Cookie: admin=true'
                             })
        assert response.status_code == 200
        # Check that injected headers don't appear in response
        assert b'X-Injected' not in response.data

    def test_path_traversal_in_template(self, client):
        """Test protection against path traversal in template rendering"""
        # Try to access files outside the template directory
        response = client.get('/../../../etc/passwd')
        assert response.status_code == 404

    def test_resource_exhaustion(self, client):
        """Test protection against resource exhaustion attacks"""
        # Send many requests rapidly (simplified test)
        for _ in range(100):
            response = client.post('/', data={'vote': 'Cats'})
            assert response.status_code == 200

        # App should still be responsive
        response = client.get('/')
        assert response.status_code == 200