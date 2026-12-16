
import os
import json
import urllib.request
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

CLIENT_ID = os.environ["TWITCH_CLIENT_ID"]
CLIENT_SECRET = os.environ["TWITCH_CLIENT_SECRET"]

with open("config/sources.json", encoding="utf-8") as f:
    config = json.load(f)

def request_json(url, headers=None, data=None):
    req = urllib.request.Request(
        url, headers=headers or {}, data=data
    )
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.load(response)

# Twitch App Access Token automatisch anfordern
token_data = urllib.parse.urlencode({
    "client_id": CLIENT_ID,
    "client_secret": CLIENT_SECRET,
    "grant_type": "client_credentials"
}).encode()

token = request_json(
    "https://id.twitch.tv/oauth2/token",
    data=token_data
)["access_token"]

headers = {
    "Client-Id": CLIENT_ID,
    "Authorization": f"Bearer {token}"
}

now = datetime.now(timezone.utc)
start = now - timedelta(hours=24)

def utc_string(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

def helix(endpoint, params):
    return request_json("https://api.twitch.tv/helix/" + endpoint + "?" + urllib.parse.urlencode(params), headers)["data"]

languages = set(config.get("languages", ["de", "en"]))
settings = config.get("discovery", {})
categories = helix("games/top", {"first": settings.get("top_categories", 20)})
category_names = {g["id"]: g["name"] for g in categories}
excluded = set(settings.get("excluded_categories", []))
sources = {}
for lang in sorted(languages):
    streams = helix("streams", {"language": lang, "first": settings.get("active_streamers_per_language", 25)})
    for stream in streams:
        if stream.get("game_name") in excluded:
            continue
        sources[stream["user_id"]] = {"username": stream["user_login"], "permission": False}
for streamer in config.get("streamers", []):
    users = helix("users", {"login": streamer["username"]})
    if users:
        sources[users[0]["id"]] = streamer

results = {}
def collect(selector, source):
    clips = helix("clips", {**selector, "started_at": utc_string(start), "ended_at": utc_string(now), "first": settings.get("clips_per_source", 50)})
    for clip in clips:
        if clip.get("language") not in languages:
            continue
        if clip["view_count"] < settings.get("minimum_views", 10):
            continue
        if category_names.get(clip.get("game_id")) in excluded:
            continue
        if config.get("keywords") and not any(k.lower() in clip["title"].lower() for k in config["keywords"]):
            continue
        created = datetime.fromisoformat(clip["created_at"].replace("Z", "+00:00"))
        hours = max(1, (now-created).total_seconds()/3600)
        views = clip["view_count"]
        results[clip["id"]] = {
            "id": clip["id"], "title": clip["title"], "url": clip["url"],
            "streamer": clip.get("broadcaster_name"), "views": views,
            "created_at": clip["created_at"], "game_id": clip.get("game_id"),
            "category": category_names.get(clip.get("game_id")),
            "language": clip.get("language"), "duration": clip.get("duration"),
            "views_per_hour": round(views/hours, 2),
            "discovery_score": round(views/(hours**0.5), 2),
            "permission": bool(sources.get(clip.get("broadcaster_id"), {}).get("permission", False)),
            "export_status": "unverified", "source": source
        }

for game in categories:
    if game["name"] not in excluded:
        collect({"game_id": game["id"]}, "top_category")
for broadcaster_id in sources:
    collect({"broadcaster_id": broadcaster_id}, "active_or_configured_streamer")

ranked = sorted(results.values(), key=lambda item: item["discovery_score"], reverse=True)
# Keep separate language shortlists so one audience does not crowd out the other.
limit = settings.get("shortlist_per_language", 15)
shortlist = []
for lang in sorted(languages):
    shortlist.extend([item for item in ranked if item["language"] == lang][:limit])
shortlist.sort(key=lambda item: item["discovery_score"], reverse=True)
Path("output").mkdir(exist_ok=True)
Path("output/discovered_clips.json").write_text(json.dumps(shortlist, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"{len(ranked)} candidates; {len(shortlist)} shortlisted")
for lang in sorted(languages):
    print(lang, sum(item["language"] == lang for item in shortlist))
for clip in shortlist:
    print(clip["language"], clip["discovery_score"], clip["title"], clip["url"])
