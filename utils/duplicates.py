MAX_OVERLAP = 0.7  # two boxes that overlap more than this are the same person


def overlap(box_a, box_b):
  # How much of the smaller box is covered by the other box
  ax1, ay1, ax2, ay2 = box_a
  bx1, by1, bx2, by2 = box_b

  width = min(ax2, bx2) - max(ax1, bx1)
  height = min(ay2, by2) - max(ay1, by1)
  if width <= 0 or height <= 0:
    return 0  # the boxes do not touch

  area_a = (ax2 - ax1) * (ay2 - ay1)
  area_b = (bx2 - bx1) * (by2 - by1)
  return (width * height) / min(area_a, area_b)


def remove_duplicates(boxes):
  if boxes is None or len(boxes) == 0:
    return []

  # Handle both Ultralytics Boxes object and Python list of Boxes
  if hasattr(boxes, "xyxy"):
    corners = boxes.xyxy.tolist()
    confidences = boxes.conf.tolist()
  else:
    corners = [b.xyxy[0].tolist() for b in boxes]
    confidences = [float(b.conf[0]) for b in boxes]

  order = sorted(
      range(len(corners)), key=lambda i: confidences[i], reverse=True
  )

  kept = []  # positions of the boxes we keep
  for i in order:
    if all(overlap(corners[i], corners[k]) < MAX_OVERLAP for k in kept):
      kept.append(i)
  return [boxes[i] for i in kept]