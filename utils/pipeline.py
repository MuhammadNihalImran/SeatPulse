import os
import json
from collections import deque

import cv2
import numpy as np
from ultralytics import YOLO
from utils.duplicates import remove_duplicates
from utils.standing_filter import remove_standing
from utils.cleaning import extract_standing_poses, TableCleaningTracker
from utils.locked_count import update_locked_count
from utils.seats import find_seats, steady_seats
from utils.tables import draw_table_tops, people_at_table

# This file is the last Phase 2 script (07_table_timer.py) turned into a function.
# Instead of showing each frame in a window, it hands the frame back to whoever called it,
# so a web server (or anything else) can decide what to do with it.

TABLES_PATH = "tables.json"         # area around each table, made with utils/select_table_points.py
TABLE_TOPS_PATH = "table_tops.json" # outline of each table top, made with utils/select_table_tops.py
PERSON_CLASS_ID = 0

# The numbers we used to write at the top of every script. They now live in a dictionary
# so the settings page can change them while the video is running.
DEFAULT_SETTINGS = {
    "confidence": 0.2,           # low, so small and partly hidden guests are found
    "pose_confidence": 0.3,
    "occupy_seconds": 1,         # someone must be at the table this long before it counts as occupied
    "free_seconds": 1,           # the table must be empty this long before it counts as free again
    "up_seconds": 2,             # a higher guest count must be the most common over this long
    "down_seconds": 10,          # a lower guest count is only accepted if the old count was never seen for this long
    "seats_per_table": 4,
}

# Two models. The detection model finds people, the pose model tells us who is standing.
model = YOLO("models/yolo11s.pt")
pose_model = YOLO("models/yolo11s-pose.pt")

