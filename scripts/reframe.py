import cv2
import json
import sys
from pathlib import Path
import numpy as np

cap = cv2.VideoCapture(sys.argv[1])
if not cap.isOpened():
    raise RuntimeError("Cannot open input video")
w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
fps = cap.get(cv2.CAP_PROP_FPS) or 30
count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
centers = []
sampled = 0
for i in range(0, count, max(1, int(fps))):
    cap.set(cv2.CAP_PROP_POS_FRAMES, i)
    ok, frame = cap.read()
    if not ok:
        continue
    sampled += 1
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=6, minSize=(30,30))
    if len(faces):
        x,y,fw,fh = max(faces,key=lambda f:f[2]*f[3])
        centers.append(x+fw/2)
cap.release()
cw = max(2, int(min(w,h*9/16))//2*2)
ch = max(2, int(min(h,w*16/9))//2*2)
reliable = len(centers) >= max(2, sampled*0.4) and float(np.std(centers)) < w*0.12
center = float(np.median(centers)) if reliable else w/2
x = int(max(0,min(w-cw,center-cw/2)))//2*2
y = int((h-ch)/2)//2*2
crop = f"crop={cw}:{ch}:{x}:{y},scale=1080:1920,setsar=1"
Path("work/crop.txt").write_text(crop)
report = {"mode":"face" if reliable else "center","sampled_frames":sampled,"face_frames":len(centers),"crop":crop}
Path("output/reframe.json").write_text(json.dumps(report,indent=2))
print("Reframe:",report)
