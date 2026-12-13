from collections import deque
import math

import cv2
import numpy as np

from utils.standing_filter import is_standing

LEFT_SHOULDER, RIGHT_SHOULDER = 5, 6
LEFT_WRIST, RIGHT_WRIST = 9, 10
LEFT_HIP, RIGHT_HIP = 11, 12

WRIST_CONFIDENCE = 0.35
TABLETOP_MARGIN_PX = 10.0
DEEP_TABLETOP_PX = 12.0
WINDOW_SECONDS = 1.2
MIN_WIPE_SECONDS = 0.6
MIN_LEAN_RATIO = 0.35
MAX_HIP_DRIFT_PX = 55.0
MIN_WRIST_TRAVEL_PX = 25.0


def extract_standing_poses(pose_result):
    """
    Extracts pose geometry (center, hip midpoint, lean ratio, wrist keypoints)
    for every detected standing person in `pose_result`.
    """
    standing_people = []
    if pose_result.boxes is None or pose_result.keypoints is None:
        return standing_people

    for box, keypoints in zip(pose_result.boxes, pose_result.keypoints):
        if not is_standing(keypoints):
            continue

        points = keypoints.xy[0].tolist()
        if len(points) <= LEFT_HIP or len(points) <= RIGHT_HIP:
            continue

        confs = (
            keypoints.conf[0].tolist()
            if keypoints.conf is not None
            else [1.0] * len(points)
        )

        x1, y1, x2, y2 = map(int, box.xyxy[0])
        sh_x = (points[LEFT_SHOULDER][0] + points[RIGHT_SHOULDER][0]) / 2.0
        sh_y = (points[LEFT_SHOULDER][1] + points[RIGHT_SHOULDER][1]) / 2.0
        hip_x = (points[LEFT_HIP][0] + points[RIGHT_HIP][0]) / 2.0
        hip_y = (points[LEFT_HIP][1] + points[RIGHT_HIP][1]) / 2.0

        torso = max(1.0, hip_y - sh_y)
        lean_ratio = abs(sh_x - hip_x) / torso

        standing_people.append({
            "center": ((x1 + x2) // 2, (y1 + y2) // 2),
            "hip": (hip_x, hip_y),
            "lean": lean_ratio,
            "wrists": [
                (points[LEFT_WRIST][0], points[LEFT_WRIST][1], confs[LEFT_WRIST]),
                (points[RIGHT_WRIST][0], points[RIGHT_WRIST][1], confs[RIGHT_WRIST]),
            ],
        })

    return standing_people


class TableCleaningTracker:
    """
    Tracks active table-wiping (cleaning) gestures per table.

    Unlike naive standing detection, cleaning only increments when a standing
    person stays near a free table (low hip drift), reaches/leans over the
    tabletop, and moves a hand back and forth across the tabletop surface.
    """

    def __init__(self, table_regions, table_tops):
        self.outer_polys = {
            name: np.array(pts, np.int32) for name, pts in table_regions.items()
        }
        self.top_polys = {
            name: np.array(table_tops.get(name, pts), np.int32)
            for name, pts in table_regions.items()
        }
        self.wipe_history = {name: deque() for name in table_regions}
        self.cleaning_frames = {name: 0 for name in table_regions}

    def _find_hand_on_tabletop(self, name, standing_poses):
        outer_poly = self.outer_polys[name]
        top_poly = self.top_polys[name]

        best = None
        for person in standing_poses:
            cx, cy = person["center"]
            if cv2.pointPolygonTest(outer_poly, (float(cx), float(cy)), False) < 0:
                continue

            for wx, wy, conf in person["wrists"]:
                if conf < WRIST_CONFIDENCE:
                    continue
                dist = cv2.pointPolygonTest(top_poly, (float(wx), float(wy)), True)
                if dist >= -TABLETOP_MARGIN_PX:
                    if best is None or dist > best[0]:
                        best = (
                            dist,
                            wx,
                            wy,
                            person["hip"][0],
                            person["hip"][1],
                            person["lean"],
                        )
        return best

    def update(self, name, frame_number, fps, is_occupied, standing_poses):
        """
        Updates cleaning state for `name` on `frame_number`.
        Returns (is_cleaning_now, total_cleaned_seconds).
        """
        if is_occupied:
            self.cleaning_frames[name] = 0
            self.wipe_history[name].clear()
            return False, 0

        history = self.wipe_history[name]
        max_age_frames = max(10, int(WINDOW_SECONDS * fps))
        min_samples = max(8, int(MIN_WIPE_SECONDS * fps))

        hand_sample = self._find_hand_on_tabletop(name, standing_poses)
        if hand_sample is not None:
            dist, wx, wy, hx, hy, lean = hand_sample
            history.append((frame_number, wx, wy, hx, hy, lean, dist))

        while history and (frame_number - history[0][0]) > max_age_frames:
            history.popleft()

        is_cleaning_now = False
        if hand_sample is not None and len(history) >= min_samples:
            samples = list(history)
            avg_lean = sum(s[5] for s in samples) / len(samples)
            avg_dist = sum(s[6] for s in samples) / len(samples)
            hip_drift = math.hypot(
                samples[-1][3] - samples[0][3],
                samples[-1][4] - samples[0][4],
            )
            rel_travel = sum(
                math.hypot(
                    (samples[i][1] - samples[i][3]) - (samples[i - 1][1] - samples[i - 1][3]),
                    (samples[i][2] - samples[i][4]) - (samples[i - 1][2] - samples[i - 1][4]),
                )
                for i in range(1, len(samples))
            )

            posture_ok = (avg_lean >= MIN_LEAN_RATIO) or (avg_dist >= DEEP_TABLETOP_PX)
            if posture_ok and hip_drift <= MAX_HIP_DRIFT_PX and rel_travel >= MIN_WRIST_TRAVEL_PX:
                is_cleaning_now = True
                self.cleaning_frames[name] += 1

        clean_secs = int(self.cleaning_frames[name] / fps)
        return is_cleaning_now, clean_secs
