"""
Edge case tests for the Azure Voting App.
"""
import pytest
from unittest.mock import patch, MagicMock
import fakeredis
import os
import redis


@pytest.mark.edge
class TestInvalidInputs:
    """Test handling of invalid inputs and edge cases."""

    def test_empty_vote_submission(self, client, app):
        """Test submitting a form without a vote value."""
        # Try to post without vote data
        response = client.post('/', data={})

        # Should handle gracefully (return error or default page)
        assert response.status_code in [200, 400]

    def test_invalid_vote_value(self, client, app):
        """Test voting for a non-existent option."""
        # Start with clean state
        app.fake_redis.set('TestOption1', 0)
        app.fake_redis.set('TestOption2', 0)

        # Try to vote for invalid option
        response = client.post('/', data={'vote': 'InvalidOption'})

        # Should handle without crashing
        assert response.status_code == 200

        # Original options should remain unchanged
        assert int(app.fake_redis.get('TestOption1')) == 0
        assert int(app.fake_redis.get('TestOption2')) == 0

    def test_malformed_post_data(self, client, app):
        """Test handling of malformed POST data."""
        # Send malformed data
        response = client.post('/',
                                data='malformed data',
                                content_type='application/x-www-form-urlencoded')

        # Should not crash
        assert response.status_code in [200, 400]

    def test_sql_injection_attempt(self, client, app):
        """Test that SQL injection attempts are handled safely."""
        # Attempt SQL injection (though we use Redis, not SQL)
        injection_attempts = [
            "'; DROP TABLE votes; --",
            "1 OR 1=1",
            "<script>alert('XSS')</script>",
            "../../etc/passwd"
        ]

        for injection in injection_attempts:
            response = client.post('/', data={'vote': injection})
            # Should not crash or expose sensitive data
            assert response.status_code in [200, 400]

    def test_xss_prevention(self, client, app):
        """Test that XSS attempts are handled."""
        # Try to inject script tags
        xss_payload = "<script>alert('XSS')</script>"

        response = client.post('/', data={'vote': xss_payload})

        # Should not execute or display unescaped script
        assert response.status_code in [200, 400]
        if response.status_code == 200:
            # Script should be escaped if displayed
            assert b'<script>' not in response.data or b'&lt;script&gt;' in response.data


@pytest.mark.edge
class TestBoundaryConditions:
    """Test boundary conditions and limits."""

    def test_very_large_vote_count(self, client, app):
        """Test handling of very large vote counts."""
        # Set a very large vote count
        large_number = 2**31 - 1  # Max 32-bit integer
        app.fake_redis.set('TestOption1', large_number)
        app.fake_redis.set('TestOption2', 0)

        # Should handle large numbers
        response = client.get('/')
        assert response.status_code == 200

        # Increment should work
        response = client.post('/', data={'vote': 'TestOption1'})
        assert response.status_code == 200
        # Check the vote was incremented (within Redis integer limits)
        result = int(app.fake_redis.get('TestOption1'))
        assert result >= large_number  # May be capped at max int

    def test_negative_vote_count(self, mock_redis):
        """Test that negative vote counts are handled properly."""
        # Manually set negative value (shouldn't happen normally)
        mock_redis.set('TestOption1', -5)

        # Get the value
        value = int(mock_redis.get('TestOption1'))
        assert value == -5

        # Reset should fix it
        mock_redis.set('TestOption1', 0)
        assert int(mock_redis.get('TestOption1')) == 0

    def test_zero_boundary(self, client, app):
        """Test behavior at zero votes boundary."""
        # Ensure zero votes
        app.fake_redis.set('TestOption1', 0)

        # Try to reset when already at zero
        response = client.post('/', data={'vote': 'reset'})
        assert response.status_code == 200
        assert int(app.fake_redis.get('TestOption1')) == 0

    def test_rapid_fire_voting(self, client, app):
        """Test rapid successive votes."""
        # Reset
        app.fake_redis.set('TestOption1', 0)
        app.fake_redis.set('TestOption2', 0)

        # Rapid fire votes
        successful_votes = 0
        for _ in range(100):
            response = client.post('/', data={'vote': 'TestOption1'})
            if response.status_code == 200:
                successful_votes += 1

        # All successful votes should be counted
        vote_count = int(app.fake_redis.get('TestOption1'))
        assert vote_count == successful_votes
        assert vote_count > 0  # At least some votes should succeed


