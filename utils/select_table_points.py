import json
import os
import cv2
import numpy as np

VIDEO_PATH = "videos/Cctv-Resturant-Demo.mp4"
TABLES_PATH = "tables.json"
DISPLAY_SIZE = (960, 540)  # window size (width, height), so the video fits on the screen
WINDOW = "Select table points"

# Use the first frame of the video as the picture to click on.
cap = cv2.VideoCapture(VIDEO_PATH)
if not cap.isOpened():
    print(f"Error: Video nahi mil saki at '{VIDEO_PATH}'")
    exit()

ok, first_frame = cap.read()
cap.release()

if not ok:
    print("Error: First frame read nahi ho saka.")
    exit()

# The window is smaller than the video, so a click must be scaled back up to video coordinates.
scale = first_frame.shape[1] / DISPLAY_SIZE[0]

tables = {}
if os.path.exists(TABLES_PATH):
    try:
        with open(TABLES_PATH, "r", encoding="utf-8") as f:
            tables = json.load(f)
    except Exception:
        tables = {}

current_points = []  # points of the table being drawn right now


def on_mouse(event, x, y, flags, param):
    # Every left click adds one corner to the table being drawn.
    if event == cv2.EVENT_LBUTTONDOWN:
        real_x = int(x * scale)
        real_y = int(y * scale)
        current_points.append([real_x, real_y])
        print(f"Point added: ({real_x}, {real_y}) | Total in current table: {len(current_points)}")


cv2.namedWindow(WINDOW)
cv2.setMouseCallback(WINDOW, on_mouse)

print("\n--- INSTRUCTIONS ---")
print("Left Click : Add point to current table")
print("N or Enter : Finish current table and start next")
print("U          : Undo last point")
print("C          : Clear all tables and points")
print("S          : Save all tables to tables.json and exit")
print("Q          : Quit without saving")
print("--------------------\n")

while True:
    frame = first_frame.copy()

    # Saved tables in green.
    for name, points in tables.items():
        if len(points) >= 3:
            pts = np.array(points, np.int32)
            cv2.polylines(frame, [pts], True, (0, 255, 0), 2)
            center = pts.mean(axis=0).astype(int)
            cv2.putText(
                frame,
                name,
                (center[0] - 30, center[1]),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 0),
                2
            )

    # Points of the table being drawn right now in yellow.
    for pt in current_points:
        cv2.circle(frame, (pt[0], pt[1]), 5, (0, 255, 255), -1)
    if len(current_points) > 1:
        cv2.polylines(frame, [np.array(current_points, np.int32)], False, (0, 255, 255), 2)

    # Scale frame down for display
    display_frame = cv2.resize(frame, DISPLAY_SIZE)

    # Information overlay on top
    cv2.rectangle(display_frame, (10, 10), (450, 60), (0, 0, 0), -1)
    cv2.putText(
        display_frame,
        f"Saved: {len(tables)} tables | Current: {len(current_points)} pts",
        (20, 35),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (255, 255, 255),
        2
    )
    cv2.putText(
        display_frame,
        "[Click] Add  [N] Next  [U] Undo  [S] Save  [Q] Quit",
        (20, 52),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.45,
        (0, 255, 255),
        1
    )

    cv2.imshow(WINDOW, display_frame)
    key = cv2.waitKey(20) & 0xFF

    if key in (ord("n"), 13):  # N or Enter to finish current table
        if len(current_points) >= 3:
            table_name = f"Table {len(tables) + 1}"
            tables[table_name] = current_points.copy()
            print(f"Table saved: {table_name} with {len(current_points)} points.")
            current_points.clear()
        else:
            print("Pehle kam az kam 3 ya 4 points click karein table complete karne ke liye.")
    elif key == ord("u") and current_points:
        current_points.pop()
        print(f"Last point undone. Points left: {len(current_points)}")
    elif key == ord("c"):
        tables = {}
        current_points = []
        print("All tables cleared.")
    elif key == ord("s"):
        if current_points and len(current_points) >= 3:
            table_name = f"Table {len(tables) + 1}"
            tables[table_name] = current_points.copy()
            current_points.clear()

        with open(TABLES_PATH, "w", encoding="utf-8") as f:
            json.dump(tables, f, indent=4)
        print(f"Successfully saved {len(tables)} tables to {TABLES_PATH}")
        break
    elif key == ord("q"):
        print("Exited without saving new changes.")
        break

cv2.destroyAllWindows()
