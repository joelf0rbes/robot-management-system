# Robot Management System - Ground Control Station
## Overview
This repository demonstrates my ability to apply advanced software engineering principles through designing and developing a web interface for a remote autonomous unit, as part of my Software Engineering module.

I was provided with a virtual robot simulation, distributed as a self-contained Docker container exposing a REST API, and built a full-stack application on top that acts as a Ground Control Station: authenticating users, issuing move/reset command and persisting a complete audit trail of every action taken.

Software engineering best practices are demonstrated throughout: containerisation with Docker, a CI/CD pipeline via GitHub Actions that lints and tests every change before merge, a disciplined feature-branch Git workflow, and a Trello board for task tracking.

- CI/CD: https://github.com/joelf0rbes/robot-management-system/actions
- Task Board: https://trello.com/b/KbHRd7wv/robot-management-system-ground-control-station

## Features
- Visual Dashboard - live robot telemetry, a rendered 2D map showing the robot's position, and controls to move and reset the robot.
- Role-Based Access Control - ardcoded token-based authentication distinguishing Commander (full control) from Viewer (read-only) permissions, enforced per-endpoint.
- Mission/Audit Logging - Every command is written to a SQLite database that persists across container restarts, so the system can be reviewed for accountability.
- Resilient error handling - the robot client retries with exponential backoff on transient network failures, and the dashboard shows a visual "reconnecting" indicator when the simulated connection is dropping or unstable.

## Tools & Technologies
| Category          | Technology                     |
| ----------------- | ------------------------------ |
| Backend           | Python, FastAPI, httpx         |
| Frontend          | HTML, CSS, vanilla JavaScript  |
| Persistence       | SQLite                         |
| Containerisation  | Docker, Docker Compose         |
| CI/CD             | GitHub Actions                 |
| Testing           | pytest, pytest-cov, flake8     |
| Tooling           | Visual Studio Code, Trello     |

## Dashboard Screenshot
<img width="452" height="228" alt="image" src="https://github.com/user-attachments/assets/6f783b3a-def7-4ce3-986b-df58f77749b9" />

## Getting Started
 
```bash
# Clone the repository
git clone https://github.com/joelf0rbes/robot-management-system.git
cd robot-management-system
 
# Build and start the full stack
docker compose up --build
 
# Open the dashboard
open http://localhost:8080
```
 
Default port is **8080** (override with `GCS_PORT` in a `.env` file). Interactive API docs are available at `http://localhost:8000/docs` while the backend is running.
 
### Running the tests
 
```bash
pytest tests --cov=main --cov-report=term-missing
```

