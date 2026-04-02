# Real-Time AI Proctoring System

A clean, practical AI proctoring dashboard built with Flask, OpenCV, and Socket.IO for real-time exam monitoring.

## Features

- OpenCV Haar Cascade based infractions:
  - Multiple faces detected
  - No face detected
- Intelligent buffer windows to reduce false positives from brief glitches.
- Flask-SocketIO real-time event pipeline.
- Dynamic trust-score with clear, consistent decay/recovery logic.
- Session lifecycle recording (start/end/final score).
- Exportable infraction reports (JSON/CSV).
- Timestamped infraction events in backend payloads and live UI alerts.
- Simple live status indicator:
  - Monitoring Active
  - No Face Detected
  - Multiple Faces Detected

## Tech Stack

- **Backend:** Python, Flask, Flask-SocketIO, SQLAlchemy
- **Computer Vision:** OpenCV (Haar Cascades)
- **Frontend:** HTML, CSS, Vanilla JavaScript

## Project Structure

```text
.
├── app.py
├── backend/
│   ├── app.py
│   ├── engine.py
│   └── models.py
├── frontend/
├── static/
│   ├── css/style.css
│   └── js/main.js
├── templates/
│   └── index.html
└── screenshots/
```

## Run Locally

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Start the server:

```bash
python app.py
```

3. Open:

```text
http://127.0.0.1:5000
```

## Screenshots

Add screenshots to this folder when running locally:

- `./screenshots/dashboard.png`
- `./screenshots/detection-action.png`
- `./screenshots/alert-example.png`