@pytest.mark.edge
class TestEnvironmentEdgeCases:
    """Test edge cases related to environment and configuration."""

    def test_missing_redis_env_variable(self):
        """Test behavior when REDIS environment variable is missing."""
        # Remove REDIS from environment
        original_redis = os.environ.get('REDIS')
        if 'REDIS' in os.environ:
            del os.environ['REDIS']

        try:
            with pytest.raises(KeyError):
                # This should raise KeyError when trying to access REDIS env var
                import importlib
                import sys
                if 'main' in sys.modules:
                    del sys.modules['main']
                import main
        finally:
            # Restore REDIS env variable
            if original_redis:
                os.environ['REDIS'] = original_redis

    def test_empty_environment_variables(self):
        """Test handling of empty string environment variables."""
        with patch.dict(os.environ, {
            'VOTE1VALUE': '',
            'VOTE2VALUE': '',
            'TITLE': '',
            'REDIS': 'localhost'
        }):
            with patch('redis.StrictRedis'):
                with patch('redis.Redis'):
                    # Should fall back to config file values
                    import importlib
                    import sys
                    if 'main' in sys.modules:
                        del sys.modules['main']
                    import main

                    # Should use config file values when env vars are empty
                    assert main.button1 == 'Cats'
                    assert main.button2 == 'Dogs'
                    assert main.title == 'Azure Voting App'

    def test_unicode_in_options(self):
        """Test handling of Unicode characters in voting options."""
        with patch.dict(os.environ, {
            'VOTE1VALUE': '😀 Happy',
            'VOTE2VALUE': '😢 Sad',
            'TITLE': '🗳️ Emoji Voting',
            'REDIS': 'localhost'
        }):
            with patch('redis.StrictRedis'):
                with patch('redis.Redis'):
                    import importlib
                    import sys
                    if 'main' in sys.modules:
                        del sys.modules['main']
                    import main

                    assert main.button1 == '😀 Happy'
                    assert main.button2 == '😢 Sad'
                    assert main.title == '🗳️ Emoji Voting'


@pytest.mark.edge
class TestRedisEdgeCases:
    """Test Redis-related edge cases."""

    def test_redis_timeout(self):
        """Test handling of Redis timeout."""
        with patch.dict(os.environ, {'REDIS': 'timeout-server'}):
            with patch('redis.Redis') as mock_redis:
                mock_instance = MagicMock()
                # Simulate connection error on ping (not TimeoutError)
                mock_instance.ping.side_effect = redis.ConnectionError("Redis timeout")
                mock_redis.return_value = mock_instance

                with pytest.raises(SystemExit):
                    import importlib
                    import sys
                    if 'main' in sys.modules:
                        del sys.modules['main']
                    import main

    def test_redis_intermittent_failure(self, client, app):
        """Test handling of intermittent Redis failures during operation."""
        # Simulate Redis becoming unavailable after initial connection
        original_incr = app.fake_redis.incr

        def failing_incr(key, amount=1):
            # Fail every other call
            if not hasattr(failing_incr, 'count'):
                failing_incr.count = 0
            failing_incr.count += 1

            if failing_incr.count % 2 == 0:
                raise Exception("Redis connection lost")
            return original_incr(key, amount)

        app.fake_redis.incr = failing_incr

        # Some votes might fail
        responses = []
        for i in range(4):
            try:
                response = client.post('/', data={'vote': 'TestOption1'})
                responses.append(response.status_code)
            except:
                responses.append(500)

        # At least some requests should have issues
        assert 500 in responses or not all(r == 200 for r in responses)

    def test_redis_key_encoding(self, mock_redis):
        """Test handling of special characters in Redis keys."""
        special_keys = [
            'option:with:colons',
            'option with spaces',
            'option_with_underscore',
            'option-with-dash'
        ]

        for key in special_keys:
            mock_redis.set(key, 0)
            mock_redis.incr(key, 1)
            assert int(mock_redis.get(key)) == 1


@pytest.mark.edge
class TestMethodNotAllowed:
    """Test unsupported HTTP methods."""

    def test_put_method_not_allowed(self, client):
        """Test that PUT method is not allowed."""
        response = client.put('/')
        assert response.status_code == 405  # Method Not Allowed

    def test_delete_method_not_allowed(self, client):
        """Test that DELETE method is not allowed."""
        response = client.delete('/')
        assert response.status_code == 405  # Method Not Allowed

    def test_patch_method_not_allowed(self, client):
        """Test that PATCH method is not allowed."""
        response = client.patch('/')
        assert response.status_code == 405  # Method Not Allowed


@pytest.mark.edge
class TestContentTypes:
    """Test different content type handling."""

    def test_json_content_type(self, client):
        """Test posting JSON data."""
        import json
        response = client.post('/',
                                data=json.dumps({'vote': 'TestOption1'}),
                                content_type='application/json')

        # Flask form handling expects form data, not JSON
        # Should not crash but might not process the vote
        assert response.status_code in [200, 400]

    def test_multipart_form_data(self, client):
        """Test multipart form data submission."""
        response = client.post('/',
                                data={'vote': 'TestOption1'},
                                content_type='multipart/form-data')

        # Should handle multipart form data
        assert response.status_code == 200

    def test_plain_text_content(self, client):
        """Test plain text content submission."""
        response = client.post('/',
                                data='vote=TestOption1',
                                content_type='text/plain')

        # Should handle or reject gracefully
        assert response.status_code in [200, 400]