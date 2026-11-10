import sys
sys.path.append(".")  # so Python can find the utils folder in the project root

import json
import cv2
import numpy as np
from ultralytics import YOLO
from utils.duplicates import remove_duplicates
from utils.standing_filter import remove_standing
from utils.tables import draw_table_tops, people_at_table

VIDEO_PATH = "videos/Cctv-Resturant-Demo.mp4"
TABLES_PATH = "tables.json"         # area around each table, made with utils/select_table_points.py
TABLE_TOPS_PATH = "table_tops.json" # outline of each table top, made with utils/select_table_tops.py
DISPLAY_SIZE = (960, 540)           # window size (width, height), so the video fits on the screen
CONFIDENCE = 0.3
RED = (0, 0, 255)       # occupied. OpenCV writes colors as (blue, green, red)
GREEN = (0, 255, 0)     # free
OCCUPY_SECONDS = 1      # someone must be at the table this long before it counts as occupied
FREE_SECONDS = 1        # the table must be empty this long before it counts as free again

# A pose model only detects people, so the people-only filter is not needed.
model = YOLO("models/yolo11s-pose.pt")

with open(TABLES_PATH) as f:
    tables = json.load(f)
with open(TABLE_TOPS_PATH) as f:
    table_tops = json.load(f)

cap = cv2.VideoCapture(VIDEO_PATH)

if not cap.isOpened():
    print(f"Error: Video nahi mil saki at '{VIDEO_PATH}'")
    exit()

fps = cap.get(cv2.CAP_PROP_FPS)
if fps == 0 or np.isnan(fps):
    fps = 30.0
    
occupy_frames = OCCUPY_SECONDS * fps
free_frames = FREE_SECONDS * fps

present_frames = {name: 0 for name in tables}
empty_frames = {name: 0 for name in tables}

while True:
    ok, frame = cap.read()
    if not ok:
        break

    # result contains both bounding boxes and pose keypoints
    result = model(frame, conf=CONFIDENCE, verbose=False)[0]

    # Drop the people who are standing (waiters, people walking past), then duplicates
    # Here one pose model does both jobs: it finds the people and tells us their pose
    people = remove_standing(result.boxes, result)
    people = remove_duplicates(people)

    centers = []
    for box in people:
        x1, y1, x2, y2 = map(int, box.xyxy[0])
        center = ((x1 + x2) // 2, (y1 + y2) // 2)
        centers.append(center)

    colors = {}  # table name -> the color of its table top
    occupied_count = 0

    for name, points in tables.items():
        someone_here = people_at_table(points, centers) > 0

        if someone_here:
            present_frames[name] += 1
            empty_frames[name] = 0
        else:
            empty_frames[name] += 1
            if empty_frames[name] > free_frames:
                present_frames[name] = 0

        if present_frames[name] >= occupy_frames:
            occupied_count += 1
            colors[name] = RED
        else:
            colors[name] = GREEN

    frame = draw_table_tops(frame, table_tops, colors)

    for name, points in table_tops.items():
        x, y = np.array(points).mean(axis=0).astype(int)
        cv2.putText(frame, name, (x - 40, y + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

    cv2.rectangle(frame, (10, 10), (330, 60), (0, 0, 0), -1)
    cv2.putText(frame, f"Occupied: {occupied_count} / {len(tables)}", (20, 46),
                cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)

    cv2.imshow("Phase 2 - Standing filter (press Q to quit)", cv2.resize(frame, DISPLAY_SIZE))
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()