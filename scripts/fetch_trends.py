#!/usr/bin/env python3
"""Daily runway / couture headlines for runway.html -> trends.json.

Reads public RSS feeds (no API keys), keeps runway, couture and dress stories,
scores the brands from the brand guide higher, and counts motif words so the
page can show this week's trend words. Run by .github/workflows/trends.yml.
"""
import email.utils
import html
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

UA = "Mozilla/5.0 (compatible; durham-what-to-wear trends)"
MEDIA = "{http://search.yahoo.com/mrss/}"
FEEDS = [
    ("Vogue", "https://www.vogue.com/feed/rss"),
    ("British Vogue", "https://www.vogue.co.uk/feed/rss"),
    ("Harper's Bazaar", "https://www.harpersbazaar.com/rss/all.xml/"),
    ("Fashionista", "https://fashionista.com/.rss/full/"),
    ("ELLE", "https://www.elle.com/rss/fashion.xml/"),
    ("Who What Wear", "https://www.whowhatwear.com/rss"),
    ("BoF", "https://www.businessoffashion.com/arc/outboundfeeds/rss/"),
]
GNEWS = [
    'haute couture runway',
    '"fashion week" runway dresses',
    'Zimmermann OR Chloé OR "Vivienne Westwood" collection',
    '"Self-Portrait" OR "Cecilie Bahnsen" OR "Simone Rocha" OR LoveShackFancy collection',
    '"House of CB" OR "Selkie" dress',
]

# names as they appear in headlines -> brand key used by runway.html
BRANDS = {
    "Chloé": "chloe", "Chloe": "chloe", "Vivienne Westwood": "westwood", "Andreas Kronthaler": "westwood",
    "Zimmermann": "zimmermann", "Selkie": "selkie", "House of CB": "hocb",
    "Self-Portrait": "selfportrait", "LoveShackFancy": "loveshackfancy", "Rixo": "rixo",
    "Ulla Johnson": "ullajohnson", "Dôen": "doen", "Doen": "doen", "Cecilie Bahnsen": "bahnsen",
    "Simone Rocha": "rocha", "Molly Goddard": "goddard", "Shrimps": "shrimps", "Erdem": "erdem",
    "Giambattista Valli": "valli", "Mirror Palais": "mirrorpalais", "Sandy Liang": "sandyliang",
    "Miu Miu": "miumiu", "Shushu/Tong": "shushutong", "Susan Fang": "susanfang", "Yuhan Wang": "yuhanwang",
    "Rodarte": "rodarte", "Vampire's Wife": "vampireswife", "Batsheva": "batsheva", "Alémais": "alemais",
    "Aje": "aje", "Needle & Thread": "needlethread", "Sister Jane": "sisterjane",
    "Dior": "dior", "Chanel": "chanel", "Valentino": "valentino", "Elie Saab": "eliesaab",
    "Zuhair Murad": "murad", "Schiaparelli": "schiaparelli",
}
FAVS = {"chloe", "westwood", "zimmermann", "selkie", "hocb"}
COUTURE = {"dior", "chanel", "valentino", "eliesaab", "murad", "schiaparelli", "valli"}

# motif words -> Chinese label shown on the page
MOTIFS = [
    (r"\blace\b", "蕾丝 lace"), (r"\bbows?\b|\bribbons?\b", "蝴蝶结 bow"), (r"ruffle|frill|flounce", "荷叶边 ruffle"),
    (r"flutter", "小飞袖 flutter sleeve"), (r"puff(ed)? sleeve", "泡泡袖 puff sleeve"), (r"corset", "胸衣 corset"),
    (r"\bfloral|\bflowers?\b|rosette", "花朵 floral"), (r"\bpink\b|blush|rose[- ]?(pink|colou?red)", "粉色 pink"),
    (r"\bbutter yellow|\byellow\b", "黄油黄 butter yellow"), (r"\bred\b|burgundy|oxblood", "红 / 酒红 red"),
    (r"\bwhite\b|\bivory\b|\bcream\b", "白 / 奶油 white & cream"), (r"tulle|organza", "薄纱 tulle & organza"),
    (r"chiffon|sheer", "透纱 sheer"), (r"velvet", "丝绒 velvet"), (r"sequin|embellish|crystal|beaded|pearl", "亮片珠饰 embellished"),
    (r"drap(e|ed|ing)", "垂坠 draping"), (r"bubble|balloon", "泡泡廓形 bubble"), (r"boho|bohemian", "波西米亚 boho"),
    (r"prairie|milkmaid|smock", "田园 prairie"), (r"\bslip dress", "吊带裙 slip dress"), (r"\bgown", "礼服 gown"),
    (r"bridal|wedding dress", "婚纱 bridal"), (r"polka|\bdots?\b", "波点 polka dot"), (r"gingham|plaid|tartan|check", "格纹 check"),
    (r"leopard", "豹纹 leopard"), (r"fringe", "流苏 fringe"), (r"cape\b|opera coat", "斗篷 cape"),
]

