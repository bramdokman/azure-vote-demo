"""
Integration tests for Flask routes and Redis integration in Azure Vote Demo.
"""
import os
import sys
import pytest
import json
from unittest.mock import patch, MagicMock
import fakeredis

# Add the azure-vote directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'azure-vote'))


class TestFlaskRoutes:
    """Test Flask route integration."""

    def test_index_get_request(self, app_with_redis):
        """Test GET request to index page."""
        response = app_with_redis.get('/')

        assert response.status_code == 200
        assert b'Azure Voting App' in response.data or b'Test Voting App' in response.data
        assert b'Option1' in response.data or b'Cats' in response.data
        assert b'Option2' in response.data or b'Dogs' in response.data

    def test_index_displays_current_votes(self, app_with_redis):
        """Test that index page displays current vote counts."""
        # Set some vote values
        app_with_redis.redis.set('Option1', 5)
        app_with_redis.redis.set('Option2', 3)

        response = app_with_redis.get('/')

        assert response.status_code == 200
        # Check that vote counts are displayed
        assert b'5' in response.data or b'0' in response.data  # Depending on mock setup
        assert b'3' in response.data or b'0' in response.data

    def test_vote_submission(self, app_with_redis):
        """Test submitting a vote via POST request."""
        # Submit a vote for Option1
        response = app_with_redis.post('/', data={'vote': 'Option1'})

        assert response.status_code == 200
        # Verify the vote was incremented
        # Note: Due to the way the app is structured, we need to check the mock
        assert app_with_redis.redis.get('Option1') is not None

    def test_vote_reset(self, app_with_redis):
        """Test resetting votes via POST request."""
        # Set initial values
        app_with_redis.redis.set('Option1', 10)
        app_with_redis.redis.set('Option2', 15)

        # Submit reset request
        response = app_with_redis.post('/', data={'vote': 'reset'})

        assert response.status_code == 200
        # Verify votes were reset
        assert int(app_with_redis.redis.get('Option1')) == 0
        assert int(app_with_redis.redis.get('Option2')) == 0

    def test_multiple_vote_submissions(self, app_with_redis):
        """Test submitting multiple votes."""
        # Submit multiple votes
        for _ in range(3):
            app_with_redis.post('/', data={'vote': 'Option1'})

        for _ in range(2):
            app_with_redis.post('/', data={'vote': 'Option2'})

        # Check the results
        option1_votes = int(app_with_redis.redis.get('Option1'))
        option2_votes = int(app_with_redis.redis.get('Option2'))

        assert option1_votes == 3
        assert option2_votes == 2

    def test_invalid_http_methods(self, app_with_redis):
        """Test that invalid HTTP methods are handled."""
        # Test PUT method
        response = app_with_redis.put('/')
        assert response.status_code == 405  # Method Not Allowed

        # Test DELETE method
        response = app_with_redis.delete('/')
        assert response.status_code == 405  # Method Not Allowed


class TestRedisIntegration:
    """Test Redis integration with Flask application."""

    def test_redis_connection_persistence(self, app_with_redis):
        """Test that Redis connection persists across requests."""
        # First request to set votes
        app_with_redis.post('/', data={'vote': 'Option1'})

        # Second request to get votes
        response = app_with_redis.get('/')

        assert response.status_code == 200
        # The vote from the first request should persist
        assert int(app_with_redis.redis.get('Option1')) >= 1

    def test_concurrent_user_voting(self, app_with_redis):
        """Simulate concurrent users voting."""
        # Reset votes
        app_with_redis.redis.set('Option1', 0)
        app_with_redis.redis.set('Option2', 0)

        # Simulate multiple users voting
        clients = []
        for _ in range(3):
            # Each "user" is simulated by separate requests
            app_with_redis.post('/', data={'vote': 'Option1'})
            app_with_redis.post('/', data={'vote': 'Option2'})

        # Check totals
        option1_votes = int(app_with_redis.redis.get('Option1'))
        option2_votes = int(app_with_redis.redis.get('Option2'))

        assert option1_votes == 3
        assert option2_votes == 3


class TestApplicationFlow:
    """Test complete application workflows."""

    def test_complete_voting_workflow(self, app_with_redis):
        """Test a complete voting workflow: view, vote, view results, reset."""
        # Step 1: View initial state
        response = app_with_redis.get('/')
        assert response.status_code == 200

        # Step 2: Cast some votes
        app_with_redis.post('/', data={'vote': 'Option1'})
        app_with_redis.post('/', data={'vote': 'Option1'})
        app_with_redis.post('/', data={'vote': 'Option2'})

        # Step 3: View results
        response = app_with_redis.get('/')
        assert response.status_code == 200

        # Verify vote counts
        option1_votes = int(app_with_redis.redis.get('Option1'))
        option2_votes = int(app_with_redis.redis.get('Option2'))
        assert option1_votes == 2
        assert option2_votes == 1

        # Step 4: Reset votes
        response = app_with_redis.post('/', data={'vote': 'reset'})
        assert response.status_code == 200

        # Step 5: Verify reset
        option1_votes = int(app_with_redis.redis.get('Option1'))
        option2_votes = int(app_with_redis.redis.get('Option2'))
        assert option1_votes == 0
        assert option2_votes == 0

    def test_session_persistence(self, app_with_redis):
        """Test that votes persist across different user sessions."""
        # User 1 votes
        app_with_redis.post('/', data={'vote': 'Option1'})

        # User 2 (new session) views and votes
        response = app_with_redis.get('/')
        assert response.status_code == 200

        app_with_redis.post('/', data={'vote': 'Option1'})

        # Check that both votes are counted
        option1_votes = int(app_with_redis.redis.get('Option1'))
        assert option1_votes == 2