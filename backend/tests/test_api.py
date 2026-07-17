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
