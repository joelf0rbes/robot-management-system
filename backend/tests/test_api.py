import pytest
from fastapi.testclient import TestClient
from main import app
from unittest.mock import patch
import sqlite3
from robot_client import RobotConnectionError


@pytest.fixture(autouse=True)
def setup_test_db(monkeypatch):
    """Create test database with required tables before each test"""
    # Use an in-memory database for testing
    test_db_path = ':memory:'
    monkeypatch.setattr('audit_db.DB_PATH', test_db_path)  # Override DB_PATH

    conn = sqlite3.connect(test_db_path)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            user_role TEXT NOT NULL,
            action TEXT NOT NULL,
            details TEXT
        )
    ''')
    conn.commit()
    yield
    conn.close()  # Cleanup after the test


client = TestClient(app)


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@patch('main.log_event')
@patch('robot_client.RobotClient.get_status')
def test_status_success(mock_get_status, mock_log_event):
    mock_get_status.return_value = {"id": "r1", "position": {"x": 1, "y": 2}, "battery": 80}

    headers = {"Authorization": "Bearer valid_commander_token"}
    response = client.get("/api/status", headers=headers)

    assert response.status_code == 200
    assert response.json() == {"id": "r1", "position": {"x": 1, "y": 2}, "battery": 80}


@patch('main.log_event')
@patch('robot_client.RobotClient.get_status')
def test_status_unreachable(mock_get_status, mock_log_event):
    mock_get_status.side_effect = RobotConnectionError("Robot unreachable: timeout")

    headers = {"Authorization": "Bearer valid_commander_token"}
    response = client.get("/api/status", headers=headers)

    assert response.status_code == 200
    assert "error" in response.json()

    # Confirm the failure itself got written to the audit log
    mock_log_event.assert_called_once_with(
        user_role="Commander",
        action="status_unreachable",
        details="Robot unreachable: timeout"
    )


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


def test_move_out_of_bounds():
    headers = {"Authorization": "Bearer valid_commander_token"}
    response = client.post("/api/move", json={"x": 25, "y": 25}, headers=headers)

    # Expect a 400 Bad Request status code
    assert response.status_code == 400
    assert response.json()["detail"] == "Coordinates must be within the 20x20 grid"


@patch('main.log_event')
@patch('robot_client.RobotClient.get_map')
def test_move_blocked_by_obstacle(mock_get_map, mock_log_event):
    mock_get_map.return_value = {"obstacles": [{"x": 5, "y": 5}]}

    headers = {"Authorization": "Bearer valid_commander_token"}
    response = client.post("/api/move", json={"x": 5, "y": 5}, headers=headers)

    # assert response.status_code == 200
    # assert "error" in response.json()
    # assert "obstacle" in response.json()["error"].lower()

    # Expect a 400 Bad Request status code
    assert response.status_code == 400
    assert response.json()["detail"] == "Move blocked by obstacle"

    mock_log_event.assert_called_once_with(
        user_role="Commander",
        action="move_blocked",
        details="Attempted move to (5, 5) — obstacle present"
    )


@patch('main.log_event')
@patch('robot_client.RobotClient.get_map')
@patch('robot_client.RobotClient.move')
def test_move_connection_error(mock_move, mock_get_map, mock_log_event):
    mock_get_map.return_value = {"obstacles": []}
    mock_move.side_effect = RobotConnectionError("Failed to move robot to (3, 3): timeout")

    headers = {"Authorization": "Bearer valid_commander_token"}
    response = client.post("/api/move", json={"x": 3, "y": 3}, headers=headers)

    assert response.status_code == 200
    assert "error" in response.json()

    mock_log_event.assert_called_once_with(
        user_role="Commander",
        action="move_failed",
        details="Attempted move to (3, 3): Failed to move robot to (3, 3): timeout"
    )


@patch('main.log_event')
@patch('robot_client.RobotClient.get_map')
@patch('robot_client.RobotClient.move')
def test_admin_role_move(mock_move, mock_get_map, mock_log_event):
    # Mock the robot move to succeed
    mock_move.return_value = {"message": "Moving robot to (10, 10)"}
    # Mock the map to say there are no obstacles, so the move isn't blocked
    mock_get_map.return_value = {"obstacles": []}

    # Simulate a valid "Commander" role token
    admin_token = "valid_commander_token"
    headers = {"Authorization": f"Bearer {admin_token}"}

    # Attempting to move with a Commander role token
    response = client.post("/api/move", json={"x": 10, "y": 10}, headers=headers)

    # The API should allow this and return a 200 OK status
    assert response.status_code == 200
    assert response.json() == {"message": "Moving robot to (10, 10)"}

    # Verify that log_event was called
    mock_log_event.assert_called_once_with(
        user_role="Commander",
        action="move",
        details="Moved to (10, 10)"
    )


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


@patch('main.log_event')
@patch('robot_client.RobotClient.reset')
def test_reset_success(mock_reset, mock_log_event):
    mock_reset.return_value = {"message": "Robot reset"}

    headers = {"Authorization": "Bearer valid_commander_token"}
    response = client.post("/api/reset", headers=headers)

    assert response.status_code == 200
    assert response.json() == {"message": "Robot reset"}

    mock_log_event.assert_called_once_with(
        user_role="Commander",
        action="reset",
        details="Robot reset"
    )


def test_reset_viewer_forbidden():
    headers = {"Authorization": "Bearer valid_viewer_token"}
    response = client.post("/api/reset", headers=headers)

    assert response.status_code == 403


@patch('main.log_event')
@patch('robot_client.RobotClient.reset')
def test_reset_connection_error(mock_reset, mock_log_event):
    mock_reset.side_effect = RobotConnectionError("Reset failed after: 3 attempts: timeout")

    headers = {"Authorization": "Bearer valid_commander_token"}
    response = client.post("/api/reset", headers=headers)

    assert response.status_code == 200
    assert "error" in response.json()

    mock_log_event.assert_called_once_with(
        user_role="Commander",
        action="reset_failed",
        details="Reset failed after: 3 attempts: timeout"
    )


@patch('robot_client.RobotClient.get_map')
def test_map_success(mock_get_map):
    mock_get_map.return_value = {"obstacles": [{"x": 2, "y": 2}], "robot_position": {"x": 0, "y": 0}}

    headers = {"Authorization": "Bearer valid_commander_token"}
    response = client.get("/api/map", headers=headers)

    assert response.status_code == 200
    assert response.json()["obstacles"] == [{"x": 2, "y": 2}]


@patch('robot_client.RobotClient.get_map')
def test_map_connection_error(mock_get_map):
    mock_get_map.side_effect = RobotConnectionError("Failed to fetch map: timeout")

    headers = {"Authorization": "Bearer valid_commander_token"}
    response = client.get("/api/map", headers=headers)

    assert response.status_code == 200
    assert "error" in response.json()


def test_invalid_mission_type():
    response = client.post(
        "/api/mission_stats",
        json={"type": 99, "dist": 100, "batt": 50}
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid mission type"
