import sys
sys.path.append(".")  # so Python can find the utils folder

import json
from collections import deque
import cv2
import numpy as np
from ultralytics import YOLO
from utils.duplicates import remove_duplicates
from utils.standing_filter import remove_standing, is_standing  # NEW: is_standing import kiya
from utils.locked_count import update_locked_count
from utils.tables import draw_table_tops, people_at_table

VIDEO_PATH = "videos/Cctv-Resturant-Demo.mp4"
TABLES_PATH = "tables.json"
TABLE_TOPS_PATH = "table_tops.json"
DISPLAY_SIZE = (960, 540)
PERSON_CLASS_ID = 0
CONFIDENCE = 0.2
POSE_CONFIDENCE = 0.3

# Colors
RED = (0, 0, 255)       # Occupied Table
GREEN = (0, 255, 0)     # Free Table
YELLOW = (0, 255, 255)  # Cleaning text color (BGR format)

# Timers
OCCUPY_SECONDS = 1
FREE_SECONDS = 1
UP_SECONDS = 2
DOWN_SECONDS = 10
SEATS_PER_TABLE = 4

# Models load karna
model = YOLO("models/yolo11s.pt")
pose_model = YOLO("models/yolo11s-pose.pt")

with open(TABLES_PATH) as f:
    tables = json.load(f)
with open(TABLE_TOPS_PATH) as f:
    table_tops = json.load(f)

cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    raise FileNotFoundError(f"Video file not found or cannot be opened: {VIDEO_PATH}")

fps = cap.get(cv2.CAP_PROP_FPS)
if fps <= 0 or np.isnan(fps):
    fps = 30.0

occupy_frames = OCCUPY_SECONDS * fps
free_frames = FREE_SECONDS * fps
up_frames = int(UP_SECONDS * fps)
down_frames = int(DOWN_SECONDS * fps)

present_frames = {name: 0 for name in tables}
empty_frames = {name: 0 for name in tables}
recent_counts = {name: deque([0] * down_frames, maxlen=down_frames) for name in tables}
locked_count = {name: 0 for name in tables}
occupied_since = {name: None for name in tables}

# NEW: Har table ke liye waiter ki cleaning frames track karne ki dictionary
cleaning_frames = {name: 0 for name in tables}

frame_number = 0

while True:
    ok, frame = cap.read()
    if not ok:
        break
    
    frame_number += 1

    result = model(frame, classes=[PERSON_CLASS_ID], conf=CONFIDENCE, verbose=False)[0]
    pose_result = pose_model(frame, conf=POSE_CONFIDENCE, verbose=False)[0]

    # 1. Sirf Baithe hue log (Customers) nikalna
    people = remove_standing(result.boxes, pose_result)
    people = remove_duplicates(people)

    sitting_centers = []
    for box in people:
        x1, y1, x2, y2 = map(int, box.xyxy[0])
        sitting_centers.append(((x1 + x2) // 2, (y1 + y2) // 2))

    # 2. NEW: Sirf Kharay hue log (Waiters) nikalna
    standing_centers = []
    for box, keypoints in zip(pose_result.boxes, pose_result.keypoints):
        if is_standing(keypoints):  # Agar person khara hai toh wo waiter/staff hai
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            standing_centers.append(((x1 + x2) // 2, (y1 + y2) // 2))

    colors = {}
    occupied_count = 0
    guests = {}

    for name, points in tables.items():
        # Check if customers are at the table
        count = len(people_at_table(points, sitting_centers))

        if count > 0:
            present_frames[name] += 1
            empty_frames[name] = 0
        else:
            empty_frames[name] += 1
            if empty_frames[name] > free_frames:
                present_frames[name] = 0
                locked_count[name] = 0 

        recent_counts[name].append(count)
        locked_count[name] = update_locked_count(locked_count[name], recent_counts[name], up_frames)

        # Table is OCCUPIED
        if present_frames[name] >= occupy_frames:
            occupied_count += 1
            guests[name] = locked_count[name]
            colors[name] = RED
            if occupied_since[name] is None:
                occupied_since[name] = frame_number
            
            # Jab naye guests aa jayen, toh cleaning timer reset kar do
            cleaning_frames[name] = 0

        # Table is FREE
        else:
            guests[name] = 0
            colors[name] = GREEN
            occupied_since[name] = None
            
            # NEW: Agar table khaali hai, toh check karo kya Waiter (standing person) table ke andar hai?
            waiters_at_table = len(people_at_table(points, standing_centers))
            if waiters_at_table > 0:
                cleaning_frames[name] += 1  # Cleaning time barhana shuru karo

    frame = draw_table_tops(frame, table_tops, colors)

    # UI Draw karna
    for name, points in table_tops.items():
        x, y = np.array(points).mean(axis=0).astype(int)
        
        if guests[name] > 0:
            # Display Guest Count
            text = str(guests[name])
            (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 1.0, 3)
            cv2.putText(frame, text, (x - tw // 2, y + th // 2 - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 3)

            # Display Seated Time
            seconds = int((frame_number - occupied_since[name]) / fps)
            time_text = f"{seconds // 60}:{seconds % 60:02d}"
            (ti_w, ti_h), _ = cv2.getTextSize(time_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
            cv2.putText(frame, time_text, (x - ti_w // 2, y + th // 2 + 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        else:
            # NEW: Display Cleaning Time (Jab table free ho)
            if cleaning_frames[name] > 0:
                clean_secs = int(cleaning_frames[name] / fps)
                clean_text = f"Cleaned: {clean_secs}s"
                (cw, ch), _ = cv2.getTextSize(clean_text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
                cv2.putText(frame, clean_text, (x - cw // 2, y + ch // 2),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, YELLOW, 2)

    # Top HUD
    total_guests = sum(guests.values())
    total_seats = SEATS_PER_TABLE * len(tables)

    cv2.rectangle(frame, (10, 10), (450, 100), (0, 0, 0), -1)
    cv2.putText(frame, f"Occupied: {occupied_count} / {len(tables)} tables", (20, 44),
                cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
    cv2.putText(frame, f"Guests: {total_guests} / {total_seats} seats", (20, 84),
                cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)

    cv2.imshow("Phase 2 - Waiter Cleaning Track", cv2.resize(frame, DISPLAY_SIZE))
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()