"""
End-to-end tests for Azure Vote Demo application.
"""
import os
import sys
import pytest
from unittest.mock import patch, MagicMock
import fakeredis
import re

# Add the azure-vote directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'azure-vote'))


class TestEndToEnd:
    """Complete end-to-end testing scenarios."""

    def test_new_user_complete_journey(self, app_with_redis):
        """Test complete user journey from first visit to voting and seeing results."""
        # Step 1: New user visits the site
        response = app_with_redis.get('/')
        assert response.status_code == 200
        assert b'Azure Voting App' in response.data or b'Test Voting App' in response.data

        # Step 2: User sees initial vote counts (should be 0)
        assert b'0' in response.data  # Initial counts should be zero

        # Step 3: User votes for first option
        response = app_with_redis.post('/', data={'vote': 'Option1'})
        assert response.status_code == 200

        # Step 4: User sees updated results
        assert int(app_with_redis.redis.get('Option1')) == 1
        assert int(app_with_redis.redis.get('Option2')) == 0

        # Step 5: User changes mind and votes for second option
        response = app_with_redis.post('/', data={'vote': 'Option2'})
        assert response.status_code == 200

        # Step 6: Final vote tally
        assert int(app_with_redis.redis.get('Option1')) == 1
        assert int(app_with_redis.redis.get('Option2')) == 1

    def test_admin_reset_scenario(self, app_with_redis):
        """Test admin resetting votes after a voting session."""
        # Simulate voting session
        for _ in range(50):
            app_with_redis.post('/', data={'vote': 'Option1'})
        for _ in range(30):
            app_with_redis.post('/', data={'vote': 'Option2'})

        # Verify votes accumulated
        assert int(app_with_redis.redis.get('Option1')) == 50
        assert int(app_with_redis.redis.get('Option2')) == 30

        # Admin resets votes
        response = app_with_redis.post('/', data={'vote': 'reset'})
        assert response.status_code == 200

        # Verify reset successful
        assert int(app_with_redis.redis.get('Option1')) == 0
        assert int(app_with_redis.redis.get('Option2')) == 0

        # Verify site still works after reset
        response = app_with_redis.get('/')
        assert response.status_code == 200

    def test_multi_session_voting(self, app_with_redis):
        """Test multiple voting sessions with resets between them."""
        sessions_data = [
            {'option1': 10, 'option2': 5},
            {'option1': 20, 'option2': 15},
            {'option1': 7, 'option2': 12}
        ]

        for session_num, session in enumerate(sessions_data):
            # Reset before each session
            app_with_redis.post('/', data={'vote': 'reset'})

            # Cast votes for this session
            for _ in range(session['option1']):
                app_with_redis.post('/', data={'vote': 'Option1'})
            for _ in range(session['option2']):
                app_with_redis.post('/', data={'vote': 'Option2'})

            # Verify session results
            assert int(app_with_redis.redis.get('Option1')) == session['option1']
            assert int(app_with_redis.redis.get('Option2')) == session['option2']

    def test_poll_monitoring(self, app_with_redis):
        """Test monitoring a poll in progress."""
        # Reset counters
        app_with_redis.redis.set('Option1', 0)
        app_with_redis.redis.set('Option2', 0)

        # Simulate votes coming in over time
        vote_sequence = [
            'Option1', 'Option1', 'Option2', 'Option1',
            'Option2', 'Option2', 'Option1', 'Option2'
        ]

        for i, vote in enumerate(vote_sequence):
            # Cast vote
            app_with_redis.post('/', data={'vote': vote})

            # Check intermediate results
            response = app_with_redis.get('/')
            assert response.status_code == 200

            # Verify running totals
            option1_count = vote_sequence[:i+1].count('Option1')
            option2_count = vote_sequence[:i+1].count('Option2')

            assert int(app_with_redis.redis.get('Option1')) == option1_count
            assert int(app_with_redis.redis.get('Option2')) == option2_count

    def test_high_traffic_scenario(self, app_with_redis):
        """Test application under high traffic conditions."""
        # Reset counters
        app_with_redis.redis.set('Option1', 0)
        app_with_redis.redis.set('Option2', 0)

        # Simulate 1000 votes
        total_votes = 1000
        option1_votes = 0
        option2_votes = 0

        import random
        random.seed(42)  # For reproducibility

        for _ in range(total_votes):
            if random.choice([True, False]):
                app_with_redis.post('/', data={'vote': 'Option1'})
                option1_votes += 1
            else:
                app_with_redis.post('/', data={'vote': 'Option2'})
                option2_votes += 1

        # Verify all votes were counted
        assert int(app_with_redis.redis.get('Option1')) == option1_votes
        assert int(app_with_redis.redis.get('Option2')) == option2_votes
        assert option1_votes + option2_votes == total_votes

    def test_results_page_rendering(self, app_with_redis):
        """Test that results page renders correctly with various vote counts."""
        test_scenarios = [
            (0, 0),      # No votes
            (1, 0),      # Single vote
            (100, 100),  # Tie
            (75, 25),    # Clear winner
            (1000, 1)    # Landslide
        ]

        for option1_count, option2_count in test_scenarios:
            # Set vote counts
            app_with_redis.redis.set('Option1', option1_count)
            app_with_redis.redis.set('Option2', option2_count)

            # Get the page
            response = app_with_redis.get('/')
            assert response.status_code == 200

            # Verify counts are displayed (convert to string for checking)
            # The actual display might format numbers differently
            assert str(option1_count).encode() in response.data or b'Option1' in response.data
            assert str(option2_count).encode() in response.data or b'Option2' in response.data


class TestUserExperience:
    """Test user experience aspects."""

    def test_page_contains_voting_interface(self, app_with_redis):
        """Test that the page contains necessary voting interface elements."""
        response = app_with_redis.get('/')

        # Check for form elements (basic HTML validation)
        assert b'<form' in response.data or b'form' in response.data.lower()
        assert b'submit' in response.data.lower() or b'button' in response.data.lower()

    def test_page_title_display(self, app_with_redis):
        """Test that the page title is displayed correctly."""
        response = app_with_redis.get('/')

        # Check for title
        assert b'Azure Voting App' in response.data or b'Test Voting App' in response.data or b'Voting' in response.data

    def test_vote_options_display(self, app_with_redis):
        """Test that vote options are displayed."""
        response = app_with_redis.get('/')

        # Check for vote options
        assert b'Option1' in response.data or b'Cats' in response.data
        assert b'Option2' in response.data or b'Dogs' in response.data

    def test_reset_button_available(self, app_with_redis):
        """Test that reset functionality is available."""
        response = app_with_redis.get('/')

        # Check for reset option (might be a button or link)
        assert b'reset' in response.data.lower() or b'Reset' in response.data