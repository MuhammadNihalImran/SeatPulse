import cv2
from ultralytics import YOLO

VIDEO_PATH = "videos/Cctv-Resturant-Demo.mp4"
DISPLAY_SIZE = (960, 540)
PERSON_CLASS_ID = 0  # in the COCO dataset YOLO was trained on, 0 is person
CONFIDENCE = 0.3     # ignore detections the model is less sure about

model = YOLO("models/yolo11n.pt")
cap = cv2.VideoCapture(VIDEO_PATH)

if not cap.isOpened():
    print(f"Error: Video nahi mil saki at '{VIDEO_PATH}'")
    exit()

while True:
    ok, frame = cap.read()
    if not ok:
        break  # end of the video

    result = model(frame, classes=[PERSON_CLASS_ID], conf=CONFIDENCE, verbose=False)[0]

    for box in result.boxes:
        x1, y1, x2, y2 = map(int, box.xyxy[0])
        confidence = float(box.conf[0])
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)
        cv2.putText(frame, f"person ({confidence:.2f})", (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)

    cv2.imshow("Part 2 - People detection (press Q to quit)", cv2.resize(frame, DISPLAY_SIZE))
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()