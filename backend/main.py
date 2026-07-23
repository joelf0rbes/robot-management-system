"""
Ground Control Station — FastAPI application entry point.
=========================================================

This module is the heart of the backend.  FastAPI reads this file when the
server starts and uses the `app` object defined here to handle every incoming
HTTP request.

Key concepts demonstrated in this file
---------------------------------------
* **FastAPI application factory** — how to create and configure an `app`.
* **CORS middleware** — what Cross-Origin Resource Sharing is and why it's
  needed when a browser frontend talks to a separate backend server.
* **Environment variables** — the standard way to inject runtime configuration
  (URLs, log levels, secrets) without hard-coding values.
* **Structured logging** — using Python's built-in `logging` module rather
  than plain `print()` calls, which is the industry standard.
* **Async route handlers** — why `async def` matters for I/O-bound work like
  HTTP calls to a robot API.
* **Error handling** — catching specific exceptions and returning meaningful
  responses instead of letting the server crash.

Running the server locally
--------------------------
From the `backend/` directory:

    uvicorn main:app --host 0.0.0.0 --port 8000 --reload

Then visit http://localhost:8000/docs for the interactive API documentation
that FastAPI generates automatically from your code (no extra work required).
"""

from pydantic import BaseModel

import logging
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from legacy_stats import router as legacy_router

from audit_db import init_db, log_event

# 1. ADD THIS IMPORT NEAR THE TOP:
# This pulls the 'router' variable from the file you just created
from legacy_stats import router as legacy_stats_router

from robot_client import robot, RobotConnectionError

# ── Configuration from environment variables ───────────────────────────────
# os.getenv(key, default) reads a value from the process environment.
# If the variable is not set, the second argument is used as a fallback.
#
# Why environment variables instead of hard-coded strings?
#   • Different environments (dev / staging / production) can use different
#     values without changing source code.
#   • Secrets (API keys, passwords) are never committed to version control.
#   • The values can be overridden in docker-compose.yml or a .env file
#     without touching this file.
ROBOT_API_URL = os.getenv("ROBOT_API_URL", "http://localhost:5000")
LOG_LEVEL = os.getenv("LOG_LEVEL", "info")

# ── Logging setup ──────────────────────────────────────────────────────────
# basicConfig() configures the root logger once at startup.
# LOG_LEVEL.upper() converts e.g. "info" → "INFO" to match the constants
# expected by the logging module (logging.INFO, logging.DEBUG, etc.).
#
# Use `logger.info(...)`, `logger.warning(...)`, `logger.error(...)` etc.
# throughout your code instead of print().  Benefits:
#   • Timestamps, severity levels, and module names are added automatically.
#   • Output can be redirected to files or log aggregators without code changes.
#   • Verbosity is controlled at runtime via LOG_LEVEL, not by editing code.
logging.basicConfig(level=LOG_LEVEL.upper())
logger = logging.getLogger(__name__)
# __name__ is the module's fully-qualified name (e.g. "main").
# Using __name__ means log messages identify which module produced them.


# ── Application factory ────────────────────────────────────────────────────
# FastAPI() creates the ASGI application object.  Everything—routes,
# middleware, startup hooks—is registered on this object.
#
# The metadata arguments (title, description, version) appear in:
#   • The auto-generated /docs (Swagger UI) page.
#   • The /openapi.json schema that clients can use to generate SDK code.
app = FastAPI(
    title="Ground Control Station",
    description="CMP9134 — Robot Management System scaffold",
    version="0.1.0",
)


@app.on_event("startup")
def startup_event():
    init_db()


app.include_router(legacy_router)

