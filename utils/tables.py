import cv2
import numpy as np

TINT = 0.4  # How strong the colour is: 0.4


class SeatedPeople(list):
    def __int__(self):
        return len(self)

    def __gt__(self, other):
        return len(self) > other

    def __ge__(self, other):
        return len(self) >= other

    def __lt__(self, other):
        return len(self) < other

    def __le__(self, other):
        return len(self) <= other

    def __eq__(self, other):
        if isinstance(other, int):
            return len(self) == other
        return super().__eq__(other)


def people_at_table(points, centers):
    # Corner points of the area around the table (table plus chairs)
    polygon = np.array(points, np.int32)
    seated = [
        center for center in centers
        if cv2.pointPolygonTest(polygon, (float(center[0]), float(center[1])), False) >= 0
    ]
    return SeatedPeople(seated)


def draw_table_tops(frame, table_tops, colors):
  overlay = frame.copy()
  for name, points in table_tops.items():
    table_top = np.array(points, np.int32)
    cv2.fillPoly(overlay, [table_top], colors[name])
    cv2.polylines(frame, [table_top], True, colors[name], 2)
  return cv2.addWeighted(overlay, TINT, frame, 1 - TINT, 0)