def run_pipeline(video_path, settings=DEFAULT_SETTINGS):
    # Goes through the video frame by frame. For every frame it gives back two things:
    # `frame` = the picture with the tables, guest counts and timers drawn on it.
    # `info` = the same facts as plain numbers (for the page and the database to use).
    # `yield` is like `return`, but the function continues where it left off next time.
    # `settings` is read again on every frame, so a change takes effect immediately.
    def _load_data(path, key="table_regions"):
        if os.path.exists(path) and os.path.getsize(path) > 0:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return data.get(key, data)
            except Exception:
                pass
        if os.path.exists("config/tables.json") and os.path.getsize("config/tables.json") > 0:
            with open("config/tables.json", "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get(key, data)
        return {}

    tables = _load_data(TABLES_PATH, "table_regions")
    table_tops = _load_data(TABLE_TOPS_PATH, "tabletops") or tables
        
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video file at '{video_path}'")
    fps = cap.get(cv2.CAP_PROP_FPS)
    if fps <= 0 or np.isnan(fps):
        fps = 30.0
    width = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
    height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    
    # Where the middle of each table top is, as a fraction of the picture size.
    # A web page can use this to place its own label on top of the video.
    # We also guess the shape: a round table top needs many points to draw.
    positions = {}
    shapes = {}
    table_centers = {} # the middle of each table top in pixels, for writing the counts.
    for name, points in table_tops.items():
        x, y = np.array(points).mean(axis=0)
        table_centers[name] = (x, y)
        positions[name] = [round(x / width, 4), round(y / height, 4)]
        shapes[name] = "round" if len(points) > 6 else "square"
        
    present_frames = {name: 0 for name in tables}  # frames with someone at the table
    empty_frames = {name: 0 for name in tables}    # frames in a row with nobody there
    recent_counts = {name: deque[int]([0]) for name in tables} # the guest count of every recent frame
    locked_count = {name: 0 for name in tables}    # the guest count we show for every table
    occupied_since = {name: None for name in tables} # frame number at which every table became occupied
    free_since = {name: 0 for name in tables}        # frame number at which every table became free
    cleaning_tracker = TableCleaningTracker(tables, table_tops)
    seat_scores = {name: [] for name in tables}      # one score per seat, for every table
    frame_number = 0
    
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frame_number += 1
        
        occupy_frames = settings["occupy_seconds"] * fps
        free_frames = settings["free_seconds"] * fps
        up_frames = max(1, int(settings["up_seconds"] * fps))
        down_frames = max(1, int(settings["down_seconds"] * fps))
        
        result = model(frame, classes=[PERSON_CLASS_ID], conf=settings["confidence"], verbose=False)[0]
        pose_result = pose_model(frame, conf=settings["pose_confidence"], verbose=False)[0]
        
        # Drop the people who are standing (waiters, people walking past), then duplicates.
        people = remove_standing(result.boxes, pose_result)
        people = remove_duplicates(people)
        
        # We describe each sitting person by one point: the centre of their box.
        centers = []
        for box in people:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            center = ((x1 + x2) // 2, (y1 + y2) // 2)
            centers.append(center)

        # Track standing poses (hands, lean, hip position) for wiping/cleaning detection.
        standing_poses = extract_standing_poses(pose_result)
            
        # Facts for the web page and the database.
        info = {
            "tables": {
                name: {
                    "occupied": False,
                    "guests": 0,
                    "seconds_seated": 0,
                    "seconds_free": 0,
                    "cleaning_seconds": 0,
                    "is_cleaning": False,
                    "shape": shapes[name],
                    "seats_taken": [],
                    "position": positions[name]
                }
                for name in tables
            }
        }
        
        overlay = frame.copy()
        
        for name, points in tables.items():
            seated = people_at_table(points, centers)
            count = len(seated)
            
            if count > 0:
                present_frames[name] += 1
                empty_frames[name] = 0
            else:
                empty_frames[name] += 1
                if empty_frames[name] > free_frames:
                    present_frames[name] = 0
                    locked_count[name] = 0 # everyone left, so the next guests start a new count
                    
            # Keep as many recent counts as the "going down" time needs. If that setting was
            # changed, make the history longer (padded with zeros) or shorter to match.
            if recent_counts[name].maxlen != down_frames:
                old = list[int](recent_counts[name])[-down_frames:]
                recent_counts[name] = deque[int]([0] * (down_frames - len(old)) + old, maxlen=down_frames)
            recent_counts[name].append(count)
            locked_count[name] = update_locked_count(locked_count[name], recent_counts[name], up_frames)
            
            # Red = occupied (someone has been sitting there long enough), green = free.
            if present_frames[name] >= occupy_frames:
                info["tables"][name]["occupied"] = True
                info["tables"][name]["guests"] = locked_count[name]
                cleaning_tracker.update(name, frame_number, fps, True, standing_poses)
                color = (0, 0, 255) # OpenCV uses BGR: (Blue, Green, Red)
                
                # Remember when this visit started. We only set it once.
                if occupied_since[name] is None:
                    occupied_since[name] = frame_number
                info["tables"][name]["seconds_seated"] = int((frame_number - occupied_since[name]) / fps)
            else:
                color = (0, 255, 0)
                occupied_since[name] = None # the visit is over
                
                if free_since[name] == 0:
                    free_since[name] = frame_number
                info["tables"][name]["seconds_free"] = int((frame_number - free_since[name]) / fps)

                is_cleaning_now, clean_secs = cleaning_tracker.update(
                    name, frame_number, fps, False, standing_poses
                )
                info["tables"][name]["is_cleaning"] = is_cleaning_now
                info["tables"][name]["cleaning_seconds"] = clean_secs
                
            # Which seats are taken? The seat tracker resets itself when everyone leaves,
            # or the number of seats was changed in the settings.
            seat_count = settings["seats_per_table"]
            if locked_count[name] == 0 or len(seat_scores[name]) != seat_count:
                seat_scores[name] = [0.0] * seat_count
            taken_now = find_seats(table_centers[name], seated, seat_count)
            info["tables"][name]["seats_taken"] = steady_seats(
                seat_scores[name], taken_now, info["tables"][name]["guests"])
                
            # A page that shows its own labels over the video can turn the coloured tables off
            # with "draw_tables": False, and gets a clean picture.
            if settings.get("draw_tables", True):
                table_top = np.array(table_tops[name], np.int32)
                cv2.fillPoly(overlay, [table_top], color)
                cv2.polylines(frame, [table_top], True, color, 2)
                
        frame = cv2.addWeighted(overlay, 0.4, frame, 0.6, 0)
        
        # Write the number of guests in the middle of each occupied table, as one big number,
        # and under it how long the table has been occupied.
        if settings.get("draw_labels", True):
            for name in tables:
                x, y = map(int, table_centers[name])
                if not info["tables"][name]["occupied"]:
                    clean_secs = info["tables"][name]["cleaning_seconds"]
                    if clean_secs > 0:
                        clean_text = f"Cleaned: {clean_secs}s"
                        (cw, ch), _ = cv2.getTextSize(clean_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
                        cv2.putText(frame, clean_text, (x - cw // 2, y + ch // 2),
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
                    continue
                    
                text = str(info["tables"][name]["guests"])
                seconds = info["tables"][name]["seconds_seated"]
                time_text = f"{seconds // 60}:{seconds % 60:02d}"
                
                (text_width, text_height), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 1.0, 3)
                (time_width, time_height), _ = cv2.getTextSize(time_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
                
                gap = 6
                top = int(y - (text_height + gap + time_height) / 2)
                cv2.putText(frame, text, (x - text_width // 2, top + text_height),
                            cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 3)
                cv2.putText(frame, time_text, (x - time_width // 2, top + text_height + gap + time_height),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                            
        info["occupied_tables"] = sum(table["occupied"] for table in info["tables"].values())
        info["total_tables"] = len(tables)
        info["guests"] = sum(table["guests"] for table in info["tables"].values())
        info["seats_per_table"] = settings["seats_per_table"]
        info["seats"] = settings["seats_per_table"] * len(tables)
        info["fps"] = fps
        
        yield frame, info
        
    cap.release()