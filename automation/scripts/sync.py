"""Import verified normalized feeds into Supabase."""
import json, os, sys, urllib.request
from datetime import datetime, timezone

BASE=os.getenv("SUPABASE_URL","").rstrip("/")
KEY=os.getenv("SUPABASE_SERVICE_ROLE_KEY","")
RAW=os.getenv("SOURCES_JSON","[]")

def die(message):
    print("ERROR:",message,file=sys.stderr); raise SystemExit(1)

def fetch_json(url):
    req=urllib.request.Request(url,headers={"User-Agent":"MhyShareCalendar/1.0"})
    with urllib.request.urlopen(req,timeout=25) as response:
        return json.loads(response.read().decode("utf-8"))

def upsert(table,rows):
    if not rows:return
    req=urllib.request.Request(f"{BASE}/rest/v1/{table}?on_conflict=id",
      data=json.dumps(rows,ensure_ascii=False).encode(),method="POST",
      headers={"apikey":KEY,"Authorization":f"Bearer {KEY}","Content-Type":"application/json",
      "Prefer":"resolution=merge-duplicates,return=minimal"})
    with urllib.request.urlopen(req,timeout=30) as response: response.read()

def main():
    if not BASE or not KEY: die("Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY secrets.")
    try:sources=json.loads(RAW)
    except json.JSONDecodeError as exc:die(f"SOURCES_JSON invalid JSON: {exc}")
    if not sources:die("No verified source adapters configured; no data changed.")
    events,versions=[],[]
    for source in sources:
        game,url=source.get("game"),source.get("url")
        if game not in ("gi","hsr","zzz") or not url:die(f"Invalid source configuration: {source!r}")
        payload=fetch_json(url)
        if not isinstance(payload,dict) or not isinstance(payload.get("events",[]),list) or not isinstance(payload.get("versions",[]),list):
            die(f"{game}: feed must contain events and versions arrays")
        stamp=datetime.now(timezone.utc).isoformat()
        for item in payload.get("events",[]):
            row=dict(item);row.update(game_id=game,updated_at=stamp)
            if not all(row.get(k) for k in ("id","name","category")):die(f"{game}: event missing id/name/category")
            if row.get("status") not in ("verified","pending","estimated"):die(f"{game}: invalid event status")
            events.append(row)
        for item in payload.get("versions",[]):
            row=dict(item);row.update(game_id=game,updated_at=stamp)
            if not all(row.get(k) for k in ("id","version")):die(f"{game}: version missing id/version")
            if row.get("status") not in ("verified","pending","estimated"):die(f"{game}: invalid version status")
            versions.append(row)
    upsert("events",events);upsert("versions",versions)
    print(f"Sync complete: {len(events)} events, {len(versions)} versions")

if __name__=="__main__":main()
