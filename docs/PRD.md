# Product Requirements Document (PRD)
## TablePulse: AI-Powered Restaurant Dining Room Perception & Analytics System

---

### 1. Document Control & Metadata
- **Product Name**: TablePulse
- **Version**: 1.0.0 (Production Master)
- **Status**: Active / Complete
- **System Classification**: Edge Vision AI & Restaurant Operations Intelligence
- **Target Video Stream**: On-premise CCTV / RTSP / Video file inputs

---

### 2. Executive Summary & Problem Statement
Traditional restaurant dining rooms operate with blind spots regarding table turnover, seat utilization, wait-time estimation, and real-time seating availability. Floor staff rely on manual headcounts or inaccurate paper tallies, resulting in:
1. **Underutilized capacity**: Large tables occupied by solo diners without visibility.
2. **Inaccurate walk-in wait times**: Inability to forecast table turnover based on seated duration.
3. **Data loss**: No historical record of peak occupancy curves or table dwell times for labor/kitchen scheduling.

**TablePulse** resolves this by deploying an edge-based Computer Vision perception engine that analyzes overhead CCTV feeds in real time without recording PII (personally identifiable information). It computes table occupancy, seat-level guest presence, session durations, and restaurant-wide utilization, streaming real-time metrics to a responsive manager web dashboard and logging telemetry into an embedded SQLite database.

---

### 3. User Personas
| Persona | Role | Key Pain Point | TablePulse Value Proposition |
| :--- | :--- | :--- | :--- |
| **Restaurant General Manager** | Operations & Strategy | Lacks historical data on peak rush hours and dwell times. | Access to 5m/1h/24h historical charts and per-table turnover metrics. |
| **Front-of-House Host / Greeter** | Seating & Guest Intake | Does not know which tables are nearly finished or vacant. | Instant live visual floor plan showing occupied tables and dwell clocks. |
| **Operations Director / Owner** | Profitability & Space Design | Unsure if dining room layout maximizes covers per square foot. | Real-time Seat Utilization % and table-by-table visit statistics. |

---

### 4. System Architecture

```mermaid
flowchart TD
    VideoSource["CCTV Video Source (MP4 / RTSP)"] --> FrameReader["OpenCV Video Capture"]
    FrameReader --> YOLO_Det["YOLO11s Person Detector"]
    FrameReader --> YOLO_Pose["YOLO11s-Pose Keypoint Estimator"]
    
    YOLO_Det --> StandingFilter["Standing vs Seated Classifier"]
    YOLO_Pose --> StandingFilter
    
    StandingFilter --> DuplicatesFilter["NMS / Overlap Suppression"]
    DuplicatesFilter --> TableAssociation["Point-in-Polygon Table Assigner"]
    
    TableAssociation --> Hysteresis["Temporal Count Locking & Hysteresis"]
    Hysteresis --> SeatEstimator["Seat Slot Angle & Affinity Resolver"]
    
    SeatEstimator --> Annotator["Visual Frame Overlay Generator"]
    SeatEstimator --> StateAggregator["Dining Room Telemetry Aggregator"]
    
    Annotator --> StreamServer["FastAPI Video Streamer (MJPEG /video)"]
    StateAggregator --> FastAPIRoutes["FastAPI REST Endpoints (/stats, /history, /settings)"]
    StateAggregator --> SQLiteStore[("SQLite DB (snapshots, visits)")]
    
    StreamServer --> WebUI["TablePulse Web App (Live Floor, History, Settings)"]
    FastAPIRoutes --> WebUI
    SQLiteStore --> FastAPIRoutes
```

---

### 5. Detailed Feature Specifications

#### 5.1 Real-Time Dining Room Perception (Live Floor)
- **Video Viewport**:
  - Live low-latency MJPEG video stream accessible via `/video`.
  - Dynamic overlay: Semi-transparent green polygon for free tables, red polygon for occupied tables.
  - Centered table badges displaying locked guest count and live dwell timer (`MM:SS`).
  - Stream FPS counter and "On-device AI" badge indicators.
- **Top-Level KPI Cards**:
  1. **Occupied Tables**: Current occupied count vs total tables (e.g., `2 of 6 tables`), with a sub-label for available walk-in tables.
  2. **Guests Seated**: Total seated guests vs max capacity covers (e.g., `6 / 24 covers`), with percentage dining capacity.
  3. **Seat Utilization**: Percentage of occupied seats relative to capacity (e.g., `25%`), with total free seats available.
  4. **Avg Seated Time**: Average dwell time across active tables in seconds/minutes, highlighting the longest active table session.
- **Interactive Floor Plan**:
  - Scaled schematic floor view depicting rectangular and round table topologies.
  - Color state: Green border/fill for Free; Red border/fill for Occupied.
  - Surrounding pill indicators representing individual seats (filled red when seat is occupied, grey when vacant).
  - Center badge detailing Table Number, Guest Count / Capacity, and Duration.

#### 5.2 Historical Telemetry & Analytics (History Tab)
- **Time-Series Charts**:
  - **Guests Seated Chart**: Stepped/smoothed line visualization of guest volume over time with selectable range filters (`5 min`, `1 hour`, `24 hours`, `All`).
  - **Occupied Tables Chart**: Concurrent occupied table count over the selected time window.
