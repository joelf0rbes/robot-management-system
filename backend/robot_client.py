"""
Robot API client scaffold.

Provides a small async wrapper around the Virtual Robot REST API.
Students should extend this with retry logic, error handling, and
any additional endpoints exposed by the robot simulator.
"""

from __future__ import annotations

import logging
import os
from typing import Any

import httpx

import asyncio

ROBOT_API_URL = os.getenv("ROBOT_API_URL", "http://localhost:5000")

logger = logging.getLogger(__name__)


class RobotConnectionError(Exception):
    """Raised when a request to the robot API fails."""


class RobotClient:
    """Minimal async HTTP client for the Virtual Robot API."""

    def __init__(self, base_url: str = ROBOT_API_URL) -> None:
        self._base = base_url.rstrip("/")

    async def get_status(self) -> dict[str, Any]:
        """Fetch current robot status (position, battery, state)."""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{self._base}/api/status", timeout=5.0)
                response.raise_for_status()
                return response.json()
        except Exception as exc:
            raise RobotConnectionError(f"Robot unreachable: {exc}") from exc

# Move Endpoint
    async def move(self, x: int, y: int) -> dict[str, Any]:
        """Send a move command to the robot."""
        # raise NotImplementedError("Move command not implemented yet")  # TODO: implement this method
        max_retries = 3
        delay = 1  # Initial delay in seconds

        for attempt in range(max_retries):
            try:
                async with httpx.AsyncClient() as client:
                    payload = {"x": x, "y": y}
                    logger.debug(f"Sending move payload: {payload}")
                    response = await client.post(
                        f"{self._base}/api/move", json=payload, timeout=5.0
                    )
                    response.raise_for_status()
                    # return response.json()

                    # Fetch the updated map to verify the robot's position
                    updated_map = await self.get_map()
                    if updated_map["robot"] == {"x": x, "y": y}:
                        logger.debug(f"Robot successfully moved to ({x}, {y})")
                        return {"message": f"Moved to ({x}, {y})"}
                    else:
                        raise RobotConnectionError(
                            f"Robot did not move to the expected position ({x}, {y})"
                        )
            except Exception as exc:
                logger.warning(f"Move attempt {attempt + 1} failed: {exc}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(delay)
                    delay *= 2  # Exponential backoff
                else:
                    raise RobotConnectionError(
                        f"Failed to move robot to ({x}, {y}): {exc}"
                    ) from exc

# Reset Endpoint
    async def reset(self) -> dict[str, Any]:
        """Reset the robot simulation."""
        # raise NotImplementedError("Reset command not implemented yet")  # TODO: implement this method
        max_retries = 3
        delay = 1  # Initial delay in seconds

        for attempt in range(max_retries):
            try:
                async with httpx.AsyncClient() as client:
                    logger.debug(f"Sending reset request, attempt {attempt + 1}")
                    response = await client.post(
                        f"{self._base}/api/reset",
                        timeout=5.0,
                    )
                    response.raise_for_status()
                    return response.json()
            except Exception as exc:
                logger.warning(f"Reset attempt {attempt + 1} failed: {exc}")
                if attempt < max_retries - 1:
                    await asyncio.sleep(delay)
                    delay *= 2  # Exponential backoff
                else:
                    raise RobotConnectionError(
                        f"Reset failed after: {max_retries} attempts: {exc}"
                    ) from exc

    # TODO: add get_map(), get_sensors(), etc. as needed

# Map Endpoint
    async def get_map(self) -> dict[str, Any]:
        """Fetch the 20x20 grid map from the robot API.
        Expected to return a JSON payload describing the grid (e.g. obstacles,
        the robot's current cell, and any points of interest) so the frontend
        can render a 20x20 map view.
        """
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(f"{self._base}/api/map", timeout=5.0)
                response.raise_for_status()
                return response.json()
        except Exception as exc:
            raise RobotConnectionError(f"Failed to fetch map: {exc}") from exc


# Module-level singleton used by main.py
robot = RobotClient()
