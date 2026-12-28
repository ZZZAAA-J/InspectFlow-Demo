"""Collect one Lab reference per card. No motor, uploads or image storage."""
import json
from pathlib import Path
import sys
import time
from collections import deque

import cv2 as cv
import numpy as np
from PyQt5.QtMultimedia import QCameraInfo

from capture_cards import locate, square

COLORS = ("blue", "purple", "skyblue", "mint", "green",
          "cream", "yellow", "orange", "pink", "red")
FRAMES = 30
WINDOW = "InspectFlow | Color calibration"


def measure(frame, box):
    x, y, n = square(frame, box)
    patch = frame[y+n//3:y+2*n//3, x+n//3:x+2*n//3]
    mean = cv.resize(patch, (1, 1), interpolation=cv.INTER_AREA)
    return cv.cvtColor(mean, cv.COLOR_BGR2LAB)[0, 0]


def collect_colors():
    ids = [i for i, cam in enumerate(QCameraInfo.availableCameras())
           if cam.description() == "USB 2.0 Camera"]
    if len(ids) != 1:
        raise RuntimeError("Expected one USB 2.0 Camera")
    cap = cv.VideoCapture(ids[0], cv.CAP_DSHOW)
    refs = {}
    boxes = deque(maxlen=5)
    samples = []
    anchor = None
    try:
        cap.set(cv.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv.CAP_PROP_FRAME_HEIGHT, 720)
        cv.namedWindow(WINDOW, cv.WINDOW_NORMAL)
        cv.resizeWindow(WINDOW, 960, 540)
        while cv.getWindowProperty(WINDOW, cv.WND_PROP_VISIBLE) >= 1:
            ok, frame = cap.read()
            if not ok:
                raise RuntimeError("Cannot read USB camera. Close other camera windows.")
            done = len(refs) == len(COLORS)
            box, status = locate(frame)
            if box:
                boxes.append(box)
            else:
                boxes.clear()
            stable = len(boxes) == 5 and np.ptp(boxes, axis=0).max() <= 10
            if anchor is not None:
                if not stable or np.max(np.abs(np.array(box) - anchor)) > 10:
                    anchor = None
                    samples.clear()
                    status = "Moved - press SPACE to retry"
                elif time.monotonic() >= settle_until:
                    samples.append(measure(frame, box))
                    if len(samples) == FRAMES:
                        name = COLORS[len(refs)]
                        refs[name] = np.rint(np.median(samples, axis=0)).astype(int).tolist()
                        print(name, refs[name], flush=True)
                        anchor = None
                        samples.clear()
                        boxes.clear()
                        continue
            if box:
                x, y, w, h = box
                cv.rectangle(frame, (x,y), (x+w,y+h),
                             (80,220,90) if stable else (0,180,255), 2)
            title = ("10/10  Review complete - ENTER to finish" if done else
                     f"{len(refs)+1}/10  Place: {COLORS[len(refs)].upper()}")
            if anchor is not None:
                status = f"Hold still   {len(samples)}/{FRAMES}"
            elif stable and not done:
                status = "Ready - SPACE to capture"
            if done:
                status = "Press U to retake last card"
            cv.rectangle(frame, (0,0), (frame.shape[1],92), (28,24,20), -1)
            for i, line in enumerate((title, status + "     U: undo    ESC: cancel")):
                cv.putText(frame, line, (16,35+38*i), cv.FONT_HERSHEY_SIMPLEX,
                           .82, (240,240,240), 2, cv.LINE_AA)
            cv.imshow(WINDOW, frame)
            key = cv.waitKey(35) & 255
            if key == 27:
                break
            if key in (13, 10) and done:
                return refs
            if key in (ord("u"), ord("U")):
                if anchor is None and refs:
                    refs.popitem()
                anchor = None
                samples.clear()
                boxes.clear()
            elif key == 32 and stable and anchor is None and not done:
                anchor = np.array(box)
                settle_until = time.monotonic() + 1
        return None
    finally:
        cap.release()
        cv.destroyWindow(WINDOW)


if __name__ == "__main__":
    colors = collect_colors()

    if colors:
        config_path = Path(__file__).with_name("color_config.json")

        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(colors, f, indent=4)

        print("颜色标定配置保存成功")
