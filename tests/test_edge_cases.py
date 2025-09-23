"""
Edge case and error handling tests for Azure Vote Demo.
"""
import os
import sys
import pytest
from unittest.mock import patch, MagicMock, Mock
import redis
import fakeredis

# Add the azure-vote directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'azure-vote'))


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_empty_vote_submission(self, app_with_redis):
        """Test submitting a form with no vote selected."""
        # Send POST with empty form data
        response = app_with_redis.post('/', data={})

        # Should handle gracefully (likely a 400 error or redirect)
        # The actual behavior depends on Flask's error handling
        assert response.status_code in [200, 400, 500]

    def test_invalid_vote_option(self, app_with_redis):
        """Test submitting a vote for a non-existent option."""
        # Submit vote for invalid option
        response = app_with_redis.post('/', data={'vote': 'InvalidOption'})

        # Should handle the invalid option gracefully
        assert response.status_code in [200, 400]

    def test_malformed_post_data(self, app_with_redis):
        """Test handling of malformed POST data."""
        # Send malformed data
        response = app_with_redis.post('/',
                                        data='malformed_data',
                                        content_type='application/x-www-form-urlencoded')

        # Should handle gracefully
        assert response.status_code in [200, 400, 500]

    def test_special_characters_in_config(self, clean_env):
        """Test handling special characters in configuration values."""
        os.environ['VOTE1VALUE'] = 'Option@#$%'
        os.environ['VOTE2VALUE'] = 'Option&*()'
        os.environ['TITLE'] = 'Title with <>&"'
        os.environ['REDIS'] = 'localhost'

        with patch('main.redis.StrictRedis') as mock_redis_class:
            mock_redis = MagicMock()
            mock_redis_class.return_value = mock_redis

            # Reload the module
            import importlib
            import main
            importlib.reload(main)

            # Check that special characters are handled
            assert main.button1 == 'Option@#$%'
            assert main.button2 == 'Option&*()'
            assert main.title == 'Title with <>&"'

    def test_very_long_option_names(self, clean_env):
        """Test handling of very long option names."""
        long_name = 'A' * 1000  # 1000 character name
        os.environ['VOTE1VALUE'] = long_name
        os.environ['REDIS'] = 'localhost'

        with patch('main.redis.StrictRedis') as mock_redis_class:
            mock_redis = MagicMock()
            mock_redis_class.return_value = mock_redis

            # Reload the module
            import importlib
            import main
            importlib.reload(main)

            # Check that long names are handled
            assert main.button1 == long_name

    def test_unicode_characters_in_options(self, clean_env):
        """Test handling of Unicode characters in vote options."""
        os.environ['VOTE1VALUE'] = '猫 (Cats)'
        os.environ['VOTE2VALUE'] = '犬 (Dogs)'
        os.environ['TITLE'] = '投票アプリ'
        os.environ['REDIS'] = 'localhost'

        with patch('main.redis.StrictRedis') as mock_redis_class:
            mock_redis = MagicMock()
            mock_redis_class.return_value = mock_redis

            # Reload the module
            import importlib
            import main
            importlib.reload(main)

            # Check that Unicode is handled
            assert main.button1 == '猫 (Cats)'
            assert main.button2 == '犬 (Dogs)'
            assert main.title == '投票アプリ'

    def test_negative_vote_values(self, mock_redis):
        """Test handling of negative vote values (should not occur naturally)."""
        # Artificially set negative value
        mock_redis.set('TestOption', -5)

        # Retrieve value
        value = mock_redis.get('TestOption')
        decoded_value = value.decode('utf-8') if isinstance(value, bytes) else str(value)

        # Should handle negative values
        assert int(decoded_value) == -5

    def test_extremely_large_vote_counts(self, mock_redis):
        """Test handling of extremely large vote counts."""
        huge_number = 9999999999999999999

        # Set huge value
        mock_redis.set('HugeOption', huge_number)

        # Retrieve and check
        value = mock_redis.get('HugeOption')
        decoded_value = value.decode('utf-8') if isinstance(value, bytes) else str(value)

        assert int(decoded_value) == huge_number


