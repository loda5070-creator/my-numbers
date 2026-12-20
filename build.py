#!/usr/bin/env python3
# يبني index.html من template.html بجلب أرقام القنوات الحقيقية من يوتيوب.
import re, json, html, sys, os, time, urllib.request
from datetime import datetime, timezone, timedelta

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
CHANNELS = [
    {"name":"إثبات","handle":"@ithbat","id":"UCRLftcEYQ4trkl88lviZW2Q"},
    {"name":"Sealed in Sand","handle":"@SealedInSandHistory","id":"UClpUdG-gh5fd536X5DRmFJA"},
    {"name":"كيميا تالتة","handle":"@kimiatalta","id":"UCbRTPVVk89Zz8bF2tK0A9kQ"},
]
MONTHS = ["يناير","فبراير","مارس","أبريل","مايو","يونيو","يوليو","أغسطس","سبتمبر","أكتوبر","نوفمبر","ديسمبر"]

def get(url, tries=5):
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:
            last = e
            if attempt < tries - 1:
                time.sleep(2 + attempt * 4)
    raise RuntimeError(f"fetch failed {url}: {last}")

def num(s):
    if not s: return None
    m = re.search(r"([\d.,]+)\s*([KMB]?)\b", s)
    if not m: return None
    raw, suf = m.group(1), m.group(2).upper()
    mult = {"":1, "K":1_000, "M":1_000_000, "B":1_000_000_000}[suf]
    try:
        v = float(raw.replace(",", ""))
    except ValueError:
        return None
    return int(round(v * mult))

def about(cid):
    t = get(f"https://www.youtube.com/channel/{cid}/about")
    def g(p):
        m = re.search(p, t)
        return m.group(1) if m else None
    d = {"subs": num(g(r'"subscriberCountText":"([^"]*)"')),
         "views": num(g(r'"viewCountText":"([^"]*)"')),
         "videos": num(g(r'"videoCountText":"([^"]*)"'))}
    if d["views"] is None and d["videos"] is None:
        raise RuntimeError(f"about page gave no numbers for {cid}")
    return d

def rss(cid):
    x = get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
    out = []
    for e in re.findall(r"<entry>(.*?)</entry>", x, re.S):
        t = re.search(r"<title>(.*?)</title>", e, re.S)
        v = re.search(r'media:statistics views="(\d+)"', e)
        p = re.search(r"<published>(.*?)</published>", e)
        out.append({"title": html.unescape(t.group(1)) if t else None,
                    "views": int(v.group(1)) if v else None,
                    "published": p.group(1) if p else None})
    return out

def stamp():
    now = datetime.now(timezone.utc) + timedelta(hours=2)  # القاهرة UTC+2
    h = now.hour % 12 or 12
    ap = "ص" if now.hour < 12 else "م"
    return f"{now.day} {MONTHS[now.month-1]} {now.year}، {h}:{now.minute:02d} {ap}"

def previous_channels(path):
    """أرقام آخر بناء ناجح، عشان لو يوتيوب رفض طلب نكمل بأرقام قديمة بدل ما البناء يفشل."""
    try:
        h = open(path, encoding="utf-8").read()
        m = re.search(r"const CHANNELS = (\[.*?\]);\s*\nconst SNAPSHOT_AT", h, re.S)
        if not m:
            return {}
        return {c["name"]: c for c in json.loads(m.group(1))}
    except Exception:
        return {}

def main():
    here = os.path.dirname(os.path.abspath(__file__))
    prev = previous_channels(os.path.join(here, "index.html"))
    data = []
    for c in CHANNELS:
        old = prev.get(c["name"], {})
        stale = False
        try:
            a = about(c["id"])
        except Exception as e:
            if not old:
                raise
            a = {"subs": old.get("subs"), "views": old.get("views"), "videos": old.get("videos")}
            stale = True
        try:
            r = rss(c["id"])
            if not r:
                raise RuntimeError(f"empty feed for {c['id']}")
        except Exception as e:
            if not old:
                raise
            r = []
            stale = True
        all_views = [v["views"] for v in r if v["views"] is not None]
        avg_list = all_views[:10]
        latest = r[0] if r else {}
        total = a["views"]
        if all_views and a["videos"] and len(r) == a["videos"]:
            total = sum(all_views)
        data.append({
            "name": c["name"], "handle": c["handle"],
            "subs": a["subs"], "views": total, "videos": a["videos"],
            "latest_title": latest.get("title", old.get("latest_title")),
            "latest_views": latest.get("views", old.get("latest_views")),
            "latest_date": (latest.get("published") or old.get("latest_date") or "")[:10],
            "avg": round(sum(avg_list)/len(avg_list)) if avg_list else old.get("avg"),
            "avg_n": len(avg_list) if avg_list else old.get("avg_n"),
            "stale": stale,
        })
    tpl = open(os.path.join(here, "template.html"), encoding="utf-8").read()
    js = json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")
    iso = (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%S+02:00")
    out = (tpl.replace("__DATA__", js)
              .replace("__UPDATED__", stamp())
              .replace("__ISO__", iso))
    open(os.path.join(here, "index.html"), "w", encoding="utf-8").write(out)
    print("built", stamp(), [(d["name"], d["subs"], d["views"], d["videos"], d["latest_views"], d["avg"]) for d in data])

if __name__ == "__main__":
    main()
