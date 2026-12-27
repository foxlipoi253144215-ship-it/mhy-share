"""Fetch public CN game announcement feeds and upsert normalized events."""
import hashlib, json, os, re, sys, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta

BASE=os.getenv("SUPABASE_URL","").rstrip("/")
KEY=os.getenv("SUPABASE_SERVICE_ROLE_KEY","").strip()
GAMES={
 "gi":{"base":"https://hk4e-ann-api.mihoyo.com","path":"/common/hk4e_cn/announcement/api/getAnnList",
       "game":"hk4e","biz":"hk4e_cn","bundle":"hk4e_cn","uid":"100003872","level":"60","region":"cn_gf01","name":"原神"},
 "hsr":{"base":"https://hkrpg-ann-api.mihoyo.com","path":"/common/hkrpg_cn/announcement/api/getAnnList",
       "game":"hkrpg","biz":"hkrpg_cn","bundle":"hkrpg_cn","uid":"103128907","level":"70","region":"prod_gf_cn","name":"崩坏：星穹铁道"},
 "zzz":{"base":"https://announcement-api.mihoyo.com","path":"/common/nap_cn/announcement/api/getAnnList",
       "game":"nap","biz":"nap_cn","bundle":"nap_cn","uid":"10408661","level":"60","region":"prod_gf_cn","name":"绝区零"}
}
GLOBAL_EXCLUDES=("纪行","城募","无名勋礼","千星","幽境危战","七圣召唤","雅集","寻遗","新手","回归","常驻","礼包","周边","开售","上新","上架","签到","问卷","调研","声明","FAQ","攻略征集","激励计划","网页活动","微博","小红书","音乐","听歌")
HSR_EXCLUDES=("网页","回归","专题","展示页","跃迁","卡池","商城","上新","赛季","时装","开场好礼","更新说明","差分宇宙","货币战争","群星之旅")
ZZZ_PIC_EXCLUDES=("频段","商城","剧情","更新")

def die(msg):
 print("ERROR:",msg,file=sys.stderr); raise SystemExit(1)

def request_json(url):
 # Public announcement endpoints occasionally time out; retry independently per game.
 last_error=None
 for attempt in range(1,4):
  try:
   req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 MhyShareCalendar/1.0","Accept":"application/json"})
   with urllib.request.urlopen(req,timeout=40) as res:
    payload=json.loads(res.read().decode("utf-8"))
   if not isinstance(payload,dict) or payload.get("retcode") not in (0,"0") or not isinstance(payload.get("data"),dict):
    raise ValueError("announcement API returned an invalid response")
   if attempt>1: print(f"Announcement feed recovered on attempt {attempt}.")
   return payload["data"]
  except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError) as exc:
   last_error=exc
   if attempt<3:
    delay=5*attempt
    print(f"Announcement feed request failed (attempt {attempt}/3): {exc}; retrying in {delay}s.",file=sys.stderr)
    import time
    time.sleep(delay)
 raise RuntimeError(f"announcement feed failed after 3 attempts: {last_error}")

def api_url(g):
 params={"game":g["game"],"game_biz":g["biz"],"lang":"zh-cn","bundle_id":g["bundle"],
         "channel_id":"1","level":g["level"],"platform":"pc","region":g["region"],"uid":g["uid"]}
 return g["base"]+g["path"]+"?"+urllib.parse.urlencode(params)

def strip_html(s):
 return re.sub(r"\\s+"," ",re.sub(r"<[^>]*>"," ",str(s or ""))).strip()

def collect_entries(data,game):
 entries=[]
 if game!="hsr":
  for group in data.get("list",[]):
   for item in (group.get("list",[]) if isinstance(group,dict) else []):
    if isinstance(item,dict): entries.append((item,"list"))
 if game!="gi":
  for group in data.get("pic_list",[]):
   if not isinstance(group,dict): continue
   for typ in group.get("type_list",[]):
    if not isinstance(typ,dict): continue
    for item in typ.get("list",[]):
     if isinstance(item,dict): entries.append((item,"pic"))
 return entries

def is_candidate(game,item,source,title):
 tag=strip_html(item.get("tag_label",""))
 if game=="gi":
  return source=="list" and tag=="活动" and "活动" in title and "时限内完成" not in title and "上架" not in title and not re.search(r"」\\s*[：:][^」]*更新",title)
 if game=="hsr":
  return source=="pic" and not any(x in title for x in HSR_EXCLUDES)
 if source=="list":
  return tag=="活动公告" and "城募" not in title
 return "活动说明" in title and not any(x in title for x in ZZZ_PIC_EXCLUDES)

