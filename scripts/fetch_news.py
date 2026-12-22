# -*- coding: utf-8 -*-
"""Fetch registration-related Persian news into news.json."""
import json, re, time, html
import urllib.request, urllib.parse
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

REG = ["ثبت نام", "ثبتنام", "نام نویسی", "فروش فوق العاده", "پیش فروش", "قرعه کشی",
       "متقاضی", "مهلت", "آغاز فروش", "طرح فروش", "دریافت کارت", "درخواست", "تمدید"]
SERVICE = ["سامانه", "واریز", "وام", "کالابرگ", "یارانه", "سهام عدالت", "آزمون",
           "کنکور", "مسکن", "سجام", "ثنا", "گذرنامه", "کارت ملی", "کارت سوخت",
           "اظهارنامه", "صیاد", "بیمه", "پلاک"]


def norm(s):
    s = s.replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ")
    return re.sub(r"\s+", " ", s).strip()


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read()


def parse(data, topic):
    out = []
    for it in ET.fromstring(data).iter("item"):
        title = html.unescape((it.findtext("title") or "").strip())
        link = (it.findtext("link") or "").strip()
        source = (it.findtext("source") or "").strip()
        if source and title.endswith(" - " + source):
            title = title[: -len(source) - 3].strip()
        try:
            date = int(parsedate_to_datetime(it.findtext("pubDate")).timestamp() * 1000)
        except Exception:
            continue
        if title and link.startswith("http"):
            out.append({"t": title, "l": link, "s": source, "d": date, "k": topic})
    return out


def select(items, cfg, now):
    oldest = now - cfg.get("max_age_days", 14) * 86400000
    bad = [norm(w) for w in cfg.get("exclude", [])]
    blocked = cfg.get("block_sources", [])
    seen, count, result = set(), {}, []
    for n in items:
        t = norm(n["t"])
        n["r"] = any(w in t for w in REG)
    items.sort(key=lambda n: (n["r"], n["d"]), reverse=True)
    for n in items:
        t = norm(n["t"])
        key = re.sub(r"\W", "", t)
        if (n["d"] < oldest or key in seen or n["s"] in blocked
                or any(w in t for w in bad)
                or not (n["r"] or any(w in t for w in SERVICE))
                or count.get(n["k"], 0) >= cfg.get("per_topic", 10)):
            continue
        seen.add(key)
        count[n["k"]] = count.get(n["k"], 0) + 1
        result.append(n)
    result.sort(key=lambda n: (n["r"], n["d"]), reverse=True)
    return result[: cfg.get("max_items", 70)]


def main():
    with open("news-config.json", encoding="utf-8") as f:
        cfg = json.load(f)
    items, ok = [], 0
    for q in cfg.get("queries", []):
        query = "%s when:%dd" % (q["q"], cfg.get("window_days", 10))
        url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
            {"q": query, "hl": "fa", "gl": "IR", "ceid": "IR:fa"})
        try:
            items += parse(get(url), q["k"])
            ok += 1
        except Exception as e:
            print("failed:", q["q"], e)
        time.sleep(1)
    now = int(time.time() * 1000)
    result = select(items, cfg, now)
    print("queries ok:", ok, "news:", len(result))
    if not result:
        raise SystemExit("no news received, news.json was not changed")
    with open("news.json", "w", encoding="utf-8") as f:
        json.dump({"updated": now, "items": result}, f, ensure_ascii=False)


if __name__ == "__main__":
    main()
