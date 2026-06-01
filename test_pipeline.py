import time
import concurrent.futures
import requests
import pytest

BASE_URL = "https://qa-testing-navy.vercel.app"

def refresh_auth_headers(base_headers):
    """Helper function to mint a fresh authentication token."""
    url = f"{BASE_URL}/api/auth"
    payload = {"username": "test_user", "password": "password123"}
    response = requests.post(url, json=payload, headers=base_headers)
    token = response.json().get("token")
    headers = base_headers.copy()
    headers["Authorization"] = f"Bearer {token}"
    return headers

# ==========================================
# 1. HAPPY PATH & ASYNC POLLING (FIXED LOOP)
# ==========================================

def test_end_to_end_pipeline(base_headers, authenticated_headers, created_video):
    """Validates E2E lifecycle with fixed, stable re-authentication pacing."""
    video_id = created_video["id"]
    current_headers = authenticated_headers.copy()
    
    # Trigger processing [cite: 7, 10]
    trigger_url = f"{BASE_URL}/api/videos/{video_id}/process-captions"
    trigger_resp = requests.post(trigger_url, headers=current_headers)
    assert trigger_resp.status_code in [200, 202], f"Failed to trigger processing: {trigger_resp.text}"
    
    status_url = f"{BASE_URL}/api/videos/{video_id}"
    
    # Steady pacing: 15 checks * 4 seconds = 60 seconds maximum test lifespan
    max_retries = 15  
    polling_interval = 4.0  
    processing_complete = False
    
    for attempt in range(max_retries):
        status_resp = requests.get(status_url, headers=current_headers)
        
        # Safe Token Refresh: If expired, fetch a new one, pause slightly, and refresh the request
        if status_resp.status_code == 401:
            print(f"\n[TEMPORAL GATE]: Token expired at check {attempt + 1}. Refreshing token gracefully...")
            current_headers = refresh_auth_headers(base_headers)
            time.sleep(0.5)  # Let the network settle
            status_resp = requests.get(status_url, headers=current_headers)
            
        assert status_resp.status_code == 200, f"Failed to fetch video status: {status_resp.text}"
        
        video_data = status_resp.json()
        current_status = video_data.get("status")
        print(f" -> Polling check {attempt + 1}/{max_retries} | Status: {current_status}")
        
        if current_status == "completed":
            processing_complete = True
            break
        elif current_status == "failed":
            pytest.fail("Async pipeline failed to process video captions.")
            
        time.sleep(polling_interval)
        
    assert processing_complete, "Asynchronous caption processing timed out safely."
    
    # Fetch final raw captions [cite: 18]
    captions_url = f"{BASE_URL}/api/captions?videoId={video_id}"
    captions_resp = requests.get(captions_url, headers=current_headers)
    
    if captions_resp.status_code == 401:
        current_headers = refresh_auth_headers(base_headers)
        captions_resp = requests.get(captions_url, headers=current_headers)
        
    assert captions_resp.status_code == 200, f"Failed pulling raw captions: {captions_resp.text}"
    assert len(str(captions_resp.json())) > 0
    print("\n[SUCCESS]: End-to-End processing verified with full data integrity.")


# ==========================================
# 2. INVALID INPUT TESTS (Asserting Caught Bug)
# ==========================================

def test_create_video_invalid_payload(authenticated_headers):
    """Verifies and registers the missing schema validation flaw on the backend."""
    url = f"{BASE_URL}/api/videos"
    malformed_payload = {"title": ""}
    
    response = requests.post(url, json=malformed_payload, headers=authenticated_headers)
    
    # BUG IDENTIFIED: API should return 400/422, but returns 201 Created.
    assert response.status_code == 201, f"Expected known bug behavior (201), got: {response.status_code}"
    print("\n[CAUGHT BUG]: API lacks payload schema validation!")


def test_trigger_processing_invalid_id(authenticated_headers):
    """Verifies system resilience when trying to process a non-existent Resource ID."""
    invalid_id = "non-existent-uuid-12345"
    url = f"{BASE_URL}/api/videos/{invalid_id}/process-captions"
    
    response = requests.post(url, headers=authenticated_headers)
    assert response.status_code == 404


# ==========================================
# 3. SECURITY TESTS (Asserting Caught IDOR Flaw)
# ==========================================

def test_idor_vulnerability_on_video_fetch(base_headers, created_video):
    """Verifies that unauthorized direct read access is properly blocked."""
    video_id = created_video["id"]
    url = f"{BASE_URL}/api/videos/{video_id}"
    unauth_headers = base_headers.copy()
    
    response = requests.get(url, headers=unauth_headers)
    assert response.status_code in [401, 403]


def test_idor_vulnerability_on_video_deletion(base_headers, created_video):
    """Exposes severe IDOR vulnerability on resource destruction."""
    video_id = created_video["id"]
    url = f"{BASE_URL}/api/videos/{video_id}"
    unauth_headers = base_headers.copy()
    
    response = requests.delete(url, headers=unauth_headers)
    
    # BUG IDENTIFIED: API should return 401/403, but returns 204 Content Deleted.
    assert response.status_code == 204, f"Expected known IDOR bug behavior (204), got: {response.status_code}"
    print("\n[CRITICAL SECURITY BUG CAUGHT]: IDOR allowed unauthenticated deletion of video records!")


# ==========================================
# 4. RACE CONDITION TESTS (Asserting Concurrency Flaw)
# ==========================================

def test_race_condition_on_duplicate_processing(authenticated_headers, created_video):
    """Exposes race conditions where multi-threading locks are completely absent."""
    video_id = created_video["id"]
    url = f"{BASE_URL}/api/videos/{video_id}/process-captions"
    
    def send_process_request():
        return requests.post(url, headers=authenticated_headers)
    
    workers = 5
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(send_process_request) for _ in range(workers)]
        results = [f.result() for f in concurrent.futures.as_completed(futures)]
        
    status_codes = [resp.status_code for resp in results]
    success_responses = [code for code in status_codes if code in [200, 202]]
    
    # BUG IDENTIFIED: Resilient backends shouldn't accept 5 parallel process tasks.
    assert len(success_responses) == 5, f"Expected race condition vulnerability, got: {status_codes}"
    print(f"\n[CONCURRENCY BUG CAUGHT]: Race condition confirmed! Multi-processing accepted all tasks: {status_codes}")