"""
Simplified test suite for Azure Vote application
"""
import pytest
import os
import sys
from unittest.mock import Mock, patch
import fakeredis

# Add the azure-vote directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'azure-vote'))


def test_app_exists():
    """Test that Flask app can be imported"""
    import main
    assert main.app is not None


def test_config_loading():
    """Test configuration loading"""
    import main

    # Check default config values
    assert main.app.config['TITLE'] == 'Azure Voting App'
    assert main.app.config['VOTE1VALUE'] == 'Cats'
    assert main.app.config['VOTE2VALUE'] == 'Dogs'


def test_routes_exist():
    """Test that routes are defined"""
    import main

    # Get all rules
    rules = list(main.app.url_map.iter_rules())

    # Check that index route exists
    route_paths = [rule.rule for rule in rules]
    assert '/' in route_paths


def test_index_get_request():
    """Test GET request to index route"""
    import main

    # Use test client
    main.app.config['TESTING'] = True
    client = main.app.test_client()

    # Make GET request
    response = client.get('/')

    # Check response
    assert response.status_code == 200
    assert b'Azure Voting App' in response.data


def test_vote_post_request():
    """Test POST request to vote"""
    import main

    # Use test client
    main.app.config['TESTING'] = True
    client = main.app.test_client()

    # Vote for Cats
    response = client.post('/', data={'vote': 'Cats'})

    # Check response
    assert response.status_code == 200


def test_reset_functionality():
    """Test reset vote functionality"""
    import main

    # Use test client
    main.app.config['TESTING'] = True
    client = main.app.test_client()

    # Vote first
    client.post('/', data={'vote': 'Cats'})
    client.post('/', data={'vote': 'Dogs'})

    # Reset votes
    response = client.post('/', data={'vote': 'reset'})

    # Check response
    assert response.status_code == 200
    assert b'value1=0' in response.data.replace(b' ', b'') or b'value1="0"' in response.data.replace(b' ', b'')
    assert b'value2=0' in response.data.replace(b' ', b'') or b'value2="0"' in response.data.replace(b' ', b'')


def test_multiple_votes():
    """Test multiple votes accumulate"""
    import main

    # Use test client
    main.app.config['TESTING'] = True
    client = main.app.test_client()

    # Vote multiple times
    for i in range(3):
        client.post('/', data={'vote': 'Cats'})

    # Check response
    response = client.get('/')
    assert response.status_code == 200
    # Should have 3 votes for Cats
    assert b'value1=3' in response.data.replace(b' ', b'') or b'"value1":3' in response.data.replace(b' ', b'')


def test_environment_override():
    """Test environment variable override"""
    # Set environment variables
    os.environ['VOTE1VALUE'] = 'Pizza'
    os.environ['VOTE2VALUE'] = 'Burger'

    # Reload module to pick up env vars
    import importlib
    import main
    importlib.reload(main)

    # Check values were overridden
    assert main.button1 == 'Pizza'
    assert main.button2 == 'Burger'

    # Clean up
    del os.environ['VOTE1VALUE']
    del os.environ['VOTE2VALUE']

    # Reload again
    importlib.reload(main)


def test_redis_initialization():
    """Test Redis values are initialized"""
    import main

    # Check that Redis has been initialized
    # Values should be set to 0 if they didn't exist
    assert main.r is not None

    # Check we can get values
    val1 = main.r.get(main.button1)
    val2 = main.r.get(main.button2)

    assert val1 is not None
    assert val2 is not None