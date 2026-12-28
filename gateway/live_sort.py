"""V11 wireless sorting. Default launcher permits preview and simulation only."""
import sys, time, secrets, struct, zlib, socket
from collections import deque
import numpy as np
import cv2 as cv
import wifi
from uploader import start_uploader, submit_record
from live_wifi import Edge, locate, square, text, QCameraInfo
from color_detector import detect_color
from collections import Counter

from heartbeat import start_heartbeat, update_state

class Link(Edge):
    def exchange(self,data=b'',op=6):
        self.seq+=1
        code=zlib.crc32(data) if data else 0x534f0000+op
        self.s.sendall(struct.pack('!III',self.seq,len(data),code)+data)
        r=self.f.readline(160).decode('ascii').split()
        if len(r)!=(11 if data else 7) or r[0]!=('R' if data else 'S') or int(r[1])!=self.seq:
            raise ConnectionError('Bad ESP32 response')
        return r[2:]
    def photo(self,roi):
        ok,j=cv.imencode('.jpg',cv.resize(roi,(256,256),interpolation=cv.INTER_AREA),[cv.IMWRITE_JPEG_QUALITY,92])
        if not ok or not 64<=len(j)<=48000:raise ValueError('Invalid JPEG')
        t=time.monotonic()
        r=self.exchange(j.tobytes())
        return r[0],int(r[1]),(time.monotonic()-t)*1000

def sample(view):
    return cv.resize(view,(96,54),interpolation=cv.INTER_AREA).astype(np.float32)

def matches(image,reference):
    if reference is None:return False
    delta=image-reference
    shift=np.median(delta,axis=(0,1))
    error=np.max(np.abs(delta-shift),axis=2)
    return np.max(np.abs(shift))<=32 and np.mean(error>30)<.045 and error.mean()<12

def parse_defects(bits):

    defects = []

    if bits & 1:
        defects.append("notch")

    if bits & 2:
        defects.append("spot")

    if bits & 4:
        defects.append("crease")

    return ",".join(defects) if defects else None