- **Table Performance Aggregate Table**:
  - Columns: Table Name, Total Finished Visits, Average Dwell Time, Longest Dwell Time, Average Guests per Visit.
- **Recent Visits Log**:
  - Reverse chronological record of completed dining sessions.
  - Columns: Ended Timestamp (`YYYY-MM-DD HH:MM:SS`), Table Name, Guest Count, Seated Duration.

#### 5.3 Live Configuration & Tuning (Settings Tab)
- **Video Source Selector**: Dynamic dropdown scanning the `videos/` folder; changing video source restarts the stream on-the-fly without server reboot.
- **Stream Quality**: JPEG compression slider (30% to 95%) to optimize network bandwidth.
- **Occupancy Hysteresis**:
  - *Time before table counts as occupied* (default: `1s`): Debounces momentary passerby.
  - *Time before table counts as free* (default: `1s`): Prevents flicker when a guest is briefly occluded.
- **Guest Count Stabilization**:
  - *Time to accept higher count* (default: `2s`): Prevents rapid over-counting from brief detections.
  - *Time to accept lower count* (default: `10s`): Retains counts through severe occlusions or movement.
- **Confidence Gates**:
  - Person detection confidence threshold (default: `0.20`).
  - Standing keypoint pose confidence threshold (default: `0.30`).
- **Capacity**: Configurable default seats per table (default: `4`).

---

### 6. Data Storage & Schema Design

TablePulse uses an embedded, zero-maintenance SQLite database (`restaurant.db`):

#### 6.1 `snapshots` Table
*Logged periodically (default every 5 seconds) for time-series chart rendering.*
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique row identifier |
| `timestamp` | DATETIME | DEFAULT CURRENT_TIMESTAMP | Server timestamp of measurement |
| `occupied_tables`| INTEGER | NOT NULL | Number of currently occupied tables |
| `guests` | INTEGER | NOT NULL | Total seated guests across all tables |

#### 6.2 `visits` Table
*Logged on table turnover (when an occupied table transitions back to free).*
| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | INTEGER | PRIMARY KEY AUTOINCREMENT | Unique visit identifier |
| `table_name` | TEXT | NOT NULL | Identifier (e.g., `Table 03`, `Table 04`) |
| `started` | TEXT | NOT NULL | ISO / formatted session start time |
| `ended` | TEXT | NOT NULL | ISO / formatted session end time |
| `seconds` | INTEGER | NOT NULL | Duration of stay in seconds |
| `guests` | INTEGER | NOT NULL | Maximum locked guest count during stay |

---

### 7. API Specification

| Endpoint | Method | Response Type | Description |
| :--- | :--- | :--- | :--- |
| `/` | `GET` | `text/html` | Serves the single-page dashboard application. |
| `/video` | `GET` | `multipart/x-mixed-replace` | Low-latency MJPEG video stream with bounding and polygon overlays. |
| `/stats` | `GET` | `application/json` | Real-time instantaneous telemetry: table states, seat affinities, FPS, uptime, active settings. |
| `/history` | `GET` | `application/json` | Historical aggregate data: `snapshots`, `tables_stats`, `recent_visits`, and record counts. Accepts `?minutes=5`. |
| `/visits` | `GET` | `application/json` | Recent completed dining visits log (limit 50). |
| `/settings` | `GET` | `application/json` | Current configuration values and list of available video files. |
| `/settings` | `POST` | `application/json` | Updates pipeline thresholds and switches active video input dynamically. |

---

### 8. Phased Development Summary

- **Phase 1: Vision Perception & Geometric Calibration**
  - Person detection and keypoint pose tracking using Ultralytics YOLO11 models.
  - Interactive table calibration tool (`utils/select_table_points.py` & `select_table_tops.py`) generating `tables.json` and `table_tops.json`.
  - Geometric filtering: Point-in-polygon association and standing vs seated keypoint heuristics.
- **Phase 2: Temporal Stabilization & Seat Slot Resolution**
  - Temporal hysteresis filters to lock guest counts across camera noise and brief occlusions.
  - Seated dwell timers tracking arrival, presence, and departure.
  - Radial seat slot assignment estimating individual seat occupancy around each table.
- **Phase 3: Web Dashboard & Operations Intelligence**
  - Fast, asynchronous Python backend (`FastAPI`, `Uvicorn`).
  - Single-page interface featuring Live Floor, SVG/Canvas schematic floor plan, Historical analytics (Chart.js), and dynamic Settings configuration.
  - Persistent SQLite persistence with automatic schema migration.

---

### 9. Non-Functional Requirements & Security
- **Privacy by Design**: No facial recognition, biometric identity recording, or raw video storage. All processing occurs locally at the edge.
- **Latency**: Stream delivery under 100ms local network latency; UI polling intervals at 500ms for telemetry and 5s for database charts.
- **Robustness**: Fault-tolerant file loaders for missing calibration files, automatic schema migration on startup, and video loop auto-restart.
