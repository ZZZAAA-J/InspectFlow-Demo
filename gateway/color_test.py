"""Read-only USB camera check for one card."""
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
import time

import cv2 as cv
import numpy as np
from calibrate_colors import QCameraInfo, locate, square, measure
from color_detector import detect_color, COLOR_REFERENCES


def main():
    ids = [i for i, camera in enumerate(QCameraInfo.availableCameras())
           if camera.description() == "USB 2.0 Camera"]
    if len(ids) != 1:
        raise RuntimeError("Connect one USB 2.0 Camera")
    title = "InspectFlow | Color test"
    camera = cv.VideoCapture(ids[0], cv.CAP_DSHOW)
    rows = []
    start = None
    first_frame = True
    try:
        camera.set(3, 1280)
        camera.set(4, 720)
        cv.namedWindow(title, cv.WINDOW_NORMAL)
        cv.resizeWindow(title, 960, 540)
        while cv.getWindowProperty(title, cv.WND_PROP_VISIBLE) > 0:
            ok, frame = camera.read()
            if not ok:
                raise RuntimeError("Close any other app using the camera and retry")
            if first_frame:
                print("Camera ready. SPACE to capture, ESC to cancel.")
                first_frame = False
            box, msg = locate(frame)
            if box:
                x, y, n = square(frame, box)
                lab = measure(frame, box).astype(float)
                with redirect_stdout(StringIO()):
                    color = detect_color(frame[y:y+n, x:x+n])
                distances = [np.linalg.norm(lab-COLOR_REFERENCES[c]) for c in ("blue", "purple")]
                msg = f"{color} Lab {lab.astype(int)}  blue {distances[0]:.1f} purple {distances[1]:.1f}"
                cv.rectangle(frame, (x,y), (x+n,y+n), (0,255,100), 2)
                if start and time.monotonic() >= start:
                    rows.append((color, lab, distances))
                    if len(rows) == 20:
                        print("20 frames:", dict(Counter(r[0] for r in rows)))
                        print("Median Lab:", np.median([r[1] for r in rows], axis=0))
                        print("Median distances (blue, purple):", np.median([r[2] for r in rows], axis=0))
                        return
            elif start:
                rows.clear()
                start = time.monotonic()+1
            hint = f"Hold still {len(rows)}/20" if start else "SPACE to sample   ESC to quit"
            cv.rectangle(frame, (0,0), (frame.shape[1],86), (20,20,20), -1)
            for i, line in enumerate((hint, msg)):
                cv.putText(frame, line, (12,32+40*i), 0, .85, (255,255,255), 2)
            cv.imshow(title, frame)
            key = cv.waitKey(50) & 255
            if key == 27:
                break
            if key == 32 and box and not start:
                start = time.monotonic()+1
        print("Cancelled")
    finally:
        camera.release()
        cv.destroyAllWindows()


if __name__ == "__main__":
    main()
