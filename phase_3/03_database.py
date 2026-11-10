import sys
sys.path.append(".")  # so Python can find the utils folder in the project root

import os
import socket
import threading
import time
from datetime import datetime, timedelta

import cv2
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from utils.database import (
    get_db_counts,
    get_recent_visits,
    get_snapshots,
    get_table_aggregated_stats,
    init_db,
    record_snapshot,
    record_visit,
)
from utils.pipeline import DEFAULT_SETTINGS, run_pipeline

VIDEO_PATH = "videos/Cctv-Resturant-Demo.mp4"
WEB_FOLDER = "phase_3/web/step_3"
PORT = 8000
JPEG_QUALITY = 80
SNAPSHOT_INTERVAL = 5  # Image 4: "One row every 5 seconds"

app = FastAPI(title="TablePulse")

# Live settings matching Images 5 & 6
current_settings = dict(DEFAULT_SETTINGS)
current_settings.update({
    "stream_quality": JPEG_QUALITY,
    "video_source": VIDEO_PATH,
    "draw_tables": True,
    "draw_labels": True,
})

latest = {"jpeg": None, "info": None, "number": 0, "processing_fps": 0}
last_second = int(time.time())
server_started = time.time()
active_sessions = {}
video_restart_flag = False


def process_video():
    global last_second, video_restart_flag
    frames_this_second = 0
    last_snapshot_time = 0

    init_db()

    while True:
        video_file = current_settings.get("video_source", VIDEO_PATH)
        if not os.path.exists(video_file):
            video_file = VIDEO_PATH

        quality = int(current_settings.get("stream_quality", 80))
        video_restart_flag = False

        for frame_count, (frame, info) in enumerate(
            run_pipeline(video_file, settings=current_settings)
        ):
            if video_restart_flag:
                break

            ok, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
            latest["jpeg"] = jpeg.tobytes()
            latest["info"] = info
            latest["number"] += 1

            now = time.time()
            now_dt = datetime.now()

            # Record completed visits when a table becomes free
            for name, table_info in info.get("tables", {}).items():
                is_occupied = table_info.get("occupied", False)
                guests = table_info.get("guests", 0)

                if is_occupied:
                    if name not in active_sessions:
                        active_sessions[name] = {
                            "started_at": now_dt - timedelta(seconds=table_info.get("seconds_seated", 1)),
                            "max_guests": max(1, guests),
                        }
                    else:
                        active_sessions[name]["max_guests"] = max(
                            active_sessions[name]["max_guests"], guests
                        )
                else:
                    if name in active_sessions:
                        session = active_sessions.pop(name)
                        duration = max(1, int((now_dt - session["started_at"]).total_seconds()))
                        record_visit(
                            table_name=name,
                            started=session["started_at"],
                            ended=now_dt,
                            seconds=duration,
                            guests=session["max_guests"],
                        )

            # Record snapshot every 5 seconds
            if now - last_snapshot_time >= SNAPSHOT_INTERVAL:
                record_snapshot(
                    occupied_tables=info.get("occupied_tables", 0),
                    guests=info.get("guests", 0),
                )
                last_snapshot_time = now

            frames_this_second += 1
            curr_sec = int(now)
            if curr_sec != last_second:
                latest["processing_fps"] = frames_this_second
                frames_this_second = 0
                last_second = curr_sec


def video_frames():
    sent = 0
    while True:
        if latest["number"] == sent:
            time.sleep(0.005)
            continue
        sent = latest["number"]
        yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + latest["jpeg"] + b"\r\n"


def local_address():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except OSError:
        return "localhost"
    finally:
        s.close()


@app.get("/", response_class=FileResponse)
def index_page():
    return FileResponse(f"{WEB_FOLDER}/index.html", headers={"Cache-Control": "no-store"})


@app.get("/video")
def video_endpoint():
    return StreamingResponse(
        video_frames(), media_type="multipart/x-mixed-replace; boundary=frame"
    )


@app.get("/stats")
def stats_endpoint():
    if latest["info"] is None:
        return {"ready": False}
    return {
        "ready": True,
        **latest["info"],
        "processing_fps": latest["processing_fps"],
        "uptime": int(time.time() - server_started),
        "video": os.path.basename(current_settings.get("video_source", VIDEO_PATH)),
        "address": f"http://{local_address()}:{PORT}",
        "settings": current_settings,
    }


@app.get("/history")
def history_endpoint(minutes: int = 5):
    counts = get_db_counts()
    return {
        "snapshots": get_snapshots(minutes=minutes),
        "tables_stats": get_table_aggregated_stats(),
        "recent_visits": get_recent_visits(limit=25),
        "counts": counts,
    }


@app.get("/visits")
def visits_endpoint():
    return get_recent_visits(limit=50)


@app.get("/settings")
def get_settings():
    video_files = []
    if os.path.exists("videos"):
        video_files = [f for f in os.listdir("videos") if f.endswith((".mp4", ".avi", ".mov"))]
    return {
        "settings": current_settings,
        "available_videos": video_files,
    }


@app.post("/settings")
async def update_settings(request: Request):
    global video_restart_flag
    data = await request.json()
    restarted = False

    if "video_source" in data and data["video_source"] != current_settings.get("video_source"):
        current_settings["video_source"] = data["video_source"]
        video_restart_flag = True
        restarted = True

    for k, v in data.items():
        if k in current_settings:
            try:
                if isinstance(current_settings[k], bool):
                    current_settings[k] = bool(v)
                elif isinstance(current_settings[k], int):
                    current_settings[k] = int(v)
                elif isinstance(current_settings[k], float):
                    current_settings[k] = float(v)
                else:
                    current_settings[k] = v
            except (ValueError, TypeError):
                pass

    return {"status": "ok", "settings": current_settings, "restarted": restarted}


app.mount("/step_3", StaticFiles(directory=WEB_FOLDER), name="static")

if __name__ == "__main__":
    threading.Thread(target=process_video, daemon=True).start()

    print(f"\n=======================================================")
    print(f" TablePulse Step 3 Database Server")
    print(f" Local URL:       http://localhost:{PORT}")
    print(f" Network URL:     http://{local_address()}:{PORT}")
    print(f"=======================================================\n")

    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="warning", timeout_graceful_shutdown=1)
