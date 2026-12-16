import json
import sys
import subprocess
from pathlib import Path
import whisper

source = sys.argv[1]
out = Path("output")
out.mkdir(exist_ok=True)
policy = json.loads(Path("config/review_policy.json").read_text())
probe = json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",source],text=True))
duration = float(probe["format"]["duration"])
result = whisper.load_model("base",device="cpu").transcribe(source,fp16=False,word_timestamps=True,verbose=False)
segments = result["segments"]
words = [w for s in segments for w in s.get("words",[])]
def stamp(t):
    ms = max(0,round(t*1000))
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"
groups = []
for word in words:
    if not groups or len(groups[-1]) >= 4 or word["start"]-groups[-1][-1]["end"] > .45 or groups[-1][-1]["word"].strip().endswith((".","!","?")):
        groups.append([])
    groups[-1].append(word)
srt = []
for i,g in enumerate(groups,1):
    start = g[0]["start"]
    end = max(start+.05,g[-1]["end"])
    srt.append(f"{i}\n{stamp(start)} --> {stamp(end)}\n{''.join(w['word'] for w in g).strip()}\n")
(out/"subtitles.srt").write_text("\n".join(srt),encoding="utf-8")
report = {"duration":duration,"language":result["language"],"transcript":result["text"],"segments":segments,"weights":policy["weights"],"scores":{k:None for k in policy["weights"]},"status":"awaiting_semantic_review","recommended_cut":None,"caption":None,"publication_approved":False}
(out/"review.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("Language:",result["language"],"Duration:",duration)
for s in segments:
    print(f"{s['start']:.2f} - {s['end']:.2f}: {s['text']}")
print("Semantic scores pending; no automatic cut or publication.")