# ── CORS middleware ────────────────────────────────────────────────────────
# Browsers enforce the Same-Origin Policy: a web page served from one origin
# (e.g. http://localhost:3000) is NOT allowed to make fetch() requests to a
# different origin (e.g. http://localhost:8000) unless that second origin
# explicitly opts in via CORS headers.
#
# CORSMiddleware adds the necessary HTTP response headers so the browser
# permits the cross-origin request.
#
# allow_origins=["*"]
#   Permit requests from ANY origin.  Fine for development or a controlled
#   lab network, but in production you should list specific allowed origins
#   (e.g. ["https://yourapp.example.com"]) to prevent abuse.
#
# allow_credentials=True
#   Allow cookies and HTTP authentication headers to be sent cross-origin.
#   Note: this cannot be combined with allow_origins=["*"] in a real
#   production deployment — the browser will reject it.
#
# allow_methods=["*"], allow_headers=["*"]
#   Don't restrict which HTTP verbs or request headers are allowed.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 2. ADD THIS LINE ANYWHERE AFTER 'app = FastAPI(...)'
# This physically attaches the bad code to your live server
app.include_router(legacy_stats_router)


# ── Health check ───────────────────────────────────────────────────────────
# A health check endpoint is a simple route that returns 200 OK when the
# server is running correctly.  It is called by:
#   • Docker — via the HEALTHCHECK instruction in the Dockerfile, which marks
#     the container "healthy" once this endpoint responds successfully.
#   • The CI pipeline — the compose-test job polls this URL before running
#     further tests (see .github/workflows/ci.yml).
#   • Load balancers — to decide whether to route traffic to this instance.
#
# include_in_schema=False hides this internal route from the /docs page
# because it is infrastructure plumbing, not part of the public API.
#
# Note: this is a plain `def` (synchronous), not `async def`.  That is fine
# here because the function does no I/O — it just returns a dict immediately.
# FastAPI handles both sync and async handlers correctly.
@app.get("/health", include_in_schema=False)
def health():
    return {"status": "ok"}


# ── Robot status proxy ─────────────────────────────────────────────────────
# TODO: add authentication, RBAC, and mission logging around these endpoints.
#
# This route is `async def` because it calls `await robot.get_status()`,
# which performs a network request to the robot simulator.
#
# Why async matters for network I/O
# ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# FastAPI uses an async event loop (from the `asyncio` standard library).
# When an async handler reaches an `await`, it *suspends itself* and lets the
# event loop handle other incoming requests, rather than blocking the whole
# process.  This means one Python process can serve many concurrent requests
# without needing a thread per request — crucial for a real-time robotics
# dashboard where many clients may be connected simultaneously.
#
# Error handling pattern
# ~~~~~~~~~~~~~~~~~~~~~~
# We catch `RobotConnectionError` specifically — not bare `Exception`.
# Catching only the errors we expect means unexpected bugs (e.g. a TypeError
# from bad data) still propagate and cause a proper 500 response, rather than
# being silently swallowed by an overly broad except clause.
#
# Returning {"error": str(exc)} gives the frontend a machine-readable message
# instead of letting FastAPI produce an unhelpful 500 HTML page.

# Hardcoded tokens for RBAC
USER_TOKENS = {
    "valid_commander_token": "Commander",
    "valid_viewer_token": "Viewer",
}


# OAuth2 scheme for extracting the token
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


def get_current_user_role(token: str = Depends(oauth2_scheme)) -> str:
    """Validate the token and return the user's role."""
    if token not in USER_TOKENS:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return USER_TOKENS[token]


@app.get("/api/status")
async def get_status(role: str = Depends(get_current_user_role)):
    """Return the current robot status (position, battery level, state).

    Proxies the request to the Virtual Robot API via ``robot_client.RobotClient``.
    Returns the robot's JSON payload directly, or an error dict if the robot
    simulator is unreachable.
    """
    try:
        return await robot.get_status()
    except RobotConnectionError as e:
        # Log the error server-side at WARNING level so it appears in the
        # server logs without spamming at ERROR level for expected downtime.
        # logger.warning("Could not reach robot API: %s", exc)
        # return {"error": str(exc)}
        log_event(user_role="Commander", action="status_unreachable", details=str(e))
        return {"error": str(e)}


