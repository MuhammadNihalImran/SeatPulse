
# Table Pulse — Phase 2 (reconstructed runnable implementation)

This project combines the Phase 2 concepts:
- YOLO person detection (COCO class 0)
- Duplicate bounding-box removal using IoU
- Pose-based standing-person filter
- Polygon-based per-table guest counting
- Occupancy debounce timer (1 second to occupy / 1 second to clear)
- Smoothed guest count using the last 10 observations
- Slower decreases (10 seconds) than increases (2 seconds)
- Per-table occupied duration timer

## 1. Setup (Windows)

```powershell
py -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
```

## 2. Add video

Copy a video into this folder and name it `input.mp4`.
Or edit `VIDEO_SOURCE` in `main.py` to use a webcam index (0) or a CCTV RTSP URL.

## 3. Configure table polygons

Edit `config/tables.json` using coordinates from your video frame.
Coordinates are pixel positions: (x, y). Each polygon must be listed in order
around the table region. `table_regions` are used for counting. `tabletops`
are optional visual outlines.

The included coordinates are examples only and must be adjusted to your camera.

## 4. Run

```powershell
python main.py
```

Press Q in the video window to exit.

## Notes

- The tutorial transcript describes the logic but does not provide a complete
  source-code listing. This is a faithful educational reconstruction, not the
  creator's exact original code.
- The pose model file `yolo11l-pose.pt` is downloaded by Ultralytics on first use.
  You can change `POSE_MODEL` and `DETECTION_MODEL` in `main.py`.
- This is a baseline: crowded scenes, occlusion, unusual camera angles, and
  poor lighting can reduce pose matching accuracy.
