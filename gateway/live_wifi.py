"""InspectFlow wireless preview. No image storage, servo commands or PC classification."""
import sys,time,socket,secrets,struct,zlib
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2 as cv
import numpy as np
import wifi
from capture_cards import locate,square
from PyQt5.QtMultimedia import QCameraInfo

class Edge:
    def __init__(self,addr,gw,key):
        self.addr,self.gw,self.key=addr,gw,key
        self.s=self.f=None
        self.seq=0
    def close(self):
        if self.f:self.f.close()
        if self.s:self.s.close()
        self.s=self.f=None
    def open(self):
        self.s=socket.create_connection((self.addr,8765),timeout=3,source_address=(self.gw,0))
        self.s.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        self.f=self.s.makefile('rb')
        self.s.sendall(self.key)
        if self.f.readline(64)!=b'EDGE9\n':raise ConnectionError('Handshake')
        print('TCP READY',flush=True)
    def inspect(self,roi):
        ok,j=cv.imencode('.jpg',cv.resize(roi,(256,256),interpolation=cv.INTER_AREA),[cv.IMWRITE_JPEG_QUALITY,92])
        if not ok or not 64<=len(j)<=48000:raise ValueError('JPEG')
        self.seq+=1
        packet=struct.pack('!III',self.seq,len(j),zlib.crc32(j))+j.tobytes()
        for attempt in range(2):
            try:
                if not self.s:self.open()
                t=time.monotonic()
                self.s.sendall(packet)
                r=self.f.readline(160).decode('ascii').split()
                elapsed=(time.monotonic()-t)*1000
                if len(r)!=11 or r[0]!='R' or int(r[1])!=self.seq or r[2] not in ('OK','NG','REVIEW'):
                    raise ConnectionError('Invalid response')
                return r[2],int(r[3]),(int(r[8])+int(r[9]))/1000,elapsed
            except (OSError,ValueError):
                self.close()
                if attempt:raise

def text(img,s,x,y,size=.58,color=(225,233,240)):
    cv.putText(img,s,(x,y),cv.FONT_HERSHEY_SIMPLEX,size,color,1 if size<.9 else 2,cv.LINE_AA)

def live(edge,cap,pool):
    win='InspectFlow  /  ESP32-S3  /  WiFi'
    cv.namedWindow(win,cv.WINDOW_NORMAL)
    cv.resizeWindow(win,1120,606)
    boxes=deque(maxlen=3)
    pending=last=None
    epoch=count=0
    paused=False
    delay=0
    status='Waiting for card'
    print('LIVE READY',flush=True)
    while cv.getWindowProperty(win,cv.WND_PROP_VISIBLE)>=1:
        ok,frame=cap.read()
        if not ok:raise RuntimeError('USB camera disconnected')
        now=time.monotonic()
        box,why=(None,'Paused') if paused else locate(frame)
        if not box or (boxes and max(abs(a-b) for a,b in zip(box,boxes[0]))>10):
            epoch+=1
            boxes.clear()
            last=None
        if box:boxes.append(box)
        stable=len(boxes)==3 and np.max(np.ptp(boxes,axis=0))<=10
        if not stable:last=None
        if pending and pending.done():
            try:
                result=pending.result()
                count+=1
                if count<=4 or count%50==0:print('LIVE',count,result,flush=True)
                if epoch==sent_epoch and stable and now-sent_at<1.5:
                    last=(result,thumb,now)
            except (OSError,ValueError) as e:
                print('RETRY',type(e).__name__,flush=True)
                last=None
                delay=now+1
            pending=None
        if last and now-last[2]>1.2:last=None
        status=why if not box else 'Hold still' if not stable else 'Checking...'
        if delay>now:status='WiFi retry'
        if box:
            x,y,n=square(frame,box)
            if stable and not pending and now>=delay:
                roi=frame[y:y+n,x:x+n].copy()
                thumb=cv.resize(roi,(206,206),interpolation=cv.INTER_AREA)
                sent_epoch,sent_at=epoch,now
                pending=pool.submit(edge.inspect,roi)
            cv.rectangle(frame,(x,y),(x+n-1,y+n-1),(255,209,85),2)
        view=np.full((606,1120,3),(32,25,18),np.uint8)
        view[60:546,:864]=cv.resize(frame,(864,486))
        text(view,'INSPECTFLOW   /   LIVE CAMERA',20,36,.69)
        text(view,'ESP32-S3   /   WIFI',884,36,.59,(245,218,97))
        if last:
            (state,bits,board,total),img,_=last
            color={'OK':(133,226,67),'NG':(80,85,255),'REVIEW':(60,185,255)}[state]
            text(view,state,886,116,1.35,color)
            reason=' + '.join(v for k,v in [(1,'Notch'),(2,'Spot'),(4,'Crease')] if bits&k)
            text(view,'Check position' if state=='REVIEW' else reason or 'No defect detected',886,153,.49,color)
            view[187:393,888:1094]=img
            text(view,'Inspected frame',888,418,.48)
            text(view,f'Board   {board:.0f} ms',888,478)
            text(view,f'Total    {total:.0f} ms',888,513)
        else:
            text(view,'PAUSED' if paused else 'WAIT',884,128,1.25,(60,195,255))
            text(view,status,885,173,.54)
        text(view,'SPACE   Pause / Resume       P   Camera settings       ESC   Exit',18,585)
        text(view,'SERVO OFF',910,585,.56)
        cv.imshow(win,view)
        key=cv.waitKey(1)&255
        if key==27:break
        if key==32:paused=not paused
        if key in (80,112):
            epoch+=1
            boxes.clear()
            last=None
            cap.set(cv.CAP_PROP_SETTINGS,1)

def main():
    ids=[i for i,c in enumerate(QCameraInfo.availableCameras()) if c.description()=='USB 2.0 Camera']
    if len(ids)!=1:raise RuntimeError('Expected one USB 2.0 Camera')
    key=secrets.token_hex(16).encode()
    edge=Edge(*wifi.connect(key),key)
    cap=cv.VideoCapture(ids[0],cv.CAP_DSHOW)
    try:
        cap.set(3,1280)
        cap.set(4,720)
        if not cap.isOpened():raise RuntimeError('Camera busy')
        edge.open()
        with ThreadPoolExecutor(max_workers=1) as pool:live(edge,cap,pool)
    finally:
        cap.release()
        edge.close()
        cv.destroyAllWindows()

if __name__=='__main__':main()