KEEP = re.compile(r"runway|couture|fashion week|collection|pre-fall|resort|cruise|spring[- ]?(summer)?\s*20\d\d|fall[- ]?(winter)?\s*20\d\d|"
                  r"\bss2\d|\baw2\d|\bfw2\d|show\b|dress|gown|trend|red carpet|bridal|lookbook", re.I)
DROP = re.compile(r"beauty|hair|makeup|skin|nail|fragrance|perfume|cologne|numerolog|astrolog|horoscope|recipe|men'?s|"
                  r"sneaker|watch(es)?\b|earnings|stock|shares|lawsuit|ceo\b|layoffs|deal\b|sale\b|discount|% off|gift|best .* to buy|"
                  r"shopping|interior|engagement ring|jewel|shoes?\b|boots|leggings|jeans|sweater|handbag|\bbags?\b|buys|items|"
                  r"painting|artsy|exhibition|revenge|i'?m a mom|\bmum\b|celebrity .* rings", re.I)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read()


def clean(s):
    s = html.unescape(re.sub(r"<[^>]+>", " ", s or ""))
    return re.sub(r"\s+", " ", s).strip()


def image_of(it):
    for tag in ("thumbnail", "content"):
        for m in it.findall(MEDIA + tag):
            u = m.get("url") or ""
            if u and not re.search(r"\.(mp4|gif)(\?|$)", u, re.I):
                return u
    enc = it.find("enclosure")
    if enc is not None and (enc.get("type") or "").startswith("image"):
        return enc.get("url")
    m = re.search(r'<img[^>]+src="([^"]+)"', it.findtext("description") or "")
    return m.group(1) if m else None


def parse(source, xml, google=False):
    out = []
    root = ET.fromstring(xml)
    for it in root.iter("item"):
        title = clean(it.findtext("title"))
        src = source
        if google and " - " in title:
            title, src = title.rsplit(" - ", 1)
        when = it.findtext("pubDate")
        try:
            dt = email.utils.parsedate_to_datetime(when).astimezone(timezone.utc)
        except Exception:
            continue
        cats = " ".join(c.text or "" for c in it.findall("category"))
        out.append({
            "title": title, "link": (it.findtext("link") or "").strip(), "source": src,
            "date": dt.isoformat(timespec="minutes"), "summary": "" if google else clean(it.findtext("description"))[:240],
            "image": None if google else image_of(it), "cats": cats,
        })
    return out


def main(path):
    items, errors = [], []
    for name, url in FEEDS:
        try:
            items += parse(name, get(url))
        except Exception as e:
            errors.append(f"{name}: {e}")
    for q in GNEWS:
        url = "https://news.google.com/rss/search?" + urllib.parse.urlencode(
            {"q": q + " when:7d", "hl": "en-GB", "gl": "GB", "ceid": "GB:en"})
        try:
            items += parse("Google News", get(url), google=True)
        except Exception as e:
            errors.append(f"Google News {q}: {e}")

    cutoff = datetime.now(timezone.utc) - timedelta(days=14)
    seen, kept = set(), []
    for it in items:
        text = f"{it['title']} {it['summary']}"
        key = re.sub(r"\W+", "", it["title"].lower())[:70]
        if key in seen or datetime.fromisoformat(it["date"]) < cutoff:
            continue
        brands = sorted({v for k, v in BRANDS.items() if re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", text)})
        runway = "Runway" in it["cats"] or "/fashion-shows/" in it["link"]
        if DROP.search(f"{it['title']} {it['cats']}") and not runway:
            continue
        if not (runway or brands or KEEP.search(text)):
            continue
        seen.add(key)
        couture = bool(re.search(r"(?<!juicy )couture", text, re.I))
        motifs = [label for rx, label in MOTIFS if re.search(rx, text, re.I)]
        score = 4 * bool(set(brands) & FAVS) + 2 * bool(brands) + 3 * couture + 2 * runway + len(motifs) * 0.5 \
            + (1 if it["image"] else 0) + (1 if re.search(r"dress|gown", text, re.I) else 0)
        kind = "couture" if couture else "runway" if runway or re.search(r"runway|collection|fashion week|pre-fall|resort", text, re.I) else "style"
        kept.append({**{k: it[k] for k in ("title", "link", "source", "date", "summary", "image")},
                     "brands": brands, "motifs": motifs, "kind": kind, "score": round(score, 1)})

    kept = [x for x in kept if x["score"] >= 2.5 or x["kind"] != "style"]
    kept.sort(key=lambda x: (x["score"], x["date"]), reverse=True)
    kept = kept[:60]
    counts = {}
    for it in kept:
        for m in it["motifs"]:
            counts[m] = counts.get(m, 0) + 1
    motifs = sorted(counts.items(), key=lambda kv: -kv[1])[:14]
    data = {"updated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
            "motifs": [{"label": k, "n": n} for k, n in motifs], "items": kept, "errors": errors}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"{len(kept)} stories, {len(errors)} feed errors", file=sys.stderr)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "trends.json")
