#!/usr/bin/env python3
"""Today's major world news for news.html -> news.json.

Pulls RSS from outlets in many regions and fields, groups headlines about the
same story, and ranks a story by how many outlets and regions cover it, so the
page can show what the whole world is talking about and how each side frames it.
Run by .github/workflows/news.yml.
"""
import email.utils
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

UA = "Mozilla/5.0 (compatible; durham-what-to-wear news)"
# name, region, field ("" = classify by keywords), url
FEEDS = [
    ("BBC", "英国", "", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("BBC Business", "英国", "经济", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ("BBC Science", "英国", "", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml"),
    ("BBC Tech", "英国", "科技", "https://feeds.bbci.co.uk/news/technology/rss.xml"),
    ("BBC Sport", "英国", "体育", "https://feeds.bbci.co.uk/sport/rss.xml"),
    ("Financial Times", "英国", "", "https://www.ft.com/world?format=rss"),
    ("The Economist", "英国", "", "https://www.economist.com/international/rss.xml"),
    ("The Guardian", "英国", "", "https://www.theguardian.com/world/rss"),
    ("NPR", "美国", "", "https://feeds.npr.org/1004/rss.xml"),
    ("CNBC", "美国", "经济", "https://www.cnbc.com/id/100727362/device/rss/rss.html"),
    ("Ars Technica", "美国", "科技", "https://feeds.arstechnica.com/arstechnica/index"),
    ("The Verge", "美国", "科技", "https://www.theverge.com/rss/index.xml"),
    ("DW", "德国", "", "https://rss.dw.com/rdf/rss-en-all"),
    ("France 24", "法国", "", "https://www.france24.com/en/rss"),
    ("Meduza", "俄罗斯（独立媒体）", "", "https://meduza.io/rss/en/all"),
    ("Kyiv Independent", "乌克兰", "", "https://kyivindependent.com/news-archive/rss/"),
    ("Al Jazeera", "卡塔尔", "", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("Times of Israel", "以色列", "", "https://www.timesofisrael.com/feed/"),
    ("Africanews", "非洲", "", "https://www.africanews.com/feed/rss"),
    ("MercoPress", "南美", "", "https://en.mercopress.com/rss/"),
    ("The Hindu", "印度", "", "https://www.thehindu.com/news/international/feeder/default.rss"),
    ("CNA", "新加坡", "", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml"),
    ("SCMP", "香港", "", "https://www.scmp.com/rss/91/feed"),
    ("Yonhap", "韩国", "", "https://en.yna.co.kr/RSS/news.xml"),
    ("ABC Australia", "澳大利亚", "", "https://www.abc.net.au/news/feed/51120/rss.xml"),
    ("Xinhua", "中国（官方）", "", "http://www.xinhuanet.com/english/rss/worldrss.xml"),
    ("CGTN", "中国（官方）", "", "https://www.cgtn.com/subscribe/rss/section/world.xml"),
    ("BBC 中文", "中文", "", "https://feeds.bbci.co.uk/zhongwen/simp/rss.xml"),
    ("RFI 中文", "中文", "", "https://www.rfi.fr/cn/rss"),
    ("UN News", "联合国", "", "https://news.un.org/feed/subscribe/en/news/all/rss.xml"),
    ("WHO", "联合国", "健康", "https://www.who.int/rss-feeds/news-english.xml"),
    ("Nature", "科学期刊", "科学", "https://www.nature.com/nature.rss"),
    ("ScienceDaily", "科学期刊", "科学", "https://www.sciencedaily.com/rss/top.xml"),
]

FIELDS = [  # checked in order; first match wins
    ("体育", r"\b(football|soccer|premier league|cricket|tennis|nba|nfl|f1|formula one|grand prix|olympic|world cup|match|goal|championship|coach|striker|rugby|golf|serie a|la liga|bundesliga|champions league|club|league|verstappen|race|draw with|wins? title)\b|体育|足球|比赛"),
    ("国际", r"\b(war|military|troops|army|missile|strikes?|attacks?|killed|kills|dead|death toll|shooting|election|vote|voting|senate|parliament|protests?|ceasefire|sanctions|president|prime minister|coup|hostages?|refugees?|migrants?|police|court|execut\w+)\b|战争|袭击|选举|总统|抗议"),
    ("健康", r"\b(health|disease|virus|outbreak|vaccine|cancer|hospital|patients|medical|drug|mpox|ebola|measles|malaria|covid|flu|nhs|mental health)\b|疫情|病毒|疫苗|健康|医院"),
    ("气候环境", r"\b(climate|emissions?|carbon|wildfire|flood(s|ing)?|drought|heatwave|hurricane|typhoon|cyclone|earthquake|storm|cop3\d|biodiversity|pollution|glacier|weather)\b|气候|地震|洪水|台风|环境"),
    ("科技", r"\b(ai|artificial intelligence|openai|anthropic|google|apple|microsoft|meta|nvidia|chip(s|maker)?|semiconductor|tech|software|cyber|hack(ers?|ed)?|robot|smartphone|crypto|bitcoin|startup|spacex|satellite)\b|人工智能|芯片|科技"),
    ("科学", r"\b(scientists?|study|research(ers)?|space|nasa|telescope|planet|species|fossil|physics|genome|astronomers?|mars|moon)\b|科学|研究|太空"),
    ("经济", r"\b(economy|economic|inflation|interest rates?|central bank|fed|ecb|stocks?|markets?|shares|tariffs?|trade|gdp|recession|oil prices?|bank|budget|tax(es)?|jobs|unemployment|investors?|ipo|earnings|exports?|imports?)\b|经济|关税|股市|通胀|贸易"),
    ("文化", r"\b(film|movie|music|album|art|museum|book|novel|festival|award|oscars?|grammy|actor|actress|singer|celebrity|fashion|heritage)\b|电影|音乐|文化|艺术"),
]
STOP = set("""a an the of to in on for and or but with from by at as is are was were be been has have had it its this that these those
after before over under into about amid against says said say new news more than up down out off not no will would could can may might
who what when where why how his her their they them he she we you our your us top latest live update updates first last year years day days
week weeks one two three four five six people man woman men women world global report reports amid just also back again still very
told calls call make makes made take takes get gets set sets show shows government minister president leader country countries state
video watch analysis opinion explained here""".split())


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    return re.sub(r"\s+", " ", s).strip()


def local(tag):
    return tag.rsplit("}", 1)[-1]


def parse(feed, xml):
    name, region, field, _ = feed
    out = []
    root = ET.fromstring(xml)
    for it in root.iter():
        if local(it.tag) not in ("item", "entry"):
            continue
        f = {local(c.tag): c for c in it}
        title = clean(f["title"].text if "title" in f else "")
        link = (f["link"].text or f["link"].get("href") or "").strip() if "link" in f else ""
        when = None
        for k in ("pubDate", "date", "published", "updated"):
            if k in f and f[k].text:
                try:
                    when = email.utils.parsedate_to_datetime(f[k].text)
                except Exception:
                    try:
                        when = datetime.fromisoformat(f[k].text.strip().replace("Z", "+00:00"))
                    except Exception:
                        pass
                if when:
                    break
        if not title or not link or not when:
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        d = next((f[k] for k in ("description", "summary", "encoded") if k in f), None)
        desc = clean(d.text if d is not None else "")
        out.append({"title": title, "link": link, "source": name, "region": region, "feedField": field,
                    "date": when.astimezone(timezone.utc).isoformat(timespec="minutes"), "summary": desc[:280]})
    return out


def field_of(it, use_feed=True):
    if use_feed and it["feedField"]:
        return it["feedField"]
    for text in (it["title"], it["summary"]):  # the headline decides; the summary only if the headline says nothing
        for name, rx in FIELDS:
            if re.search(rx, text, re.I):
                return name
    return "国际"


def tokens(title):
    words = re.findall(r"[A-Za-z][A-Za-z'\-]+|\d{3,}", title)
    out = set()
    for w in words:
        lw = w.lower().strip("'-").removesuffix("'s")
        if len(lw) < 3 or lw in STOP:
            continue
        out.add(lw[:7])  # crude stem: tariff/tariffs, strike/strikes
    return out


def main(path):
    items, errors = [], []
    with ThreadPoolExecutor(10) as ex:
        futs = {ex.submit(get, f[3]): f for f in FEEDS}
        for fut, f in futs.items():
            try:
                items += parse(f, fut.result())
            except Exception as e:
                errors.append(f"{f[0]}: {type(e).__name__}")

    now = datetime.now(timezone.utc)
    items = [i for i in items if now - timedelta(hours=30) <= datetime.fromisoformat(i["date"]) <= now + timedelta(hours=2)]
    seen, uniq = set(), []
    for i in sorted(items, key=lambda x: x["date"], reverse=True):
        k = (i["source"], i["title"].lower())
        if k not in seen:
            seen.add(k)
            i["field"] = field_of(i)
            i["tok"] = tokens(i["title"] + " " + i["summary"][:120])
            uniq.append(i)

    # group headlines about the same story: share >= 3 significant words (or 2 if both are rare names)
    clusters = []
    for i in uniq:
        best, score = None, 0
        for c in clusters:
            shared = len(i["tok"] & c["tok"])
            j = shared / (len(i["tok"] | c["tok"]) or 1)
            if shared >= 3 and j >= 0.12 and shared > score:
                best, score = c, shared
        if best:
            best["items"].append(i)
            best["tok"] = best["tok"] | i["tok"] if len(best["items"]) < 4 else best["tok"]
        else:
            clusters.append({"items": [i], "tok": set(i["tok"])})

    stories = []
    for c in clusters:
        its = c["items"]
        sources = {x["source"].split(" ")[0] for x in its}
        regions = {x["region"] for x in its}
        lead = max(its, key=lambda x: (len(x["summary"]) > 40, x["region"] != "中文", -len(x["title"])))
        fields = [x["field"] for x in its] if len(its) == 1 else [field_of(x, False) for x in its]
        field = max(set(fields), key=fields.count)
        if field == "国际" and any(f != "国际" for f in fields):
            field = next(f for f in fields if f != "国际")
        per_source = {}
        for x in sorted(its, key=lambda x: x["date"]):
            per_source.setdefault(x["source"], x)
        stories.append({
            "title": lead["title"], "summary": lead["summary"], "link": lead["link"], "source": lead["source"],
            "region": lead["region"], "field": field, "date": max(x["date"] for x in its),
            "nSources": len(sources), "regions": sorted(regions),
            "score": len(sources) + 1.5 * len(regions),
            "coverage": [{k: x[k] for k in ("title", "link", "source", "region")} for x in per_source.values()],
        })
    stories.sort(key=lambda s: (s["score"], s["date"]), reverse=True)

    top = [s for s in stories if s["nSources"] >= 2][:12]
    top_ids = {id(s) for s in top}
    by_field = {}
    for s in stories:
        if id(s) not in top_ids:
            by_field.setdefault(s["field"], []).append(s)
    by_field = {k: v[:8] for k, v in by_field.items()}
    # stories from regions that rarely lead headlines in UK/US media
    quiet = {"非洲", "南美", "印度", "韩国", "新加坡", "澳大利亚", "联合国", "以色列", "卡塔尔", "乌克兰", "俄罗斯（独立媒体）"}
    elsewhere = [s for s in stories if id(s) not in top_ids and s["region"] in quiet and s["field"] not in ("体育",)]
    picked, regs = [], set()
    for s in elsewhere:  # one or two per region, so the list is varied
        if sum(r == s["region"] for r in regs) < 2:
            picked.append(s)
            regs.add(s["region"])
        if len(picked) >= 10:
            break
    chinese = [s for s in stories if s["region"] == "中文"][:10]

    data = {"updated": now.isoformat(timespec="minutes"), "top": top, "fields": by_field, "elsewhere": picked,
            "chinese": chinese, "sources": [{"name": f[0], "region": f[1]} for f in FEEDS],
            "counts": {"headlines": len(uniq), "stories": len(stories)}, "errors": errors}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"{len(uniq)} headlines -> {len(stories)} stories, top {len(top)}, errors {errors}", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "news.json")
