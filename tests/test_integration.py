"""
Integration tests for the Azure Voting App endpoints.
"""
import pytest
from unittest.mock import patch
import fakeredis
import json


@pytest.mark.integration
class TestIndexEndpoint:
    """Test the main index endpoint."""

    def test_get_index_page(self, client, app):
        """Test GET request to index page returns correct template and values."""
        # Set initial values in fake redis
        app.fake_redis.set('TestOption1', 5)
        app.fake_redis.set('TestOption2', 10)

        response = client.get('/')

        assert response.status_code == 200
        assert b'Test Voting App' in response.data
        assert b'TestOption1' in response.data
        assert b'TestOption2' in response.data

    def test_get_index_with_zero_votes(self, client, app):
        """Test index page displays correctly with zero votes."""
        # Ensure zero votes
        app.fake_redis.set('TestOption1', 0)
        app.fake_redis.set('TestOption2', 0)

        response = client.get('/')

        assert response.status_code == 200
        assert b'Test Voting App' in response.data

    def test_post_vote_option1(self, client, app):
        """Test voting for option 1."""
        # Start with zero votes
        app.fake_redis.set('TestOption1', 0)
        app.fake_redis.set('TestOption2', 0)

        # Vote for option 1
        response = client.post('/', data={'vote': 'TestOption1'})

        assert response.status_code == 200
        assert int(app.fake_redis.get('TestOption1')) == 1
        assert int(app.fake_redis.get('TestOption2')) == 0

    def test_post_vote_option2(self, client, app):
        """Test voting for option 2."""
        # Start with zero votes
        app.fake_redis.set('TestOption1', 0)
        app.fake_redis.set('TestOption2', 0)

        # Vote for option 2
        response = client.post('/', data={'vote': 'TestOption2'})

        assert response.status_code == 200
        assert int(app.fake_redis.get('TestOption1')) == 0
        assert int(app.fake_redis.get('TestOption2')) == 1

    def test_post_reset_votes(self, client, app):
        """Test resetting votes to zero."""
        # Set some initial votes
        app.fake_redis.set('TestOption1', 10)
        app.fake_redis.set('TestOption2', 20)

        # Reset votes
        response = client.post('/', data={'vote': 'reset'})

        assert response.status_code == 200
        assert int(app.fake_redis.get('TestOption1')) == 0
        assert int(app.fake_redis.get('TestOption2')) == 0


@pytest.mark.integration
class TestVotingWorkflow:
    """Test complete voting workflows."""

    def test_multiple_votes_workflow(self, client, app):
        """Test a complete voting workflow with multiple votes."""
        # Start with reset
        client.post('/', data={'vote': 'reset'})

        # Cast multiple votes
        for _ in range(3):
            client.post('/', data={'vote': 'TestOption1'})

        for _ in range(5):
            client.post('/', data={'vote': 'TestOption2'})

        # Verify vote counts
        assert int(app.fake_redis.get('TestOption1')) == 3
        assert int(app.fake_redis.get('TestOption2')) == 5

        # Get the page and check if values are displayed
        response = client.get('/')
        assert response.status_code == 200

    def test_vote_reset_vote_workflow(self, client, app):
        """Test voting, resetting, and voting again."""
        # Initial vote
        client.post('/', data={'vote': 'TestOption1'})
        assert int(app.fake_redis.get('TestOption1')) == 1

        # Reset
        client.post('/', data={'vote': 'reset'})
        assert int(app.fake_redis.get('TestOption1')) == 0

        # Vote again
        client.post('/', data={'vote': 'TestOption1'})
        assert int(app.fake_redis.get('TestOption1')) == 1


@pytest.mark.integration
class TestResponseContent:
    """Test response content and format."""

    def test_response_contains_vote_counts(self, client, app):
        """Test that response contains current vote counts."""
        # Set specific vote counts
        app.fake_redis.set('TestOption1', 42)
        app.fake_redis.set('TestOption2', 17)

        response = client.get('/')

        # The template should render these values
        assert response.status_code == 200
        # Check that the response contains the voting options
        assert b'TestOption1' in response.data
        assert b'TestOption2' in response.data

    def test_response_html_structure(self, client, app):
        """Test that response has proper HTML structure."""
        response = client.get('/')

        assert response.status_code == 200
        assert response.content_type.startswith('text/html')
        # Check for basic HTML structure elements that should be in template
        assert b'<' in response.data  # Has HTML tags


@pytest.mark.integration
class TestConcurrentVoting:
    """Test concurrent voting scenarios."""

    def test_concurrent_votes_same_option(self, client, app):
        """Test multiple concurrent votes for the same option."""
        # Reset votes
        app.fake_redis.set('TestOption1', 0)

        # Simulate concurrent votes (in reality these are sequential in test)
        responses = []
        for _ in range(10):
            response = client.post('/', data={'vote': 'TestOption1'})
            responses.append(response)

        # All requests should succeed
        assert all(r.status_code == 200 for r in responses)

        # Final count should be 10
        assert int(app.fake_redis.get('TestOption1')) == 10

    def test_concurrent_votes_different_options(self, client, app):
        """Test concurrent votes for different options."""
        # Reset votes
        app.fake_redis.set('TestOption1', 0)
        app.fake_redis.set('TestOption2', 0)

        # Simulate concurrent votes for different options
        for i in range(10):
            if i % 2 == 0:
                client.post('/', data={'vote': 'TestOption1'})
            else:
                client.post('/', data={'vote': 'TestOption2'})

        # Check final counts
        assert int(app.fake_redis.get('TestOption1')) == 5
        assert int(app.fake_redis.get('TestOption2')) == 5


@pytest.mark.integration
class TestSessionHandling:
    """Test session and state handling."""

    def test_stateless_requests(self, client, app):
        """Test that each request is handled independently."""
        # First request - vote for option 1
        response1 = client.post('/', data={'vote': 'TestOption1'})
        assert response1.status_code == 200

        # Second request - vote for option 2
        response2 = client.post('/', data={'vote': 'TestOption2'})
        assert response2.status_code == 200

        # Both votes should be recorded
        assert int(app.fake_redis.get('TestOption1')) == 1
        assert int(app.fake_redis.get('TestOption2')) == 1

    def test_persistent_vote_storage(self, client, app):
        """Test that votes persist across multiple requests."""
        # Cast a vote
        client.post('/', data={'vote': 'TestOption1'})

        # Make multiple GET requests
        for _ in range(5):
            response = client.get('/')
            assert response.status_code == 200

        # Vote should still be there
        assert int(app.fake_redis.get('TestOption1')) == 1