def live(edge,cap,allow):
    win='InspectFlow 11 | ESP32-S3'
    cv.namedWindow(win,cv.WINDOW_NORMAL)
    cv.resizeWindow(win,1120,650)
    keys=deque()
    buttons=[(12,170,'S  Simulate','s'),(181,371,'A  Arm','a'),(382,573,'Pause',' '),
             (584,912,'M  Removed / confirm','m'),(923,1108,'X  Stop','x')]
    def click(event,x,y,flags,unused):
        if event==cv.EVENT_LBUTTONUP and 589<=y<639:
            for a,b,_,key in buttons:
                if a<=x<b:keys.append(key)
    cv.setMouseCallback(win,click)
    reference=None
    boxes=deque(maxlen=3)
    clear=deque(maxlen=5)
    paused=False
    deadline=0
    note=''
    note_until=0
    totals={'LEFT':0,'RIGHT':0}
    state=edge.exchange(op=0)
    last_phase='OFF'
    scan_start = None
    defect_counts = Counter()
    color_counts = Counter()
    while cv.getWindowProperty(win,cv.WND_PROP_VISIBLE)>=1:
        ok,frame=cap.read()
        if not ok:raise RuntimeError('Camera disconnected')
        now=time.monotonic()
        box,reason=locate(frame)
        snap=sample(frame)
        empty=box is None and reason=='No clear outline'
        if empty:clear.append(snap)
        else:clear.clear()
        quiet=len(clear)==5 and all(matches(snap,a) for a in clear)
        if not box or (boxes and max(abs(a-b) for a,b in zip(box,boxes[0]))>10):boxes.clear()
        if box:boxes.append(box)
        stable=len(boxes)==3 and np.max(np.ptp(boxes,axis=0))<=10
        key=keys.popleft() if keys else ''
        mode,phase=state[:2]
        if key=='\x1b':break
        if key in ('x',' '):
            state=edge.exchange(op=0)
            deadline=0
            reference=None
            clear.clear()
            boxes.clear()
            stable=False
            if key==' ':paused=not paused
            else:paused=False
        elif key in ('s','a','y') and mode=='OFF' and not paused:
            note_until=now+2
            if not quiet:note='Clear tray first'
            elif key=='a' and allow:
                deadline=now+5
                note='Press Y to arm'
            elif key=='s' or (key=='y' and allow and deadline>now):
                reference=snap.copy()
                state=edge.exchange(op=1 if key=='s' else 2)
                deadline=note_until=0
            else:note='Motor locked'
        elif key=='m' and phase in ('JAM','CHECK'):
            if quiet and matches(snap,reference):
                state=edge.exchange(op=5)
            if state[1] in ('JAM','CHECK'):
                note='Clear then retry M'
                note_until=now+2
        if not quiet:deadline=0
        mode,phase=state[:2]
        result=None
        if not paused and stable and phase in ('OFF','READY','SCAN'):
            x,y,n=square(frame,box)
            roi = frame[y:y+n, x:x+n]
            result = edge.photo(roi)

            label, bits, ms = result

            if mode == 'AUTO' and phase in ('READY', 'SCAN'):

                if phase == 'READY':
                    defect_counts.clear()
                    color_counts.clear()

                if label != 'REVIEW':
                    color_counts[detect_color(roi)] += 1

                    if bits & 1:
                        defect_counts[1] += 1

                    if bits & 2:
                        defect_counts[2] += 1

                    if bits & 4:
                        defect_counts[4] += 1
            state=edge.exchange(op=6)
        else:
            vacant=empty and matches(snap,reference)
            state=edge.exchange(op=3 if vacant else 4)
        mode,phase,frames,hits,pwm=state
        update_state(True, mode)
        if phase != last_phase:

            if phase == 'SCAN':
                scan_start = time.monotonic()

            if phase in totals:
                totals[phase] += 1

                if mode == 'AUTO' and scan_start is not None:

                    process_time = round(
                        (time.monotonic() - scan_start) * 1000, 2
                    )

                    final_result = 'OK' if phase == 'LEFT' else 'NG'

                    # 多帧颜色投票
                    final_color = (
                        color_counts.most_common(1)[0][0]
                        if color_counts else "unknown"
                    )

                    # 多帧缺陷投票
                    final_bits = 0

                    for bit, count in defect_counts.items():
                        if count >= 2:
                            final_bits |= bit

                    # 确定最终缺陷类型
                    if final_result == "OK":
                        final_defect = None
                    else:
                        final_defect = parse_defects(final_bits) or "unknown"

                    # 异步上传
                    submit_record(
                        color=final_color,
                        result=final_result,
                        defect=final_defect,
                        process_time=process_time
                    )

                    scan_start = None

            print('EDGE', *state, flush=True)
            last_phase = phase
        if box:
            x,y,n=square(frame,box)
            cv.rectangle(frame,(x,y),(x+n-1,y+n-1),(255,209,85),2)
        view=np.full((650,1120,3),(32,25,18),np.uint8)
        view[60:546,:864]=cv.resize(frame,(864,486))
        green,red,amber,cyan=(133,226,67),(86,91,255),(70,197,255),(245,218,97)
        text(view,'INSPECTFLOW   /   WIRELESS SORTING',18,37,.71)
        text(view,'ESP32-S3    /    '+mode,880,37,.58,red if mode=='AUTO' else cyan)
        color=red if phase in ('RIGHT','JAM','CHECK') else green if phase in ('READY','LEFT') else amber
        text(view,'PAUSED' if paused else phase,883,114,1.12,color)
        hint={'OFF':'Preview only','CLEAR':'Clear tray','READY':'Place one card','SCAN':'Keep still',
              'LEFT':'OK  /  left','RIGHT':'NG  /  right','CENTER':'Centering','VERIFY':'Checking tray',
              'CHECK':'Remove, then M','JAM':'Clear jam, then M'}[phase]
        if paused:hint='Resume to preview'
        if now<note_until:hint=note
        if now<deadline:hint='Press Y to arm'
        text(view,hint,883,157,.55,amber)
        text(view,f'Frames {frames}   NG {hits}',883,206,.55)
        text(view,'CURRENT FRAME',883,263,.51,cyan)
        if result:
            label,bits,ms=result
            text(view,label,883,307,.89,green if label=='OK' else red)
            text(view,' '.join(v for k,v in [(1,'Cut'),(2,'Spot'),(4,'Fold')] if bits&k),883,343,.55)
            text(view,f'{ms:.0f} ms',883,382,.57)
        else:text(view,'--' if paused else reason,883,307,.49)
        text(view,'ROUTE COMMANDS',883,435,.5,cyan)
        text(view,f"Left {totals['LEFT']}   Right {totals['RIGHT']}",883,472,.55)
        text(view,'PWM '+('ON' if pwm=='1' else 'OFF'),883,522,.62)
        text(view,'ESC  Exit    |    Space  Pause / resume to preview    |    '+('Motor enabled by A then Y' if allow else 'Simulation only - motor locked'),17,574,.52)
        for a,b,title,k in buttons:
            if k==' ':title='Resume' if paused else 'Pause'
            if k=='a' and not allow:title='Motor locked'
            cv.rectangle(view,(a,589),(b-1,638),(62,48,36),-1)
            text(view,title,a+12,621,.56,red if k=='x' else cyan)
        cv.imshow(win,view)
        k=cv.waitKey(65 if result is None else 1)
        if k>=0:keys.append(chr(k&255).lower())

def reconnect(edge, max_retries=3):

    for attempt in range(max_retries):

        try:
            print(f"正在进行第 {attempt + 1} 次重连")

            edge.close()
            edge.open()

            print("ESP32 重新连接成功")
            return True

        except OSError as e:
            print("重连失败：", e)

            if attempt < max_retries - 1:
                time.sleep(2 ** attempt)

    print("已达到最大重连次数")
    return False

def main():
    ids=[i for i,c in enumerate(QCameraInfo.availableCameras()) if c.description()=='USB 2.0 Camera']
    if len(ids)!=1:raise RuntimeError('Expected one USB 2.0 Camera')
    key=secrets.token_hex(16).encode()
    edge=Link(*wifi.connect(key),key)
    cap=cv.VideoCapture(ids[0],cv.CAP_DSHOW)
    try:
        cap.set(3,1280)
        cap.set(4,720)
        if not cap.isOpened():raise RuntimeError('Camera busy')
        edge.open()

        start_uploader()
        start_heartbeat()

        allow_motor = sys.argv[1:] == ['--motor']

        while True:

            try:
                live(edge, cap, allow_motor)
                break

            except OSError as e:
                print("ESP32 通信异常：", e)

                update_state(False, "OFF")

                if not reconnect(edge):
                    print("无法恢复连接，退出程序")
                    break

                print("已恢复连接，请重新确认分拣状态")
    finally:
        update_state(False, "OFF")
        if edge.f:
            try:edge.exchange(op=0)
            except (OSError,ValueError):pass
        edge.close()
        cap.release()
        cv.destroyAllWindows()
if __name__=='__main__':main()
