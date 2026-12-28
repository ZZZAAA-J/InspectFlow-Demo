"""Single paper disc capture. Run python capture_cards.py 1 purple."""
import argparse
from pathlib import Path
import re
import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parent / "card_dataset"
DEFECTS = dict(s="small_notch", l="large_notch", d="stain", c="crease", m="mixed")
TITLE = "Card capture | Esc: exit"
# Slots 07, 08, 09, 10 in the seven-colour handoff, rows A-G.
PLAN = dict(blue="ldcm", green="dcml", orange="sdcm", pink="scmd",
            mint="scml", skyblue="slmc", cream="ldms")


def candidates(img):
    # Separate the paper from the tray by colour even if the edge has gaps.
    small = cv.resize(img, None, fx=.5, fy=.5, interpolation=cv.INTER_AREA)
    channels = cv.split(small)
    plane = max(channels, key=np.std)
    cut, mask = cv.threshold(plane, 0, 255, cv.THRESH_BINARY | cv.THRESH_OTSU)
    if cv.countNonZero(mask[:, :12]) + cv.countNonZero(mask[:, -12:]) > 12*len(mask):
        mask = cv.bitwise_not(mask)
    if 0 < np.mean(mask) < 255 and abs(cv.mean(plane,mask)[0] - cv.mean(plane,cv.bitwise_not(mask))[0]) > 24:
        kernel = np.ones((5,5),np.uint8)
        mask = cv.morphologyEx(mask, cv.MORPH_OPEN, kernel)
        mask = cv.morphologyEx(mask, cv.MORPH_CLOSE, kernel)
        yield cv.resize(mask, (img.shape[1],720), interpolation=cv.INTER_NEAREST)
    for low, high in [(18, 48), (7, 19)]:
        yield cv.morphologyEx(cv.Canny(img, low, high), cv.MORPH_CLOSE, np.ones((9,9),np.uint8))


def locate(frame):
    """Return bounding box of one complete disc, retaining the actual damaged edge."""
    h, w = frame.shape[:2]
    k = 720 / h
    img = cv.resize(frame, (round(w*k), 720), interpolation=cv.INTER_AREA)
    img = cv.GaussianBlur(img, (9, 9), 2)
    for edges in candidates(img):
        boxes = []
        for contour in cv.findContours(edges, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0]:
            x, y, a, b = cv.boundingRect(contour)
            if min(a,b) < 260 or not .72 < a/b < 1.38:
                continue
            area = cv.contourArea(contour)
            if not .48 < area/(a*b) < .91 or area < .72*cv.contourArea(cv.convexHull(contour)):
                continue
            boxes.append((x,y,a,b))
        if len(boxes) > 1:
            return None, "Multiple cards"
        if boxes:
            x,y,a,b = boxes[0]
            if min(x,y,img.shape[1]-x-a,720-y-b) < 14:
                return None, "Too close to edge"
            return tuple(round(v/k) for v in boxes[0]), "OK"
    return None, "No clear outline"


class Tracker:
    def __init__(self):
        self.last = None
        self.misses = 0

    def update(self, box, status):
        if box is None:
            self.misses += 1
            if self.misses > 4 or status != "No clear outline":
                self.last = None
            return self.last
        self.misses = 0
        if self.last and max(abs(a-b) for a,b in zip(box,self.last)) <= min(box[2:])*.04:
            box = tuple(a if abs(a-b)<=3 else round(.6*a+.4*b) for a,b in zip(self.last,box))
        self.last = box
        return box