def iso_cn(value):
 raw=str(value or "").strip()
 try:
  dt=datetime.strptime(raw,"%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone(timedelta(hours=8)))
  return dt.isoformat()
 except ValueError:
  return None

def collect_game(game,g):
 data=request_json(api_url(g))
 if game in ("gi","zzz") and not isinstance(data.get("list"),list):
  raise ValueError("missing data.list")
 if game in ("hsr","zzz") and not isinstance(data.get("pic_list"),list):
  raise ValueError("missing data.pic_list")
 rows=[]; seen=set()
 for item,source in collect_entries(data,game):
  title=strip_html(item.get("title"))
  ann=item.get("ann_id")
  if not title or not str(ann or "").isdigit() or int(ann)<=0: continue
  activity_candidate=is_candidate(game,item,source,title)
  if not activity_candidate: continue
  if any(word.lower() in title.lower() for word in GLOBAL_EXCLUDES): continue
  if int(ann) in seen: continue
  start,end=iso_cn(item.get("start_time")),iso_cn(item.get("end_time"))
  if not start or not end: continue
  try:
   s,e=datetime.fromisoformat(start),datetime.fromisoformat(end)
   if e<=s or e-s>timedelta(days=90): continue
  except ValueError: continue
  if activity_candidate:
   match=re.search(r"「([^」]+)」",title)
   name=match.group(1).strip() if match else re.sub(r"\\s*活动(?:说明)?\\s*(?:[：:].*)?$","",title).strip()
   if name:
    rows.append({"id":f"{game}:{ann}","game_id":game,"name":name,"category":"活动",
     "start_at":start,"end_at":end,"description":title,
     "source_url":g["base"],"status":"verified","updated_at":datetime.now(timezone.utc).isoformat()})
  seen.add(int(ann))
 return rows


def collect_hsr_supplement():
 # Community-maintained, manually checked activity feed used only to fill gaps
 # in the official announcement feed. These rows remain pending for review.
 url="https://starrailassistant.top/api/v1/activity/sr.json"
 req=urllib.request.Request(url,headers={"User-Agent":"MhyShareCalendar/1.0","Accept":"application/json"})
 with urllib.request.urlopen(req,timeout=30) as response:
  payload=json.loads(response.read().decode("utf-8"))
 activities=payload.get("activities") if isinstance(payload,dict) else None
 if not isinstance(activities,list):
  raise ValueError("StarRailAssistant response has no activities array")
 rows=[]; seen=set()
 for item in activities:
  if not isinstance(item,dict): continue
  name=strip_html(item.get("name"))
  start_raw=str(item.get("startTime") or "").strip()
  end_raw=str(item.get("endTime") or "").strip()
  if not name or not start_raw or not end_raw: continue
  try:
   start_dt=datetime.fromisoformat(start_raw)
   end_dt=datetime.fromisoformat(end_raw)
   if start_dt.tzinfo is None: start_dt=start_dt.replace(tzinfo=timezone(timedelta(hours=8)))
   if end_dt.tzinfo is None: end_dt=end_dt.replace(tzinfo=timezone(timedelta(hours=8)))
   if end_dt<=start_dt or end_dt-start_dt>timedelta(days=90): continue
  except ValueError: continue
  start=start_dt.isoformat(); end=end_dt.isoformat()
  signature=(name,start,end)
  if signature in seen: continue
  seen.add(signature)
  stable=hashlib.sha1("|".join(signature).encode("utf-8")).hexdigest()[:20]
  rows.append({"id":f"hsr:sra:{stable}","game_id":"hsr","name":name,"category":"活动",
   "start_at":start,"end_at":end,"description":strip_html(item.get("description","")),
   "source_url":url,"status":"pending","updated_at":datetime.now(timezone.utc).isoformat()})
 return rows

def upsert(rows):
 if not rows:return
 req=urllib.request.Request(f"{BASE}/rest/v1/events?on_conflict=id",
  data=json.dumps(rows,ensure_ascii=False).encode(),method="POST",
  headers={"apikey":KEY,"Authorization":f"Bearer {KEY}","Content-Type":"application/json",
   "Prefer":"resolution=merge-duplicates,return=minimal"})
 with urllib.request.urlopen(req,timeout=30) as response: response.read()

def delete_pool_records():
 # Remove previously synced banner rows so the database contains activity records only.
 query=urllib.parse.urlencode({"category":"in.(角色卡池,装备卡池,武器卡池,光锥卡池,音擎卡池)"})
 req=urllib.request.Request(f"{BASE}/rest/v1/events?{query}",method="DELETE",
  headers={"apikey":KEY,"Authorization":f"Bearer {KEY}","Prefer":"return=minimal"})
 with urllib.request.urlopen(req,timeout=30) as response: response.read()

def main():
 if not BASE or not KEY: die("Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY secrets.")
 all_rows=[]; failed=[]
 for key,g in GAMES.items():
  try:
   rows=collect_game(key,g); all_rows.extend(rows)
   print(f"{g['name']}: collected {len(rows)} activity announcements")
  except Exception as exc:
   failed.append(f"{g['name']}: {exc}")
 if not all_rows and failed: die("All game feeds failed; no database changes. "+"; ".join(failed))
 # Supplement Star Rail only after the official feed has been collected.
 try:
  supplemental=collect_hsr_supplement()
  official_signatures={(r["game_id"],r["name"],r["start_at"],r["end_at"]) for r in all_rows}
  additions=[r for r in supplemental if (r["game_id"],r["name"],r["start_at"],r["end_at"]) not in official_signatures]
  all_rows.extend(additions)
  print(f"StarRailAssistant supplement: {len(supplemental)} candidates, {len(additions)} additional activities (pending verification).")
 except Exception as exc:
  print(f"WARN: StarRailAssistant supplement failed: {exc}",file=sys.stderr)
 upsert(all_rows)
 delete_pool_records()
 print(f"Database sync complete: {len(all_rows)} activity events; banner records removed.")
 if failed: print("WARNINGS: "+"; ".join(failed),file=sys.stderr)

if __name__=="__main__": main()
