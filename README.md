# AI Proctoring System

A robust, real-time AI-based proctoring solution designed to monitor exam integrity using computer vision.

## Features

-   **Real-time Face Detection**: Monitors the candidate's presence and visibility with OpenCV Haar Cascades.
-   **Infraction Detection**: Automatically flags suspicious behavior such as:
    -   Multiple faces detected.
    -   No face detected (candidate left the screen).
    -   Prolonged eyes-closed state.
    -   Voice/noise events captured from the client device.
-   **Stabilized Monitoring**: Intelligent buffers prevent false alarms from momentary glitches, camera flicker, and variable lighting.
-   **Dynamic Trust Score**: A live trust metric that decays per infraction type and slowly recovers during compliant behavior.
-   **Real-time Event Logging**: Flask-SocketIO powered event stream plus persistent infraction records in SQLite.
-   **Session Recording**: Every connected proctoring session is recorded with start/end times, running score, and infraction timeline.
-   **Exportable Audit Reports**: Download infractions as CSV for post-exam audit and review workflows.
-   **Premium UI**: A modern, glassmorphism-inspired interface with dark mode and smooth animations.

## Tech Stack

-   **Backend**: Python, Flask, Flask-SocketIO, SQLAlchemy
-   **Computer Vision**: OpenCV (Haar Cascades for efficiency)
-   **Frontend**: HTML5, CSS3 (Glassmorphism), JavaScript

## Setup & Installation

1.  **Clone the repository**:
    ```bash
    git clone https://github.com/yourusername/ai-proctoring-system.git
    cd ai-proctoring-system
    ```

2.  **Install dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

3.  **Run the application**:
    ```bash
    python app.py
    ```

4.  **Access the dashboard**:
    Open your browser and navigate to `http://127.0.0.1:5000`.

## API Endpoints

-   `GET /api/session/<session_id>`: Returns session metadata and full infraction timeline.
-   `GET /api/session/<session_id>/report?format=json|csv`: Returns exportable JSON (default) or downloads a CSV report.

## Configuration

-   **Detection Sensitivity**: Adjustable via `engine.py` (`ProctorEngine` class).
-   **Buffer Thresholds**: Infraction persistence thresholds are tunable in `engine.py`.
-   **Score Weights**: Trust score penalties can be tuned in `app.py` (`SCORE_RULES`).

## License

MIT License.