def square(frame, box):
    # Shift inside the frame if necessary. No masks or resizing.
    x,y,a,b = box
    h,w = frame.shape[:2]
    size = min(round(max(a,b)*1.14), h, w)
    x = max(0,min(w-size,x+(a-size)//2))
    y = max(0,min(h-size,y+(b-size)//2))
    return x,y,size


def group(slot):
    return "train" if slot <= 4 else "val" if slot in (5,10) else "test"


def records(root, color, slot):
    prefix = f"{color}_{slot:02d}_"
    paths = sorted((root/"roi").glob(f"*/*/{prefix}*.png"))
    raw = sorted((root/"raw").glob(f"*/*/{prefix}*.png"))
    if ([p.relative_to(root/"roi") for p in paths] !=
            [p.relative_to(root/"raw") for p in raw]):
        raise ValueError("Unpaired raw/ROI files: " + prefix)
    classes = {p.parent.name for p in paths}
    if len(classes)>1 or any(p.parent.parent.name != group(slot) for p in paths):
        raise ValueError("Conflicting labels or splits: " + prefix)
    if len(paths)>8 or any(p.name != f"{prefix}{i:03d}.png" for i,p in enumerate(paths,1)):
        raise ValueError("Check frame numbering: " + prefix)
    return next(iter(classes), "good" if slot<=6 else ""), len(paths)


def selection(root, color, slot):
    label,count=records(root,color,slot)
    if not label and color in PLAN:
        label=DEFECTS[PLAN[color][slot-7]]
    return label,count


def save(root, frame, box, color, slot, label):
    old, count = records(root,color,slot)
    if (old and old!=label) or (slot>=7 and label not in DEFECTS.values()):
        raise ValueError("Label conflicts with card ID")
    if count>=8:
        raise ValueError("Card already complete")
    x,y,n = square(frame,box)
    sub = Path(group(slot))/label
    dirs = [root/t/sub for t in ("raw","roi")]
    for folder in dirs:
        folder.mkdir(parents=True,exist_ok=True)
    i = count+1
    name = f"{color}_{slot:02d}_{i:03d}.png"
    for folder,img in zip(dirs,(frame,frame[y:y+n,x:x+n])):
        ok, data = cv.imencode(".png",img)
        if not ok:
            raise RuntimeError("PNG encode failed")
        with (folder/name).open("xb") as out:
            out.write(data.tobytes())
    return name


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("camera",type=int)
    p.add_argument("color",type=str.lower,help="Unique color code, e.g. purple")
    args=p.parse_args()
    color=args.color
    if not re.fullmatch("[a-z0-9-]{1,24}",color):
        p.error("Use English letters, digits or hyphens for color.")
    cap=cv.VideoCapture(args.camera,cv.CAP_DSHOW)
    try:
        if not cap.isOpened():
            raise SystemExit("Camera unavailable. Close other camera apps or change index.")
        cap.set(cv.CAP_PROP_FRAME_WIDTH,1280)
        cap.set(cv.CAP_PROP_FRAME_HEIGHT,720)
        counts=[records(ROOT,color,j)[1] for j in range(1,11)]
        slot=next((j for j,v in enumerate(counts,1) if v<8),1)
        label,count=selection(ROOT,color,slot)
        msg="Check ID and label"
        progress=sum(counts)
        total=sum(1 for _ in (ROOT/"roi").glob("*/*/*.png"))
        tracker = Tracker()
        while True:
            ok,frame=cap.read()
            if not ok:
                raise SystemExit("Camera read failed")
            box,status=locate(frame)
            preview=tracker.update(box,status)
            view=frame.copy()
            if preview:
                x,y,n=square(frame,preview)
                cv.rectangle(view,(x,y),(x+n-1,y+n-1),(0,255,0) if box else (0,200,255),2)
            lines=[f"{color} #{slot:02d} | {group(slot)} / {label or 'choose defect'} | {count}/8 | color {progress}/80 | total {total} | {status}",
                   "1-9,0: card ID | S: small  L: large  D: stain  C: crease  M: mixed",
                   "Space: save   P: settings   Esc: quit   | "+msg]
            for j,line in enumerate(lines):
                pos=(8,23+26*j)
                for thick,col in [(4,(0,0,0)),(1,(255,255,255))]:
                    cv.putText(view,line,pos,cv.FONT_HERSHEY_SIMPLEX,.59,col,thick,cv.LINE_AA)
            cv.imshow(TITLE,view)
            key=cv.waitKey(15)&255
            if key==27 or cv.getWindowProperty(TITLE,cv.WND_PROP_VISIBLE)<1:
                break
            ch=chr(key).lower()
            if ch in "0123456789":
                slot=int(ch) or 10
                label,count=selection(ROOT,color,slot)
                msg="ID selected"
            elif ch=="p":
                cap.set(cv.CAP_PROP_SETTINGS,1)
            elif ch in DEFECTS:
                if slot<=6 or count:
                    msg="Label locked for this ID"
                else:
                    label=DEFECTS[ch]
                    msg="Label selected"
            elif key==32:
                if not box:
                    msg="Skipped: "+status
                elif not label:
                    msg="Choose defect first"
                elif count>=8:
                    msg="Done. Select next ID"
                else:
                    msg="Saved "+save(ROOT,frame,preview,color,slot,label)
                    print(msg,flush=True)
                    count+=1
                    progress+=1
                    total+=1
    finally:
        cap.release()
        cv.destroyAllWindows()


if __name__=="__main__":
    main()