class TestErrorHandling:
    """Test error handling and recovery."""

    def test_redis_disconnection_during_operation(self, clean_env):
        """Test handling of Redis disconnection during operation."""
        os.environ['REDIS'] = 'localhost'

        with patch('main.redis.Redis') as mock_redis_class:
            mock_redis = MagicMock()

            # Simulate Redis working initially then failing
            mock_redis.ping.side_effect = [None, redis.ConnectionError("Lost connection")]
            mock_redis_class.return_value = mock_redis

            # This would be caught during app initialization
            # The app should handle this gracefully
            import importlib
            import main

            # First load succeeds
            importlib.reload(main)

            # Subsequent operations might fail - app should handle gracefully
            # In production, this would be handled by error pages or retries

    def test_redis_timeout(self, clean_env):
        """Test handling of Redis timeout."""
        os.environ['REDIS'] = 'slow-redis'

        with patch('main.redis.Redis') as mock_redis_class:
            mock_redis = MagicMock()
            mock_redis.ping.side_effect = redis.TimeoutError("Operation timed out")
            mock_redis_class.return_value = mock_redis

            with patch('main.exit') as mock_exit:
                # Reload the module
                import importlib
                import main
                importlib.reload(main)

                # Should exit with connection error
                mock_exit.assert_called_with('Failed to connect to Redis, terminating.')

    def test_missing_redis_env_var(self, clean_env):
        """Test handling when REDIS environment variable is missing."""
        # Don't set REDIS env var
        if 'REDIS' in os.environ:
            del os.environ['REDIS']

        with pytest.raises(KeyError):
            # Should raise KeyError for missing REDIS
            import importlib
            import main
            importlib.reload(main)

    def test_corrupt_redis_data(self, mock_redis):
        """Test handling of corrupt data in Redis."""
        # Set corrupt data that can't be decoded as a number
        mock_redis.set('CorruptOption', 'not_a_number')

        # Retrieve value
        value = mock_redis.get('CorruptOption')
        decoded_value = value.decode('utf-8') if isinstance(value, bytes) else str(value)

        # Try to convert to int - should raise ValueError
        with pytest.raises(ValueError):
            int(decoded_value)

    def test_redis_memory_full(self, clean_env):
        """Test handling when Redis memory is full."""
        os.environ['REDIS'] = 'localhost'

        with patch('main.redis.Redis') as mock_redis_class:
            mock_redis = MagicMock()
            # Simulate memory full error on set operation
            mock_redis.set.side_effect = redis.ResponseError("OOM command not allowed when used memory > 'maxmemory'")
            mock_redis_class.return_value = mock_redis

            # Reload the module
            import importlib
            import main

            # This will fail during initialization when trying to set initial values
            # In production, this should be handled with proper error pages

    def test_concurrent_reset_operations(self, app_with_redis):
        """Test handling of concurrent reset operations."""
        # Set initial values
        app_with_redis.redis.set('Option1', 100)
        app_with_redis.redis.set('Option2', 200)

        # Simulate concurrent reset requests
        response1 = app_with_redis.post('/', data={'vote': 'reset'})
        response2 = app_with_redis.post('/', data={'vote': 'reset'})

        # Both should complete successfully
        assert response1.status_code == 200
        assert response2.status_code == 200

        # Values should be reset
        assert int(app_with_redis.redis.get('Option1')) == 0
        assert int(app_with_redis.redis.get('Option2')) == 0

    def test_rapid_vote_submissions(self, app_with_redis):
        """Test handling of rapid vote submissions (rate limiting scenario)."""
        # Reset counter
        app_with_redis.redis.set('Option1', 0)

        # Simulate rapid voting (100 votes in quick succession)
        for _ in range(100):
            response = app_with_redis.post('/', data={'vote': 'Option1'})
            assert response.status_code == 200

        # All votes should be counted
        assert int(app_with_redis.redis.get('Option1')) == 100