# ── TODO: add your routes below ────────────────────────────────────────────
# Use the skeletons below as starting points.  Each route should:
#   1. Validate inputs — FastAPI does this automatically when you add type
#      hints to the function parameters (e.g. `x: int`).
#   2. Call the appropriate RobotClient method from robot_client.py.
#   3. Handle RobotConnectionError (and any other expected errors) gracefully.
#   4. Return a meaningful JSON response.
#
# @app.post("/api/move")
# async def move(x: int, y: int):
#     """Send the robot to position (x, y)."""
#     try:
#         return await robot.move(x, y)
#     except RobotConnectionError as exc:
#         logger.warning("Move command failed: %s", exc)
#         return {"error": str(exc)}
#
# @app.websocket("/ws/telemetry")
# async def ws_telemetry(websocket: WebSocket):
#     """Stream live sensor data to a connected browser client.
#
#     WebSockets maintain a persistent two-way connection, making them ideal
#     for low-latency telemetry feeds (position, battery, sensor readings).
#     Unlike HTTP, you don't need to poll — the server pushes updates.
#     """
#     await websocket.accept()
#     try:
#         while True:
#             data = await robot.get_status()
#             await websocket.send_json(data)
#             await asyncio.sleep(0.5)   # push an update every 500 ms
#     except WebSocketDisconnect:
#         logger.info("Telemetry client disconnected")

# Move Endpoint

class MovePayload(BaseModel):
    x: int
    y: int


async def validate_coordinates(x: int, y: int) -> None:
    """Validate that the coordinates are within the 20x20 grid."""
    if x < 0 or x > 20 or y < 0 or y > 20:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Coordinates must be within the 20x20 grid",
        )


async def check_obstacles(x: int, y: int, map_data: dict, role: str) -> None:
    """Check if the target coordinates are blocked by obstacles."""
    if {"x": x, "y": y} in map_data["obstacles"]:
        log_event(
            user_role=role,
            action="move_blocked",
            details=f"Attempted move to ({x}, {y}) — obstacle present",
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Move blocked by obstacle",
        )


@app.post("/api/move")
async def move(
    payload: MovePayload,
    role: str = Depends(get_current_user_role),
):
    """Send the robot to position (x, y)."""

    # Ensure only the Commander can move the robot
    if role != "Commander":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the Commander can move the robot",
        )

    # Validate coordinates
    await validate_coordinates(payload.x, payload.y)

    try:
        # Fetch the map to check for obstacles
        map_data = await robot.get_map()
        await check_obstacles(payload.x, payload.y, map_data, role)

        # Simulate a successful move
        result = await robot.move(payload.x, payload.y)
        log_event(user_role=role, action="move", details=f"Moved to ({payload.x}, {payload.y})")
        return result
    except RobotConnectionError as e:
        log_event(
            user_role="Commander",
            action="move_failed",
            details=f"Attempted move to ({payload.x}, {payload.y}): {str(e)}",
        )
        return {"error": str(e)}


# Reset Endpoint
@app.post("/api/reset")
async def reset(role: str = Depends(get_current_user_role)):
    """Reset the robot."""

    # Only the Commander can reset the robot
    if role != "Commander":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the Commander can reset the robot",
        )

    try:
        result = await robot.reset()
        log_event(user_role=role, action="reset", details="Robot reset")
        return result
    except RobotConnectionError as e:
        # logger.warning("Reset failed: %s", exc)
        # return {"error": str(exc)}
        log_event(user_role="Commander", action="reset_failed", details=str(e))
        return {"error": str(e)}


# Map Endpoint
@app.get("/api/map")
async def get_map(role: str = Depends(get_current_user_role)):
    """Return the 20x20 grid map (obstacles, robot position, etc.)."""
    try:
        # return await robot.get_map()
        map_data = await robot.get_map()
        logger.debug(f"Map data: {map_data}")
        return map_data
    except RobotConnectionError as exc:
        logger.warning("Could not fetch map: %s", exc)
        return {"error": str(exc)}
