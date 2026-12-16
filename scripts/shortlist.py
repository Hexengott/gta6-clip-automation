import json
import re
from collections import Counter
from pathlib import Path

clips = json.loads(Path("output/discovered_clips.json").read_text(encoding="utf-8"))
ranked = sorted(clips, key=lambda c: c["discovery_score"], reverse=True)
selected = []
counts = Counter()
seen = set()

def tokens(title):
    return set(re.findall(r"\w+", title.lower())) - {"the","a","and","der","die","das","ein","eine"}

def add(clip):
    if clip["id"] in seen or counts[clip["streamer"]] >= 1:
        return False
    words = tokens(clip["title"])
    for other in selected:
        previous = tokens(other["title"])
        if len(words & previous) >= 3 and len(words & previous)/max(1,len(words | previous)) >= .6:
            return False
    selected.append({**clip, "review_status":"pending_content_review",
                     "publication_status":"blocked_pending_permission_and_approval",
                     "selection_basis":"metadata_only"})
    seen.add(clip["id"])
    counts[clip["streamer"]] += 1
    return True

for lang in ("de","en"):
    for clip in ranked:
        if clip["language"] == lang:
            add(clip)
            if sum(c["language"] == lang for c in selected) >= 2:
                break
for clip in ranked:
    if len(selected) >= 5:
        break
    add(clip)

observations_path = Path("config/export_observations.json")
observations = {o["clip_id"]: o for o in json.loads(observations_path.read_text(encoding="utf-8"))["observations"]} if observations_path.exists() else {}
for clip in selected:
    observed = observations.get(clip["id"])
    clip["export_observation"] = observed
    clip["suggested_route"] = ("native_share_recheck" if observed and (observed["instagram_option"] or observed["tiktok_option"]) else "manual_export_check")
    clip["content_analysis_status"] = "awaiting_authorized_media"

Path("output/review_queue.json").write_text(json.dumps(selected, ensure_ascii=False, indent=2), encoding="utf-8")
lines = ["# Twitch review queue", "", "Metadata shortlist only. Content, export permission and approval remain unverified.", ""]
for i,c in enumerate(selected,1):
    title = c["title"].replace("\n"," ").replace("\r"," ")
    lines += [f"{i}. {c['language'].upper()} | {c['streamer']} | {title}", f"   {c['url']}", f"   Views: {c['views']} | Discovery score: {c['discovery_score']}", f"   Route: {c['suggested_route']}", ""]
Path("output/review_queue.md").write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines))
