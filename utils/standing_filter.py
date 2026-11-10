THIGH_TO_TORSO = 0.4  # knees this far below the hips means standing
KNEE_CONFIDENCE = 0.5  # only trust the knees if YOLO is at least this confident
SAME_PERSON = 0.5  # two boxes that overlap at least this much belong to the same person

# Positions of the body points we need in YOLO's pose output
LEFT_SHOULDER, RIGHT_SHOULDER = 5, 6
LEFT_HIP, RIGHT_HIP = 11, 12
LEFT_KNEE, RIGHT_KNEE = 13, 14


def is_standing(keypoints):
  if keypoints is None:
    return False
  points = keypoints.xy[0].tolist()
  if len(points) <= 14:
    return False

  if keypoints.conf is not None:
    confidence = keypoints.conf[0].tolist()
    if max(confidence[LEFT_KNEE], confidence[RIGHT_KNEE]) < KNEE_CONFIDENCE:
      return False

  shoulder_y = (points[LEFT_SHOULDER][1] + points[RIGHT_SHOULDER][1]) / 2
  hip_y = (points[LEFT_HIP][1] + points[RIGHT_HIP][1]) / 2
  knee_y = (points[LEFT_KNEE][1] + points[RIGHT_KNEE][1]) / 2

  torso = hip_y - shoulder_y
  thigh = knee_y - hip_y

  return torso > 0 and thigh > THIGH_TO_TORSO * torso


def shared_area(box_a, box_b):
  ax1, ay1, ax2, ay2 = box_a
  bx1, by1, bx2, by2 = box_b

  width = min(ax2, bx2) - max(ax1, bx1)
  height = min(ay2, by2) - max(ay1, by1)
  if width <= 0 or height <= 0:
    return 0

  shared = width * height
  total = (ax2 - ax1) * (ay2 - ay1) + (bx2 - bx1) * (by2 - by1) - shared
  return shared / total if total > 0 else 0


def remove_standing(boxes, pose_result):
  if boxes is None or len(boxes) == 0:
    return []

  standing = []
  if pose_result.boxes is not None and pose_result.keypoints is not None:
    for box, keypoints in zip(pose_result.boxes, pose_result.keypoints):
      if is_standing(keypoints):
        standing.append(box.xyxy[0].tolist())

  # Handle both Ultralytics Boxes object and Python list of Boxes
  if hasattr(boxes, "xyxy"):
    box_corners = boxes.xyxy.tolist()
  else:
    box_corners = [b.xyxy[0].tolist() for b in boxes]

  sitting = []
  for i, corners in enumerate(box_corners):
    if not any(shared_area(corners, other) >= SAME_PERSON for other in standing):
      sitting.append(i)

  return [boxes[i] for i in sitting]