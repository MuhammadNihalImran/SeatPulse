import cv2
from ultralytics import YOLO

VIDEO_PATH = "videos/Cctv-Resturant-Demo.mp4"
DISPLAY_SIZE = (960, 540)

model = YOLO("models/yolo11n.pt")
cap = cv2.VideoCapture(VIDEO_PATH)

if not cap.isOpened():
    print(f"Error: Video nahi mil saki at '{VIDEO_PATH}'")
    exit()

while True:
    ok, frame = cap.read()
    if not ok:
        break  # end of the video

    results = model(frame, verbose=False)
    result = results[0]
    annotated = result.plot()

    annotated_resized = cv2.resize(annotated, DISPLAY_SIZE)
    cv2.imshow("Part 1 - YOLO basics (press Q to quit)", annotated_resized)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()