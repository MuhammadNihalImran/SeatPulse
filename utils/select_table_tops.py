import json
import os
import cv2
import numpy as np

VIDEO_PATH = "videos/Cctv-Resturant-Demo.mp4"
TABLES_PATH = "table_tops.json"
DISPLAY_SIZE = (960, 540)  # window size (width, height), so the video fits on the screen
WINDOW = "Select table tops"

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

scale = first_frame.shape[1] / DISPLAY_SIZE[0]

table_tops = {}
if os.path.exists(TABLES_PATH):
    try:
        with open(TABLES_PATH, "r", encoding="utf-8") as f:
            table_tops = json.load(f)
    except Exception:
        table_tops = {}

current_points = []  # points of the tabletop being drawn right now


def on_mouse(event, x, y, flags, param):
    if event == cv2.EVENT_LBUTTONDOWN:
        real_x = int(x * scale)
        real_y = int(y * scale)
        current_points.append([real_x, real_y])
        print(f"Point added: ({real_x}, {real_y}) | Total: {len(current_points)}")


cv2.namedWindow(WINDOW)
cv2.setMouseCallback(WINDOW, on_mouse)

print("\n--- INSTRUCTIONS (TABLE TOPS) ---")
print("Left Click : Add corner of tabletop")
print("N or Enter : Finish current tabletop and start next")
print("U          : Undo last point")
print("C          : Clear all tabletops")
print("S          : Save all tabletops to table_tops.json and exit")
print("Q          : Quit without saving")
print("---------------------------------\n")

while True:
    frame = first_frame.copy()

    # Saved tabletops in cyan
    for name, points in table_tops.items():
        if len(points) >= 3:
            pts = np.array(points, np.int32)
            cv2.polylines(frame, [pts], True, (255, 255, 0), 2)
            center = pts.mean(axis=0).astype(int)
            cv2.putText(
                frame,
                name,
                (center[0] - 30, center[1]),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (255, 255, 0),
                2
            )

    # Current tabletop in magenta
    for pt in current_points:
        cv2.circle(frame, (pt[0], pt[1]), 5, (255, 0, 255), -1)
    if len(current_points) > 1:
        cv2.polylines(frame, [np.array(current_points, np.int32)], False, (255, 0, 255), 2)

    display_frame = cv2.resize(frame, DISPLAY_SIZE)

    cv2.rectangle(display_frame, (10, 10), (450, 60), (0, 0, 0), -1)
    cv2.putText(
        display_frame,
        f"Saved: {len(table_tops)} tops | Current: {len(current_points)} pts",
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

    if key in (ord("n"), 13):
        if len(current_points) >= 3:
            name = f"Table {len(table_tops) + 1}"
            table_tops[name] = current_points.copy()
            print(f"Tabletop saved: {name} with {len(current_points)} points.")
            current_points.clear()
        else:
            print("Pehle kam az kam 3 ya 4 points click karein tabletop complete karne ke liye.")
    elif key == ord("u") and current_points:
        current_points.pop()
        print(f"Last point undone. Points left: {len(current_points)}")
    elif key == ord("c"):
        table_tops = {}
        current_points = []
        print("All tabletops cleared.")
    elif key == ord("s"):
        if current_points and len(current_points) >= 3:
            name = f"Table {len(table_tops) + 1}"
            table_tops[name] = current_points.copy()
            current_points.clear()

        with open(TABLES_PATH, "w", encoding="utf-8") as f:
            json.dump(table_tops, f, indent=4)
        print(f"Successfully saved {len(table_tops)} tabletops to {TABLES_PATH}")
        break
    elif key == ord("q"):
        print("Exited without saving.")
        break

cv2.destroyAllWindows()

