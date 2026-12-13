# SeatPulse

### Real-Time AI-Powered Restaurant Table Intelligence System

SeatPulse is a computer-vision-based restaurant floor monitoring system that analyzes dining room CCTV footage in real time to track table occupancy, seated guest counts, individual seat availability, session durations, and pose-based table cleaning activity via an interactive web dashboard.

- **Technology Stack**: Python, OpenCV, Ultralytics YOLOv11 (`yolo11s.pt` & `yolo11s-pose.pt`), PyTorch, FastAPI, Uvicorn, SQLite, HTML, Tailwind CSS, Vanilla JavaScript
- **Repository**: [https://github.com/MuhammadNihalImran/SeatPulse](https://github.com/MuhammadNihalImran/SeatPulse)
- **Active Branch**: `restart-v2`

---

## Table of Contents

- [Project Overview](#project-overview)
- [Key Features](#key-features)
- [System Architecture](#system-architecture)
- [AI Processing Pipeline](#ai-processing-pipeline)
- [Table Cleaning Detection](#table-cleaning-detection)
- [Technology Stack](#technology-stack)
- [Repository Structure](#repository-structure)
- [Installation and Setup](#installation-and-setup)
- [Dashboard and API](#dashboard-and-api)
- [Database](#database)
- [Privacy and Limitations](#privacy-and-limitations)
- [Project Status](#project-status)
- [Future Improvements](#future-improvements)
- [Author](#author)

---

## Project Overview

In busy restaurants, floor staff and managers typically rely on manual visual checks to know which tables are free, how many seats are occupied, how long guests have been seated, and whether a table has been wiped after turnover. Manual monitoring is error-prone during peak hours and provides no structured historical data for capacity planning.

SeatPulse addresses this by running an automated YOLOv11 object and human-pose detection pipeline over dining room CCTV video:
- Separates **seated guests** from **standing staff or passersby** so waiters are not miscounted as customers.
- Stabilizes table occupancy and guest counts across brief occlusions using temporal hysteresis.
- Detects **active table-wiping gestures** over empty tabletops using wrist-to-tabletop geometry and motion patterns.
- Streams annotated live video and structured JSON telemetry to a **Modern Light** web dashboard backed by an embedded SQLite database for historical analytics.

---

## Key Features

### Implemented in Production Dashboard (`phase_3/full_dashboard.py`)

- **Person & Pose Detection**: Uses `yolo11s.pt` (COCO person class) alongside `yolo11s-pose.pt` (17 human keypoints) to locate people in each video frame.
- **Standing vs. Seated Classification**: Filters out standing staff and walking customers using shoulder, hip, and knee keypoint geometry (`utils/standing_filter.py`).
- **Duplicate Box Removal**: Suppresses overlapping detections for the same person using intersection-over-minimum-area filtering (`utils/duplicates.py`).
- **Table Polygon & Tabletop Matching**: Associates seated guests with calibrated dining zones in `tables.json` and renders/analyzes tabletop surfaces in `table_tops.json`.
- **Temporal Smoothing & Hysteresis**: Debounces occupied/free transitions and applies asymmetric guest-count locking (`utils/locked_count.py`) so brief occlusions do not cause count flickering.
- **Radial Seat Assignment**: Estimates which individual seats around each table (`Right`, `Bottom`, `Left`, `Top`) are occupied and smooths seat states across frames (`utils/seats.py`).
- **Pose-Based Table Cleaning Detection**: Tracks active table-wiping gestures on free tables (`utils/cleaning.py`) and visualizes `Cleaning` status and `Cleaned: Xs` timers on both the video feed and floor plan cards.
- **Live Floor Dashboard**: Real-time MJPEG stream, 5 live KPI cards, and interactive 6-table floor plan (`phase_3/web/dashboard/index.html`, `app.js`).
- **Historical Analytics**: Periodic occupancy `snapshots` (every 5 seconds) and completed `visits` logged to SQLite (`restaurant.db`) and displayed via SVG trend charts and tables.
- **Runtime Settings Panel**: Dynamically adjusts detection confidence, timing hysteresis, JPEG stream quality, video source, and video overlays without restarting the server.

### Experimental / Standalone Scripts (`phase_1/`, `phase_2/`, `utils/`)

- **Progressive Learning & Calibration Scripts**: Standalone OpenCV scripts in `phase_1/` and `phase_2/` (including `phase_2/08_waiter_cleaning.py`), plus interactive desktop calibration utilities (`utils/select_table_points.py`, `utils/select_table_tops.py`).
- **Offline Preview Mode (Frontend)**: When the backend is unreachable, `phase_3/web/dashboard/app.js` renders sample telemetry (`SAMPLE_STATS` / `SAMPLE_HISTORY`) for UI previewing.

---

## System Architecture

SeatPulse is organized into four layers:

1. **AI / Computer Vision Layer (`utils/`)**: Reads video frames via OpenCV, executes `yolo11s.pt` and `yolo11s-pose.pt`, filters standing individuals and duplicates, assigns seated guests to calibrated polygons and radial seat slots, and evaluates table-wiping gestures.
2. **Backend / API Layer (`phase_3/full_dashboard.py`)**: Runs the vision pipeline continuously in a background daemon thread, encodes annotated frames into an MJPEG stream, tracks active table sessions, and exposes FastAPI REST endpoints via Uvicorn.
3. **Database Layer (`utils/database.py`, `restaurant.db`)**: Persists periodic floor occupancy `snapshots` and completed table `visits` in SQLite and computes per-table aggregated statistics.
4. **Frontend / Dashboard Layer (`phase_3/web/dashboard/`)**: Single-page application built with HTML, Tailwind CSS (CDN), and Vanilla JavaScript providing **Live Floor**, **History**, and **Settings** views.

```mermaid
flowchart LR
    CCTV["CCTV Video Source (MP4 / AVI / MOV)"] --> OpenCV["OpenCV VideoCapture"]
    OpenCV --> Pipeline["AI Pipeline (utils/pipeline.py)\nYOLO11s + YOLO11s-Pose\nStanding Filter & Cleaning Tracker"]
    Pipeline --> Analysis["Table, Seat & Hysteresis State\n(tables.json & table_tops.json)"]
    Analysis --> Backend["FastAPI Server\n(phase_3/full_dashboard.py)"]
    Backend -->|MJPEG /video & JSON /stats| Dashboard["Web Dashboard\n(Live Floor, History, Settings)"]
    Backend -->|Snapshots & Visits| SQLite[("SQLite DB\nrestaurant.db")]
    SQLite -->|/history & /visits| Backend
```

---

## AI Processing Pipeline

Inside `run_pipeline()` (`utils/pipeline.py`), each video frame passes through the following stages:

1. **Video Frame Acquisition**: OpenCV (`cv2.VideoCapture`) reads frames sequentially from the configured video source, using the video FPS (with a `30.0` FPS fallback if invalid) to convert second-based settings into frame counts.
2. **Person Detection**: `models/yolo11s.pt` detects COCO class `0` (`person`) objects above `settings["confidence"]` (default `0.2`).
3. **Pose Estimation**: `models/yolo11s-pose.pt` extracts 17 human body keypoints above `settings["pose_confidence"]` (default `0.3`).
4. **Standing / Seated Filtering**: `remove_standing()` (`utils/standing_filter.py`) identifies standing persons when knee confidence meets `KNEE_CONFIDENCE` (`0.5`) and `thigh > 0.4 * torso` (computed from shoulder, hip, and knee vertical positions), removing overlapping person boxes (`shared_area >= 0.5`).
5. **Duplicate Detection Removal**: `remove_duplicates()` (`utils/duplicates.py`) sorts boxes by confidence descending and drops boxes with `overlap >= 0.7` relative to an already-kept box.
6. **Table Polygon Matching**: Each seated person's bounding-box center is tested against calibrated table regions (`tables.json`) using `cv2.pointPolygonTest()` (`utils/tables.py`).
7. **Occupancy & Guest-Count Smoothing**:
   - Tables transition to **Occupied** after `occupy_seconds` (`1s`) of continuous presence and back to **Free** after `free_seconds` (`1s`) of vacancy.
   - `update_locked_count()` (`utils/locked_count.py`) increases the locked guest count using the statistical mode over `up_seconds` (`2s`) and lowers it only when the maximum observed count across `down_seconds` (`10s`) drops below the current locked count.
8. **Seat Assignment**: `find_seats()` computes radial angles (`atan2`) from each tabletop centroid (`table_tops.json`) to seated guests (`0` to `seats_per_table - 1`), and `steady_seats()` accumulates/decays per-seat scores to prevent seat indicator flicker (`utils/seats.py`).
9. **Table Cleaning Detection**: On free tables, `TableCleaningTracker.update()` (`utils/cleaning.py`) evaluates standing poses for active tabletop wiping gestures and increments `cleaning_seconds` when detected; cleaning timers reset to `0` when new guests occupy the table.
10. **Dashboard Updates & Historical Storage**: `process_video()` (`phase_3/full_dashboard.py`) encodes the annotated frame (`draw_tables`, `draw_labels`) into JPEG bytes for `/video`, updates the latest telemetry state for `/stats`, logs a `snapshots` row every `5` seconds, and writes a `visits` row whenever an occupied table becomes free.

---

## Table Cleaning Detection

Because standard COCO-pretrained YOLO models do not include a `"cleaning cloth"` or `"rag"` object class, SeatPulse implements **pose-based and motion-based cleaning detection** in `utils/cleaning.py` (`extract_standing_poses` and `TableCleaningTracker`).

Instead of marking a table as being cleaned whenever any person stands near it or walks past, `TableCleaningTracker` requires all of the following conditions over a `1.2`-second sliding window (with at least `0.6` seconds of matching samples):

1. **Free Table Zone**: The table must currently be free (`is_occupied == False`), and the standing person's bounding-box center must lie inside the table's detection polygon (`tables.json`).
2. **Wrist Over Tabletop**: At least one wrist keypoint (`LEFT_WRIST` index `9` or `RIGHT_WRIST` index `10`, confidence `>= 0.35`) must fall within `table_tops[name]` (`table_tops.json`) or within a `10.0 px` boundary margin (`TABLETOP_MARGIN_PX`).
3. **Leaning or Reaching Posture**: The person must either lean toward the table (`lean_ratio >= 0.35`, horizontal shoulder-to-hip offset normalized by torso height) or extend a hand at least `12.0 px` inside the tabletop polygon (`DEEP_TABLETOP_PX`).
4. **Stationary Stance + Active Hand Motion (False-Positive Reduction)**:
   - Body hip midpoint drift across the window must stay `<= 55.0 px` (`MAX_HIP_DRIFT_PX`) so passersby and arriving guests walking past tables are ignored.
   - Cumulative wrist travel relative to the person's hips must be `>= 25.0 px` (`MIN_WRIST_TRAVEL_PX`) to confirm active sweeping/wiping motion rather than standing still.
5. **Tracking & Visualization**:
   - Counting stops immediately (`is_cleaning = False`) when the hand leaves the tabletop, while cumulative `cleaning_seconds` remains visible (`Cleaned: Xs` on the video overlay and floor plan card, plus amber **Cleaning** highlight while active) until new guests occupy the table and reset it to `0`.

---

## Technology Stack

| Layer | Technologies Used | Verified Source |
|---|---|---|
| **Language** | Python `3.12+` | Local runtime (`Python 3.12.10`) |
| **Computer Vision & AI** | `ultralytics>=8.3.0` (YOLOv11), `opencv-python>=4.9.0`, `numpy>=1.26.0`, PyTorch | `requirements.txt`, `utils/pipeline.py` |
| **Backend Web & API** | `fastapi>=0.110.0`, `uvicorn>=0.28.0` | `requirements.txt`, `phase_3/full_dashboard.py` |
| **Database** | SQLite 3 (`sqlite3` Python standard library) | `utils/database.py` |
| **Frontend UI** | HTML5, Tailwind CSS (CDN), Vanilla JavaScript (ES6), Material Symbols Outlined | `phase_3/web/dashboard/index.html`, `app.js` |

---

## Repository Structure

```text
Restaurant-Analysis/
├── docs/
│   └── PRD.md                        # Product Requirements Document for TablePulse v1.0
├── models/                           # Local YOLO11 .pt weights (excluded from Git via .gitignore)
├── videos/                           # Local CCTV video files (excluded from Git via .gitignore)
├── phase_1/                          # Progressive YOLO basics & capacity scripts (01..04)
├── phase_2/                          # Progressive occupancy, pose filter & timer scripts (01..08)
│   └── 08_waiter_cleaning.py         # Standalone OpenCV waiter cleaning demo script
├── phase_3/
│   ├── 01_video_in_browser.py        # Step 1: MJPEG streaming server
│   ├── 02_live_numbers.py            # Step 2: /stats live telemetry endpoint
│   ├── 03_database.py                # Step 3: SQLite persistence + history endpoints
│   ├── full_dashboard.py             # Main FastAPI + Uvicorn dashboard server entry point
│   └── web/
│       ├── dashboard/
│       │   ├── index.html            # Unified SPA dashboard (Live Floor, History, Settings)
│       │   ├── app.js                # Frontend telemetry polling, SVG charts & settings client
│       │   ├── style.css             # Legacy stylesheet (not linked by current Tailwind index.html)
│       │   ├── live-floor/           # Hash redirect wrapper -> /dashboard/#live
│       │   ├── history/              # Hash redirect wrapper -> /dashboard/#history
│       │   └── settings/             # Hash redirect wrapper -> /dashboard/#settings
│       └── step_1..step_3/           # Earlier phase frontend snapshots
├── utils/
│   ├── cleaning.py                   # Extract standing poses & TableCleaningTracker
│   ├── database.py                   # SQLite schema initialization, inserts & queries
│   ├── duplicates.py                 # Overlapping person box suppression
│   ├── locked_count.py               # Asymmetric guest-count hysteresis
│   ├── pipeline.py                   # Core run_pipeline() video & AI generator
│   ├── seats.py                      # Radial seat angle mapping & smoothing
│   ├── select_table_points.py        # Interactive OpenCV calibration tool -> tables.json
│   ├── select_table_tops.py          # Interactive OpenCV calibration tool -> table_tops.json
│   ├── standing_filter.py            # Pose-based standing vs. seated classifier
│   └── tables.py                     # Point-in-polygon matching & tabletop overlay drawing
├── tables.json                       # Calibrated outer table detection polygons (6 tables)
├── table_tops.json                   # Calibrated tabletop surface polygons (6 tables)
├── requirements.txt                  # Core Python package dependencies
└── README.md                         # Project documentation
```

---

## Installation and Setup

### Prerequisites
- Windows (tested on Python `3.12.10`)
- Git
- Internet access for downloading Python packages (and loading Tailwind CSS / Google Fonts CDN assets in the browser)

### Step-by-Step Setup (Windows PowerShell)

1. **Clone the repository and checkout `restart-v2`**:
   ```powershell
   git clone https://github.com/MuhammadNihalImran/SeatPulse.git
   cd SeatPulse
   git checkout restart-v2
   ```

2. **Create and activate a Python virtual environment**:
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

3. **Install dependencies**:
   ```powershell
   pip install -r requirements.txt
   ```

4. **Environment variables**:
   - No `.env` file or custom environment variables are required by the current codebase on `restart-v2`.

5. **Verify required AI model weights and CCTV video**:
   Because `.pt` model weights and `.mp4`/`.avi`/`.mov` videos are excluded by `.gitignore`, ensure the following files exist before running the server:
   - Required by `utils/pipeline.py` (used by `phase_3/full_dashboard.py`):
     - `models/yolo11s.pt`
     - `models/yolo11s-pose.pt`
   - Default video configured in `phase_3/full_dashboard.py`:
     - `videos/Cctv-Resturant-Demo.mp4`
   - *(Optional calibration)*: Table coordinates are already provided in `tables.json` and `table_tops.json`. To recalibrate for a different camera view, run `python utils/select_table_points.py` and `python utils/select_table_tops.py`.
   - *(Note on missing files)*: If `models/yolo11s.pt` or `models/yolo11s-pose.pt` is missing locally, Ultralytics may attempt to download standard weights or fail if offline/restricted; if `videos/Cctv-Resturant-Demo.mp4` is missing, `run_pipeline()` raises `RuntimeError("Could not open video file...")`.

6. **Run the FastAPI dashboard server**:
   ```powershell
   python phase_3/full_dashboard.py
   ```

7. **Open the dashboard in your browser**:
   - Local URL: `http://localhost:8000`
   - Network URL (printed in terminal on startup): `http://<your-local-ip>:8000`

---

## Dashboard and API

### Web Dashboard Views (`phase_3/web/dashboard/index.html`)

1. **Live Floor (`#live`)**:
   - Displays 5 live KPI cards: **Occupied Tables**, **Total Guests**, **Seating Utilization**, **Processing FPS**, and **Uptime**.
   - Renders the 6-table schematic **Restaurant Floor Plan** with square/round shapes, 4-chair occupancy indicators, **Free** (green) / **Cleaning** (amber) / **Occupied** (red) badges, seated/free timers, and `Cleaned: Xs` badges.
   - Embeds the live MJPEG **CCTV Stream** (`/video`).
2. **History (`#history`)**:
   - Time-range selector (`5 min`, `1 hour`, `24 hours`, `All`), **Total Visits** and **Total Snapshots** KPIs, two inline SVG trend charts (**Occupied Tables Trend**, **Guest Count Trend**), **Table Performance Summary**, and **Recent Visits** table.
3. **Settings (`#settings`)**:
   - Runtime configuration for `confidence`, `pose_confidence`, `occupy_seconds`, `free_seconds`, `up_seconds`, `down_seconds`, `stream_quality`, `video_source`, and `draw_tables` / `draw_labels` overlays.

### Verified Backend API Endpoints (`phase_3/full_dashboard.py`)

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/` | Serves `phase_3/web/dashboard/index.html` with `Cache-Control: no-store`. |
| `GET` | `/video` | Streams live annotated JPEG frames as `multipart/x-mixed-replace`. |
| `GET` | `/stats` | Returns `{"ready": False}` before frame 1, or live table states, seat flags, cleaning seconds, FPS, uptime, and settings. |
| `GET` | `/history?minutes=5` | Returns `snapshots`, `tables_stats` (aggregated visits/avg/longest/guests), `recent_visits` (limit 25), and `counts`. |
| `GET` | `/visits` | Returns the latest `50` completed visits from SQLite. |
| `GET` | `/settings` | Returns current runtime settings and `.mp4`/`.avi`/`.mov` files found in `videos/`. |
| `POST` | `/settings` | Updates in-memory `current_settings` and triggers video pipeline restart if `video_source` changes. |
| `Mount` | `/dashboard` | Serves static dashboard assets (`app.js`, etc.) from `phase_3/web/dashboard`. |

---

## Database

Historical data is stored locally in SQLite (`restaurant.db`) and managed via `utils/database.py`. The schema is initialized automatically via `init_db()` and contains two tables:

| Table | Columns | Purpose |
|---|---|---|
| `snapshots` | `id` (PK), `timestamp` (`DATETIME`), `occupied_tables` (`INTEGER`), `guests` (`INTEGER`) | Stores periodic floor occupancy counts every `5` seconds (`SNAPSHOT_INTERVAL = 5`) to render History trend charts. |
| `visits` | `id` (PK), `table_name` (`TEXT`), `started` (`TEXT`), `ended` (`TEXT`), `seconds` (`INTEGER`), `guests` (`INTEGER`) | Records a completed visit whenever an occupied table transitions back to free, powering per-table averages and the Recent Visits table. |

---

## Privacy and Limitations

### Privacy Behavior
- All video decoding, YOLO inference, and SQLite logging run locally on the host machine.
- No facial recognition is performed, and raw customer video footage is not written to the database; only numeric occupancy counts and anonymized table visit durations are stored in `restaurant.db`.
- No authentication layer is currently enforced on the backend APIs; deployment on untrusted networks is not recommended without adding access control.

### Technical Limitations
- **Camera Angle, Occlusion & Lighting**: Heavy crowding, overlapping diners, poor lighting, or extreme camera angles can cause missed detections, standing/seated misclassifications, or inaccurate wrist keypoint positions.
- **False Positives / False Negatives**: AI confidence thresholds and geometric rules can still produce occasional false positives or missed events.
- **Pose-Based Cleaning Heuristic**: Because COCO YOLO models do not detect cleaning cloths or sprays directly, cleaning detection infers wiping purely from wrist-over-tabletop geometry, body lean/reach, low body drift, and hand motion.
- **Calibration Dependence**: Table detection accuracy depends directly on accurate manual polygon calibration in `tables.json` and `table_tops.json` matching the camera resolution (`1280×720` in the included demo setup).
- **Known Implementation Constraints on `restart-v2`**:
  - Runtime settings are stored in memory only and reset when the server restarts.
  - `get_snapshots(minutes)` calculates row count (`max(10, int(minutes * 12))`) rather than filtering by wall-clock timestamps.
  - In `phase_3/full_dashboard.py`, `GET /settings` lists bare filenames in `videos/`, while `process_video()` expects a valid path relative to the workspace root (falling back to `VIDEO_PATH` if the path does not exist).

---

## Project Status

SeatPulse is currently an **academic / portfolio prototype** with a working end-to-end local pipeline (`phase_3/full_dashboard.py`) verified against `videos/Cctv-Resturant-Demo.mp4`.

- **Working**: Live person/pose detection, standing filter, duplicate suppression, polygon occupancy tracking, asymmetric count locking, radial seat indicators, pose-based table cleaning detection, FastAPI MJPEG/REST server, Modern Light SPA dashboard, and SQLite snapshot/visit logging.
- **Not Yet Implemented / Planned**: Multi-floor management, browser video upload & calibration UI, authentication/login, per-table custom seating capacity (currently global `seats_per_table = 4`), food order/delivery detection, raised-hand attention alerts, and automated backup/restore.

---

## Future Improvements

- Improve detection and pose robustness across varied CCTV angles, lighting, and crowded scenes.
- Add real-time RTSP/IP camera compatibility and native frame-rate playback controls for recorded videos.
- Optimize inference throughput (batching, TensorRT/ONNX export, or lightweight pose models) and decouple model loading from module import.
- Evaluate accuracy quantitatively against labeled multi-camera real-world restaurant CCTV datasets.
- Add wall-clock timestamp filtering for `/history`, persistent settings storage, and automated test coverage (`pytest`).

---

## Author

- **GitHub**: [MuhammadNihalImran](https://github.com/MuhammadNihalImran)
- **Repository**: [SeatPulse](https://github.com/MuhammadNihalImran/SeatPulse)
