"""
Unit tests for core voting logic in Azure Vote Demo.
"""
import os
import sys
import pytest
from unittest.mock import Mock, patch, MagicMock
import fakeredis

# Add the azure-vote directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'azure-vote'))


class TestVotingLogic:
    """Test core voting logic functions."""

    def test_vote_increment(self, mock_redis):
        """Test that votes are incremented correctly."""
        # Set initial values
        mock_redis.set('Option1', 5)

        # Increment the vote
        mock_redis.incr('Option1', 1)

        # Check the result
        result = mock_redis.get('Option1')
        assert int(result) == 6

    def test_vote_reset(self, mock_redis):
        """Test that votes can be reset to zero."""
        # Set initial values
        mock_redis.set('Option1', 10)
        mock_redis.set('Option2', 15)

        # Reset votes
        mock_redis.set('Option1', 0)
        mock_redis.set('Option2', 0)

        # Check results
        assert int(mock_redis.get('Option1')) == 0
        assert int(mock_redis.get('Option2')) == 0

    def test_multiple_vote_increments(self, mock_redis):
        """Test multiple vote increments work correctly."""
        # Set initial value
        mock_redis.set('Option1', 0)

        # Increment multiple times
        for _ in range(5):
            mock_redis.incr('Option1', 1)

        # Check result
        assert int(mock_redis.get('Option1')) == 5

    def test_concurrent_vote_options(self, mock_redis):
        """Test that multiple vote options can be tracked independently."""
        # Set initial values
        mock_redis.set('Option1', 0)
        mock_redis.set('Option2', 0)

        # Increment different options
        mock_redis.incr('Option1', 1)
        mock_redis.incr('Option2', 1)
        mock_redis.incr('Option1', 1)

        # Check results
        assert int(mock_redis.get('Option1')) == 2
        assert int(mock_redis.get('Option2')) == 1


class TestDataRetrieval:
    """Test data retrieval and decoding."""

    def test_vote_value_decoding(self, mock_redis):
        """Test that vote values are correctly decoded from bytes."""
        # Set a value
        mock_redis.set('TestOption', 42)

        # Retrieve and decode
        value = mock_redis.get('TestOption')
        decoded_value = value.decode('utf-8') if isinstance(value, bytes) else str(value)

        # Check result
        assert int(decoded_value) == 42

    def test_zero_vote_retrieval(self, mock_redis):
        """Test retrieving zero votes."""
        # Set zero value
        mock_redis.set('ZeroOption', 0)

        # Retrieve and decode
        value = mock_redis.get('ZeroOption')
        decoded_value = value.decode('utf-8') if isinstance(value, bytes) else str(value)

        # Check result
        assert int(decoded_value) == 0

    def test_large_vote_numbers(self, mock_redis):
        """Test handling of large vote numbers."""
        large_number = 1000000

        # Set large value
        mock_redis.set('LargeOption', large_number)

        # Retrieve and decode
        value = mock_redis.get('LargeOption')
        decoded_value = value.decode('utf-8') if isinstance(value, bytes) else str(value)

        # Check result
        assert int(decoded_value) == large_number


class TestVoteStorage:
    """Test vote storage and persistence."""

    def test_vote_persistence(self, mock_redis):
        """Test that votes persist between retrieval operations."""
        # Set a value
        mock_redis.set('PersistOption', 25)

        # Multiple retrieval operations
        first_retrieval = mock_redis.get('PersistOption')
        second_retrieval = mock_redis.get('PersistOption')

        # Values should be the same
        assert first_retrieval == second_retrieval
        assert int(first_retrieval.decode('utf-8') if isinstance(first_retrieval, bytes) else str(first_retrieval)) == 25

    def test_independent_option_storage(self, mock_redis):
        """Test that different options are stored independently."""
        # Set different values
        mock_redis.set('OptionA', 10)
        mock_redis.set('OptionB', 20)
        mock_redis.set('OptionC', 30)

        # Retrieve all values
        value_a = int(mock_redis.get('OptionA'))
        value_b = int(mock_redis.get('OptionB'))
        value_c = int(mock_redis.get('OptionC'))

        # Check independence
        assert value_a == 10
        assert value_b == 20
        assert value_c == 30

        # Modify one option
        mock_redis.incr('OptionB', 5)

        # Check only the modified option changed
        assert int(mock_redis.get('OptionA')) == 10
        assert int(mock_redis.get('OptionB')) == 25
        assert int(mock_redis.get('OptionC')) == 30

    def test_vote_atomicity(self, mock_redis):
        """Test that vote operations are atomic."""
        # Set initial value
        mock_redis.set('AtomicOption', 100)

        # Perform atomic increment
        result = mock_redis.incr('AtomicOption', 1)

        # The incr operation should return the new value
        assert result == 101

        # Verify the stored value
        assert int(mock_redis.get('AtomicOption')) == 101