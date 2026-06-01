import pytest
import requests
import time

BASE_URL = "https://qa-testing-navy.vercel.app"

@pytest.fixture(scope="function")
def base_headers():
    """Dynamically generates a completely distinct X-Candidate-ID per test method."""
    unique_id = f"candidate_prava_{int(time.time() * 1000)}"
    return {
        "X-Candidate-ID": unique_id,
        "Content-Type": "application/json"
    }

@pytest.fixture(scope="function")
def auth_token(base_headers):
    """Mints an isolated authentication token valid for a crisp 5-second window."""
    url = f"{BASE_URL}/api/auth"
    payload = {"username": "test_user", "password": "password123"}
    
    response = requests.post(url, json=payload, headers=base_headers)
    assert response.status_code in [200, 201], f"Auth failed: {response.text}"
    
    token = response.json().get("token")
    assert token, "Token missing from response data structure"
    return token

@pytest.fixture(scope="function")
def authenticated_headers(base_headers, auth_token):
    """Provides valid authenticated execution headers targeting an isolated session state."""
    headers = base_headers.copy()
    headers["Authorization"] = f"Bearer {auth_token}"
    return headers

@pytest.fixture(scope="function")
def created_video(authenticated_headers):
    """Creates a temporary isolated video asset and ensures it is securely torn down."""
    url = f"{BASE_URL}/api/videos"
    payload = {
        "title": "Test Automation Video",
        "videoUrl": "https://example.com/sample-video.mp4"
    }
    
    response = requests.post(url, json=payload, headers=authenticated_headers)
    assert response.status_code in [200, 201], f"Failed to create video: {response.text}"
    
    video_data = response.json()
    video_id = video_data.get("id")
    
    yield video_data
    
    # Teardown: Clean up the asset immediately using the specific functional headers
    teardown_url = f"{BASE_URL}/api/videos/{video_id}"
    requests.delete(teardown_url, headers=authenticated_headers)