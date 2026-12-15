import json
import math
import re
import subprocess
import sys
import wave
from pathlib import Path
import numpy as np
import whisper

source = sys.argv[1]
duration = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", source], text=True))
length = min(30.0, duration)
model = whisper.load_model("base", device="cpu")
result = model.transcribe(source, fp16=False, verbose=False)
segments = result["segments"]
subprocess.run(["ffmpeg", "-y", "-i", source, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", "work/audio.wav"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
with wave.open("work/audio.wav", "rb") as f:
    audio = np.frombuffer(f.readframes(f.getnframes()), dtype="<i2").astype(np.float32) / 32768
gta = re.compile(r"\b(gta|grand theft auto|rockstar|vice city|gameplay|roleplay)\b", re.I)
emotion = re.compile(r"\b(wow|crazy|insane|unbelievable|amazing|no way|oh my god|krass|wahnsinn|unglaublich)\b", re.I)
# Anchor candidates to actual audible speech, not arbitrary time windows.
frame = 1600
levels = np.array([np.sqrt(np.mean(audio[i:i+frame]**2)) for i in range(0,len(audio),frame)])
threshold = max(0.003, float(levels.max()) * 0.06) if len(levels) else 0.003
audible = np.flatnonzero(levels >= threshold) / 10.0
anchors = []
for s in segments:
    hits = audible[(audible >= max(0,s["start"]-0.5)) & (audible < s["end"])]
    if len(hits):
        anchors.append(max(0.0,float(hits[0])-0.5))
starts = sorted(set(anchors)) or [0.0]
rows = []
for start in starts:
    end = min(duration,start + length)
    # Trim trailing silence in speech-based clips.
    hits = audible[(audible >= start) & (audible < end)]
    if anchors and len(hits):
        end = min(end, float(hits[-1])+0.8)
    clip_length = max(0.1,end-start)
    active = [s for s in segments if s["end"] > start and s["start"] < end]
    words = " ".join(s["text"] for s in active)
    speech = min(1.0, sum(max(0,min(end,s["end"])-max(start,s["start"])) for s in active)/clip_length)
    samples = audio[int(start*16000):int(end*16000)]
    rms = float(np.sqrt(np.mean(samples**2))) if len(samples) else 0.0
    rows.append(dict(start=start,end=end,gta=min(1,len(gta.findall(words))/3),emotion=min(1,len(emotion.findall(words))/3),speech=speech,rms=rms, length=clip_length))
peak = max((r["rms"] for r in rows),default=0) or 1
for r in rows:
    r["score"] = .35*r["gta"]+.30*r["speech"]+.20*r["emotion"]+.15*r["rms"]/peak
best = max(rows,key=lambda r:r["score"])
Path("output").mkdir(exist_ok=True)
Path("output/highlight.json").write_text(json.dumps({"selected":best,"candidates":rows,"language":result["language"]},indent=2),encoding="utf-8")
Path("work/start.txt").write_text(str(best["start"]))
Path("work/length.txt").write_text(str(best["length"]))
print("Selected highlight:",best)
