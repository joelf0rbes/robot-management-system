from fastapi.testclient import TestClient
from main import app
from unittest.mock import patch


client = TestClient(app)


def test_unauthorized_move():
    # Attempting to move without a token
    response = client.post("/api/move", json={"x": 10, "y": 10})

    # The API should block this and return a 401 Unauthorized status
    assert response.status_code == 401


def test_viewer_role_move():
    # Simulate a valid "Viewer" role token
    viewer_token = "valid_viewer_token"  # Replace with the actual token format if needed
    headers = {"Authorization": f"Bearer {viewer_token}"}

    # Attempting to move with a Viewer role token
    response = client.post("/api/move", json={"x": 10, "y": 10}, headers=headers)

    # The API should block this and return a 403 Forbidden status
    assert response.status_code == 403


@patch('robot_client.RobotClient.move')  # Mock the robot client's move method
def test_admin_role_move(mock_move):
    # Mock the robot move to succeed
    mock_move.return_value = {"message": "Moving robot to (10, 10)"}

    # Simulate a valid "Commander" role token
    admin_token = "valid_commander_token"  # Replace with the actual token format if needed
    headers = {"Authorization": f"Bearer {admin_token}"}

    # Attempting to move with an Commander role token
    response = client.post("/api/move", json={"x": 10, "y": 10}, headers=headers)

    # The API should allow this and return a 200 OK status
    assert response.status_code == 200
    assert response.json() == {"message": "Moving robot to (10, 10)"}


def test_invalid_token():
    # Simulate an invalid token
    invalid_token = "invalid_token"
    headers = {"Authorization": f"Bearer {invalid_token}"}

    # Attempting to move with an invalid token
    response = client.post("/api/move", json={"x": 10, "y": 10}, headers=headers)

    # The API should block this and return a 401 Unauthorized status
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid or missing token"}


def test_successful_recon_mission():
    """
    Test a successful Recon mission (Type 1).
    """
    response = client.post(
        "/api/mission_stats",
        json={"type": 1, "dist": 100, "batt": 50}
    )
    assert response.status_code == 200
    assert response.json() == {
        "status": "success",
        "mission": "recon",
        "final_score": 20.0
    }


def test_successful_transport_mission_with_heavy_payload():
    """
    Test a successful Transport mission (Type 2) with a heavy payload (> 50).
    """
    response = client.post(
        "/api/mission_stats",
        json={"type": 2, "dist": 100, "batt": 50, "payload_weight": 60}
    )
    assert response.status_code == 200
    assert response.json() == {
        "status": "success",
        "mission": "transport",
        "final_score": 4.0  # Adjusted for payload penalty
    }


def test_request_missing_batt_key():
    """
    Test a request missing the "batt" key (Expect a 422 error).
    """
    response = client.post(
        "/api/mission_stats",
        json={"type": 1, "dist": 100}
    )
    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == "Field required"


def test_score_capped_at_max():
    """
    Test a mission where the calculated score exceeds 100 (Verify it caps at 100).
    """
    response = client.post(
        "/api/mission_stats",
        json={"type": 1, "dist": 1000, "batt": 5}
    )
    assert response.status_code == 200
    assert response.json() == {
        "status": "success",
        "mission": "recon",
        "final_score": 100.0  # Capped at MAX_SCORE
    }
