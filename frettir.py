#!/usr/bin/env python3
"""Sækir fréttir úr RSS-veitum, síar landsmiðla eftir Akureyri og býr til news.json."""
import json, re, html, sys, time, urllib.parse, urllib.request, urllib.response, urllib.robotparser, urllib.error
from urllib.parse import urlparse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone

# local=True  -> allar fréttir koma inn (miðill er bara á Akureyri)
# local=False -> aðeins fréttir sem tengjast Akureyri (sía hér fyrir neðan)
FEEDS = [
    # Fréttamiðlar (cat = flokkur í appinu)
    {"name": "Akureyri.net", "url": "https://www.akureyri.net/feed", "local": True, "cat": "Fréttamiðlar"},
    {"name": "Kaffið", "url": "https://www.kaffid.is/rss.xml", "local": True, "cat": "Fréttamiðlar"},  # nýr vefur ~20.11.2026 (/feed → 404)
    {"name": "Vikudagur", "url": "https://www.vikudagur.is/feed", "local": True, "cat": "Fréttamiðlar"},
    {"name": "mbl.is", "url": "https://www.mbl.is/feeds/innlent/", "local": False, "cat": "Fréttamiðlar"},
    {"name": "RÚV", "url": "https://www.ruv.is/rss/frettir", "local": False, "cat": "Fréttamiðlar"},
    {"name": "Vísir", "url": "https://www.visir.is/rss/allt", "local": False, "cat": "Fréttamiðlar"},
    # Fleiri veitur hjá landsmiðlum til að auka líkurnar á að Akureyri-fréttir náist.
    # Slóðirnar merktar (óstaðfest) eru giskaðar eftir sniði hinna; ef þær bila er þeim bara sleppt.
    {"name": "mbl.is", "url": "https://www.mbl.is/feeds/nyjast/", "local": False, "cat": "Fréttamiðlar"},
    {"name": "mbl.is", "url": "https://www.mbl.is/feeds/200milur/", "local": False, "cat": "Fréttamiðlar"},  # (óstaðfest)
    {"name": "mbl.is", "url": "https://www.mbl.is/feeds/sport/", "local": False, "cat": "Fréttamiðlar"},  # (óstaðfest)
    {"name": "mbl.is", "url": "https://www.mbl.is/feeds/menning/", "local": False, "cat": "Fréttamiðlar"},  # (óstaðfest)
    {"name": "RÚV", "url": "https://www.ruv.is/rss/innlent", "local": False, "cat": "Fréttamiðlar"},  # (óstaðfest)
    {"name": "RÚV", "url": "https://www.ruv.is/rss/ithrottir", "local": False, "cat": "Fréttamiðlar"},  # (óstaðfest)
    {"name": "RÚV", "url": "https://www.ruv.is/rss/menning-og-daegurmal", "local": False, "cat": "Fréttamiðlar"},  # (óstaðfest)
    # Nýir fréttavefir og SBA (veituslóðir giskaðar, ef þær bila er þeim sleppt)
    {"name": "Dal.is", "url": "https://dal.is/feed", "local": True, "cat": "Fréttamiðlar"},
    {"name": "SBA-Norðurleið", "url": "https://www.sba.is/feed", "local": True, "cat": "Fyrirtæki & félög"},
    # Nærsveitarfélög (max 10 svo fundargerðir kaffæri ekki öðru). Dalvíkurbyggð er ekki með veitu; Dal.is fjallar um Dalvík.
    {"name": "Fjallabyggð", "url": "https://www.fjallabyggd.is/is/moya/feed", "local": True, "cat": "Nærsveitir", "max": 10},
    {"name": "Eyjafjarðarsveit", "url": "https://www.esveit.is/feed", "local": True, "cat": "Nærsveitir", "max": 10},
    {"name": "Hörgársveit", "url": "https://www.horgarsveit.is/feed", "local": True, "cat": "Nærsveitir", "max": 10},
    {"name": "Grýtubakkahreppur", "url": "https://www.grenivik.is/feed", "local": True, "cat": "Nærsveitir", "max": 10},
    {"name": "Svalbarðsstrandarhreppur", "url": "https://www.svalbardsstrond.is/feed", "local": True, "cat": "Nærsveitir", "max": 10},
    # Bærinn
    {"name": "Akureyrarbær", "url": "https://www.akureyri.is/feed.xml", "local": True, "cat": "Bærinn"},
    {"name": "Norðurorka", "url": "https://www.no.is/is/feed", "local": True, "cat": "Bærinn"},
    {"name": "Vistorka", "url": "https://www.vistorka.is/is/moya/feed", "local": True, "cat": "Bærinn"},
    # Menntun
    {"name": "Háskólinn á Akureyri", "url": "https://www.unak.is/is/feed", "local": True, "cat": "Menntun"},
    {"name": "Menntaskólinn á Akureyri", "url": "https://www.ma.is/is/feed", "local": True, "cat": "Menntun"},
    {"name": "VMA", "url": "https://www.vma.is/is/feed", "local": True, "cat": "Menntun"},
    # Menning
    {"name": "Menningarfélag Akureyrar", "url": "https://www.mak.is/is/feed", "local": True, "cat": "Menning"},
    {"name": "Listasafnið á Akureyri", "url": "https://www.listak.is/is/feed", "local": True, "cat": "Menning"},
    {"name": "Minjasafnið á Akureyri", "url": "https://www.minjasafnid.is/is/feed", "local": True, "cat": "Menning"},
    {"name": "Visit Akureyri", "url": "https://www.visitakureyri.is/is/feed", "local": True, "cat": "Menning"},
    # Íþróttir og útivist
    {"name": "KA", "url": "https://www.ka.is/is/feed", "local": True, "cat": "Íþróttir"},
    {"name": "Þór", "url": "https://www.thorsport.is/is/feed", "local": True, "cat": "Íþróttir"},
    {"name": "Skautafélag Akureyrar", "url": "https://www.sasport.is/is/feed", "local": True, "cat": "Íþróttir"},
    {"name": "Hlíðarfjall", "url": "https://www.hlidarfjall.is/is/feed", "local": True, "cat": "Íþróttir"},
    # Fyrirtæki og félög
    {"name": "Samherji", "url": "https://www.samherji.is/is/moya/feed", "local": True, "cat": "Fyrirtæki & félög"},
    {"name": "Kjarnafæði Norðlenska", "url": "https://www.kn.is/feed/rss2", "local": True, "cat": "Fyrirtæki & félög"},
    {"name": "Norlandair", "url": "https://www.norlandair.is/is/feed", "local": True, "cat": "Fyrirtæki & félög"},
    {"name": "Glerártorg", "url": "https://www.glerartorg.is/feed/rss2", "local": True, "cat": "Fyrirtæki & félög"},  # /is/feed vísar á forsíðu
]
CAT_BY_SOURCE = {f["name"]: f["cat"] for f in FEEDS}
# Miðlar sem hafa verið teknir út: eldri fréttir þeirra eru líka fjarlægðar úr news.json (annars sætu þær í allt að 90 daga).
# Trölli.is (2026-12-27, Hermann): ekki um Akureyri og of margar fréttir.
REMOVED_SOURCES = {"Trölli.is", "Eining-Iðja"}
MAX_BY_SOURCE = {f["name"]: f.get("max", 30) for f in FEEDS}
MAX_BY_SOURCE["Fótbolti.net"] = 15
# (Eining-Iðja var áður eina færslan hér – sameinað í REMOVED_SOURCES ofar 2026-12-27; tvær skilgreiningar skrifuðu yfir hvor aðra)
MAX_AGE_DAYS = 90  # fréttir eldri en þetta (í dögum) eru ekki sýndar
CAT_BY_SOURCE["Fótbolti.net"] = "Íþróttir"

# Stofnar orða (án beygingarendinga) sem sýna að frétt tengist Akureyri.
KEYWORDS = [
    "akureyr", "eyjafjörð", "eyjafjarð", "eyjafirð", "hlíðarfj", "vaðlaheið", "dalvík", "hrísey",
    "grímsey", "grenivík", "hörgársveit", "fjallabyggð", "siglufj", "ólafsfj",
    "þór/ka", "ka/þór", "norðurorka", "samherj", "kjarnaskóg", "norðurland", "markaðsstof",
]

class Redirect308(urllib.request.HTTPRedirectHandler):
    def http_error_308(self, req, fp, code, msg, headers):
        return self.http_error_302(req, fp, 302, msg, headers)


class GunzipHandler(urllib.request.BaseHandler):
    """Sumir vefir (t.d. hsi.is) senda stundum gzip-þjappað svar þótt ekki sé beðið um það. Pakka því upp hér."""
    handler_order = 900

    def _unpack(self, req, resp):
        import gzip, io
        data = resp.read()
        if data[:2] == b"\x1f\x8b":
            try:
                data = gzip.decompress(data)
            except Exception:
                pass
        out = urllib.response.addinfourl(io.BytesIO(data), resp.headers, resp.geturl(), resp.code)
        out.msg = getattr(resp, "msg", "")
        return out

    http_response = https_response = _unpack


OPENER = urllib.request.build_opener(Redirect308, GunzipHandler)
UA = {"User-Agent": "Mozilla/5.0 (Akureyri-frettir prototype)"}
NS = {
    "content": "http://purl.org/rss/1.0/modules/content/",
    "atom": "http://www.w3.org/2005/Atom",
}
IMG_EXT = re.compile(r"\.(jpe?g|png|webp|gif)(\?|$)", re.I)


def clean(text):
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    text = text.replace("\u00ad", "").replace("\u200b", "")  # falin bandstrik (Vísir)
    return re.sub(r"\s+", " ", text).strip()


def short(text):
    t = clean(text)[:300]
    return t if len(t) > 3 else ""  # sleppir útdrætti sem er bara strik


def parse_date(s):
    if not s:
        return None
    try:
        dt = parsedate_to_datetime(s)
    except Exception:
        try:
            dt = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
        except Exception:
            return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def find_image(item, raw_html):
    for el in item.iter():
        name = el.tag.split("}")[-1] if isinstance(el.tag, str) else ""
        if name not in ("enclosure", "content", "thumbnail", "link"):
            continue
        typ = el.get("type") or ""
        url = el.get("url") or (el.get("href") if typ.startswith("image") else None)
        if url and (typ.startswith("image") or el.get("medium") == "image"
                    or name == "thumbnail" or IMG_EXT.search(url)):
            return url
    m = re.search(r'<img[^>]+src=["\']([^"\']+)', raw_html or "")
    return m.group(1) if m else None


def og_image(url):
    """Til vara: sækir mynd af sjálfri fréttasíðunni (og:image)."""
    try:
        req = urllib.request.Request(url, headers=UA)
        with OPENER.open(req, timeout=10) as r:
            head = r.read(300000).decode("utf-8", "ignore")
    except Exception:
        return None
    for pat in (r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)',
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']'):
        m = re.search(pat, head, re.I)
        if m:
            return html.unescape(m.group(1))
    return None


def parse_feed(root):
    items = []
    for it in root.iter("item"):  # RSS
        raw = (it.findtext("content:encoded", namespaces=NS) or "") + (it.findtext("description") or "")
        items.append({
            "title": clean(it.findtext("title")),
            "link": (it.findtext("link") or "").strip(),
            "summary": short(it.findtext("description")),
            "date": parse_date(it.findtext("pubDate")),
            "image": find_image(it, raw),
        })
    for en in root.iter("{%s}entry" % NS["atom"]):  # Atom
        link_el = en.find("atom:link", NS)
        raw = (en.findtext("atom:content", namespaces=NS) or "") + (en.findtext("atom:summary", namespaces=NS) or "")
        items.append({
            "title": clean(en.findtext("atom:title", namespaces=NS)),
            "link": link_el.get("href") if link_el is not None else "",
            "summary": short(en.findtext("atom:summary", namespaces=NS)),
            "date": parse_date(en.findtext("atom:updated", namespaces=NS) or en.findtext("atom:published", namespaces=NS)),
            "image": find_image(en, raw),
        })
    return items


# Fréttir um Eyjafjöll (Suðurland) eiga ekki heima hér, þó fyrirsögn segi stundum „Eyjafirði“ fyrir mistök.
NOT_AK = re.compile(r"þórsmörk|þórsgat|þórshöfn|eyjafj(?:öll|alla|allajök|ölln)|undir eyjafjöllum|mið-mörk|mið-mörkin|vestur-eyjafj|austur-eyjafj|ragnar(?:s|i)? þór", re.I)


def not_akureyri(item):
    text = ((item.get("title") or "") + " " + (item.get("summary") or "")).lower()
    return bool(NOT_AK.search(text)) and "akureyr" not in text


def about_akureyri(item):
    if not_akureyri(item):
        return False
    text = (item["title"] + " " + item["summary"]).lower()
    return any(k in text for k in KEYWORDS)


HTML = """<!DOCTYPE html><html lang="is"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><link rel="canonical" href="https://hjartaakureyrar.is/"><title>Hjarta Akureyrar</title><style>
:root{--bg:#f5f7fa;--card:#fff;--tx:#14202b;--mu:#64748b;--ac:#0b6e99;--bd:#e2e8f0}
@media(prefers-color-scheme:dark){:root{--bg:#0e1620;--card:#16212d;--tx:#e8eef4;--mu:#94a3b8;--ac:#5cc0e8;--bd:#25323f}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font-family:system-ui,sans-serif}
header,main,.chips{max-width:720px;margin:0 auto;padding:0 16px}header{padding-top:20px}h1{margin:0;font-size:24px}.sub{color:var(--mu);font-size:14px}
.chips{display:flex;gap:8px;overflow-x:auto;padding:12px 16px}.chip{border:1px solid var(--bd);background:var(--card);color:var(--tx);padding:7px 14px;border-radius:999px;font-size:14px;white-space:nowrap;cursor:pointer}.chip.on{background:var(--ac);color:#fff;border-color:var(--ac)}
.wx{display:flex;gap:6px;margin:10px 0 2px}.wxc{display:block;flex:1 1 0;max-width:96px;text-decoration:none;color:var(--tx);background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:6px 4px;text-align:center;font-size:12px;line-height:1.3}.wxc.now{border-color:var(--ac)}.wxd{color:var(--mu);font-size:11px;font-weight:600}.wxt{font-size:16px;font-weight:700;white-space:nowrap}.wxi{width:26px;height:26px;vertical-align:-7px}.hot{color:#d93025}.cold{color:#1a73e8}.wxw{color:var(--mu);font-size:11px;white-space:nowrap}.wxa{display:inline-block;color:var(--ac)}
[hidden]{display:none!important}body{padding-bottom:64px}main{display:grid;grid-template-columns:minmax(0,1fr);gap:10px;padding-bottom:40px;min-width:0}.tabbar{position:fixed;bottom:0;left:0;right:0;z-index:5;display:flex;background:var(--card);border-top:1px solid var(--bd);padding-bottom:env(safe-area-inset-bottom,0px)}.tabbar button{flex:1;padding:13px 8px;border:0;background:none;color:var(--mu);font-size:14px;cursor:pointer}.tabbar button.on{color:var(--ac);font-weight:700;box-shadow:inset 0 2px 0 var(--ac)}.evwrap{max-width:720px;margin:0 auto;padding:0 16px 40px}#evlist{display:grid;gap:10px}.evh{margin:14px 0 0;font-size:14px;color:var(--mu);font-weight:600}.tags{margin-top:6px;display:flex;gap:6px;flex-wrap:wrap}.tag.free{border-color:var(--ac);color:var(--ac);font-weight:600}.tag{font-size:11px;padding:2px 8px;border-radius:6px;border:1px solid var(--bd);color:var(--mu)}.wrap{max-width:720px;margin:0 auto}.wrap main{max-width:none;margin:0;padding:0 16px 40px}aside{display:none}.strip{max-width:720px;margin:0 auto;padding:0 16px 6px}.strip h3{margin:0 0 6px;font-size:13px;color:var(--mu);font-weight:600}.strip .row{display:flex;gap:8px;overflow-x:auto;padding-bottom:4px}.strip a{flex:0 0 140px;background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:8px 10px;text-decoration:none;color:inherit;font-size:12px;line-height:1.3}.strip b{color:var(--ac);margin-right:4px}.strip small{display:block;color:var(--mu);font-size:11px;margin-top:4px}.strip .t{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
.top{background:var(--card);border:1px solid var(--bd);border-radius:14px;padding:12px 14px;position:sticky;top:12px}.top h3{margin:0 0 8px;font-size:15px}.top ol{margin:0;padding:0;list-style:none;counter-reset:n}.top li{counter-increment:n;border-top:1px solid var(--bd)}.top li:first-child{border-top:0}.top a{display:flex;gap:8px;padding:8px 0;text-decoration:none;color:inherit;font-size:13px;line-height:1.3}.top a:before{content:counter(n);color:var(--ac);font-weight:700;min-width:14px}.top a:hover{color:var(--ac)}.top small{display:block;color:var(--mu);font-size:11px;margin-top:2px}.top .none{color:var(--mu);font-size:12px;margin:0 0 6px}
@media(min-width:900px){body{padding-bottom:0}.evwrap{max-width:1040px}#evlist{max-width:720px}.tabbar{position:static;max-width:1040px;margin:8px auto 0;padding:0 16px;background:none;border:0}.tabbar button{flex:none;padding:10px 18px;border-bottom:2px solid transparent;box-shadow:none}.tabbar button.on{border-bottom-color:var(--ac);box-shadow:none}header,.chips,.wrap{max-width:1040px}.wrap{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:16px;padding:0 16px}.wrap main{padding:0 0 40px}aside{display:block}.chip.mest{display:none}.strip{display:none}}
a.item{display:flex;gap:12px;background:var(--card);border:1px solid var(--bd);border-radius:14px;padding:10px;text-decoration:none;color:inherit}a.item:hover{border-color:var(--ac)}
.img{flex:0 0 96px;height:96px;border-radius:10px;background:var(--ac);color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:13px;overflow:hidden;text-align:center}.img img{width:100%;height:100%;object-fit:cover}
.body{min-width:0;flex:1}.meta{font-size:12px;color:var(--mu);margin-bottom:4px}.src{color:var(--ac);font-weight:700}
h2{font-size:16px;margin:0 0 4px;line-height:1.3}p{margin:0;font-size:13px;color:var(--mu);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.ofwrap{max-width:1040px;margin:0 auto;padding:0 16px 40px}#oflist{display:grid;gap:14px;grid-template-columns:1fr}@media(min-width:600px){#oflist{grid-template-columns:1fr 1fr}}@media(min-width:900px){#oflist{grid-template-columns:repeat(3,1fr)}}
.oc{display:block;background:var(--card);border:1px solid var(--bd);border-radius:16px;overflow:hidden;cursor:pointer;text-align:left;padding:0;color:inherit;font:inherit;width:100%}.oc:hover{border-color:var(--ac)}
.oart{position:relative;height:150px;display:flex;align-items:center;justify-content:center;font-size:56px;overflow:hidden;color:#fff}.oart img{position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover}
.ocat{position:absolute;left:10px;top:10px;z-index:1;background:rgba(0,0,0,.55);color:#fff;font-size:11px;padding:3px 9px;border-radius:999px;font-weight:600}
.obody{padding:12px 14px 14px}.obiz{font-size:12px;color:var(--ac);font-weight:700}.otxt{font-size:18px;font-weight:700;line-height:1.25;margin:3px 0 8px}
.opill{display:inline-block;font-size:11px;padding:3px 9px;border-radius:999px;border:1px solid var(--bd);color:var(--mu)}.opill.ok{background:#16a34a;border-color:#16a34a;color:#fff;font-weight:600}
.omodal{position:fixed;left:0;top:0;right:0;bottom:0;z-index:20;background:rgba(10,15,22,.72);display:flex;align-items:flex-end;justify-content:center}
@media(min-width:600px){.omodal{align-items:center;padding:20px}}
.ocard{background:var(--card);width:100%;max-width:420px;border-radius:22px 22px 0 0;overflow-y:auto;max-height:92vh;position:relative}@media(min-width:600px){.ocard{border-radius:22px}}
.ocard .oart{height:210px;font-size:80px}.ox{position:absolute;right:12px;top:12px;z-index:2;width:36px;height:36px;border-radius:50%;border:0;background:rgba(0,0,0,.55);color:#fff;font-size:20px;cursor:pointer}
.ocb{padding:18px 20px 22px}.ocb .obiz{font-size:14px}.ocb .otxt{font-size:26px;margin:4px 0 12px}
.ostat{border-radius:12px;padding:12px 14px;font-weight:700;font-size:15px;margin-bottom:12px;background:var(--bg);color:var(--mu)}.ostat.ok{background:#16a34a;color:#fff}
.odet{font-size:14px;line-height:1.45;margin:0 0 10px}.orow{font-size:13px;color:var(--mu);margin:4px 0}.oclock{font-size:12px;color:var(--mu);text-align:center;margin-top:14px;border-top:1px dashed var(--bd);padding-top:10px}

.spwrap{max-width:720px;margin:0 auto;padding:0 16px 40px}
.sprow{display:grid;grid-template-columns:54px 1fr auto;gap:10px;align-items:center;background:var(--card);border:1px solid var(--bd);border-radius:12px;padding:10px 12px;margin-top:8px;color:inherit;text-decoration:none}
.sprow .st{font-size:13px;color:var(--mu);font-weight:600;text-align:center;line-height:1.2}
.sprow .tm{font-size:14px;font-weight:700;color:var(--tx)}
.sprow .tt{font-weight:600;font-size:15px;line-height:1.3}
.sprow .sm{font-size:12px;color:var(--mu);margin-top:3px}
.sprow .sc{font-size:18px;font-weight:800;white-space:nowrap}
.sprow .hu{font-size:11px;font-weight:700;padding:3px 8px;border-radius:999px;background:var(--bd);color:var(--mu)}
.sprow .hu.h{background:var(--ac);color:#fff}
.sprow .lastl{font-size:12px;color:var(--mu);margin-top:3px;font-style:italic}
.sptb{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--bd);border-radius:12px;overflow:hidden;font-size:14px;margin-top:8px}
.sptb th{font-size:11px;color:var(--mu);font-weight:700;text-align:right;padding:8px 6px;border-bottom:1px solid var(--bd)}
.sptb td{padding:9px 6px;text-align:right;border-bottom:1px solid var(--bd);white-space:nowrap}
.sptb tr:last-child td{border-bottom:0}
.sptb th:nth-child(2),.sptb td:nth-child(2){text-align:left;width:100%;white-space:normal}
.sptb th:first-child,.sptb td:first-child{text-align:center;color:var(--mu);width:28px}
.sptb tr.me td{background:color-mix(in srgb,var(--ac) 14%,transparent);font-weight:700}
.sptb td.pt{font-weight:800}
.sph{display:flex;justify-content:space-between;align-items:baseline;margin-top:18px;gap:8px}
.sph a{font-size:12px;color:var(--ac);text-decoration:none;white-space:nowrap}
.flwrap{max-width:720px;margin:0 auto;padding:0 16px 40px}
#fllist{display:grid;gap:12px;margin-top:8px}
.fc{background:var(--card);border:1px solid var(--bd);border-radius:16px;padding:14px 16px}
.ftop{display:flex;justify-content:space-between;align-items:flex-start;gap:10px}
.ftop .fr{font-size:20px;font-weight:800;line-height:1.2}.ftop .fo{font-size:13px;color:var(--mu);margin-top:2px}.ftop .fe{font-size:30px;line-height:1}
.fwk{display:grid;grid-template-columns:repeat(7,1fr);gap:5px;margin:12px 0 8px}
.fwk span{text-align:center;padding:8px 0;border-radius:9px;background:var(--bg);font-size:12px;font-weight:700;color:var(--mu);opacity:.7}
.fwk span.on{background:var(--ac);color:#fff;opacity:1}
.fbar{height:8px;border-radius:99px;background:var(--bd);position:relative;margin:4px 0}.fbar i{position:absolute;top:0;bottom:0;border-radius:99px;background:linear-gradient(90deg,#0b6e99,#3aa7d6)}
.fmo{display:flex;justify-content:space-between;font-size:10px;color:var(--mu)}
.fwhen{margin:10px 0 2px;font-weight:700;font-size:15px}.fs{font-size:13px;color:var(--mu);margin-top:4px}
.ffoot{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-top:12px}
.fpill{display:inline-block;white-space:nowrap;font-size:11px;font-weight:700;padding:3px 9px;border-radius:999px;background:var(--bd);color:var(--mu)}
.fpill.w{background:#fde7c4;color:#7a4a00}
.fbtn{display:inline-block;padding:9px 16px;border-radius:10px;background:var(--ac);color:#fff;text-decoration:none;font-weight:700;font-size:14px;white-space:nowrap}
.fc>.fo{font-size:13px;color:var(--mu)}.fc>.fr{font-size:20px;font-weight:800;line-height:1.2;margin:2px 0 4px}.fch{display:flex;gap:6px;margin:10px 0 2px;flex-wrap:wrap}.fnav{display:flex;align-items:center;justify-content:space-between;margin:10px 0 6px}.fnav b{font-size:16px;text-transform:capitalize}.fnav button{width:40px;height:40px;border-radius:10px;border:1px solid var(--bd);background:var(--bg);color:var(--tx);font-size:18px;cursor:pointer}.fnav button:disabled{opacity:.3;cursor:default}
.fgrid{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:4px}.fgrid .h{font-size:11px;color:var(--mu);text-align:center}.fx{aspect-ratio:1;border-radius:9px;background:var(--bg);display:flex;flex-direction:column;align-items:center;justify-content:center;font-size:13px;color:var(--mu);border:2px solid transparent}.fx.f{color:#fff;font-weight:800;cursor:pointer}.fx.past{opacity:.3;cursor:default}.fx.td{border-color:var(--ac)}.fx.sel{border-color:var(--tx)}.fx.cr{border:2px dashed var(--tx)}.fx small{font-size:9px;line-height:1;font-weight:700}
.fleg{display:flex;gap:14px;font-size:12px;color:var(--mu);margin-top:10px;flex-wrap:wrap}.fleg i{display:inline-block;width:12px;height:12px;border-radius:4px;vertical-align:-1px;margin-right:4px}.fdet{margin-top:10px;background:var(--soft,var(--bg));border-radius:12px;padding:10px 12px;font-size:14px}.fdet .fbtn{display:block;text-align:center;margin-top:10px}.fnote{font-size:12px;color:var(--mu);text-align:center;padding:4px 8px}
.tabbar{padding-bottom:calc(env(safe-area-inset-bottom,0px) + 14px)}.tabbar button{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;padding:11px 2px 8px;font-size:11px;font-weight:600}.tabbar svg{width:26px;height:26px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}.tabbar button.on{font-weight:700}body{padding-bottom:96px}@media(min-width:900px){body{padding-bottom:0}.tabbar{padding-bottom:0}.tabbar button{flex-direction:row;gap:8px;padding:10px 18px;font-size:14px}.tabbar svg{width:20px;height:20px}}
.nhero{display:block;position:relative;border-radius:16px;overflow:hidden;height:190px;min-width:0;color:#fff;text-decoration:none}.nhim,.nmim{position:relative;overflow:hidden;display:flex;align-items:center;justify-content:center}.nhim{position:absolute;left:0;top:0;right:0;bottom:0}.nhim img,.nmim img{position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover}.nfb{font-weight:800;font-size:18px;opacity:.85;text-align:center;padding:0 12px}.nhero:after{content:"";position:absolute;left:0;top:0;right:0;bottom:0;background:linear-gradient(to top,rgba(0,0,0,.84),rgba(0,0,0,.05) 65%)}
.nhtx{position:absolute;left:0;right:0;bottom:0;padding:12px 14px;z-index:2}.nhtx h2{margin:6px 0 4px;font-size:18px;line-height:1.22;color:#fff;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}.nhtx .meta{color:#dbe6ee}.nhtx .src{color:#fff}.ntag{display:inline-block;background:var(--ac);color:#fff;font-size:11px;font-weight:700;padding:3px 9px;border-radius:999px}
.ntwo{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:10px;min-width:0}.nmid{display:block;background:var(--card);border:1px solid var(--bd);border-radius:14px;overflow:hidden;text-decoration:none;color:inherit}.nmid:hover{border-color:var(--ac)}.nmim{height:80px}.nmb{padding:8px 10px 10px;min-width:0}.nmb h3{margin:3px 0 0;font-size:14px;line-height:1.25;overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}.nmb .meta{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.nmid{min-width:0}.nsec{font-size:13px;font-weight:800;letter-spacing:.04em;text-transform:uppercase;color:var(--mu);margin:8px 0 0}
.top,.top li,.top a,.top div,aside{min-width:0;overflow-wrap:anywhere}.strip .t{overflow-wrap:anywhere}
.strip{display:none!important}
main .strip{max-width:none;margin:0;padding:0;min-width:0;overflow:hidden}.strip:empty{display:none}@media(min-width:900px){.nhero{height:260px}.nhtx{padding:16px}.nhtx h2{font-size:24px}.nmim{height:110px}}
.seg{display:flex;max-width:688px;margin:4px auto 6px;width:calc(100% - 32px);background:var(--bd);border-radius:12px;padding:3px}.seg button{flex:1;border:0;background:none;padding:9px 0;font-size:13px;font-weight:700;color:var(--mu);border-radius:10px;cursor:pointer;font-family:inherit}.seg button.on{background:var(--card);color:var(--tx);box-shadow:0 1px 3px rgba(0,0,0,.15)}
.lb{display:flex;gap:6px;align-items:center;flex-wrap:wrap}.sp,.gd{font-size:12px;font-weight:800;padding:3px 10px;border-radius:999px;white-space:nowrap}.sp{background:color-mix(in srgb,var(--ac) 16%,transparent);color:var(--ac)}.gd{background:#dbeafe;color:#1e40af}.gd.k{background:#fce7f3;color:#9d174d}
@media(prefers-color-scheme:dark){.gd{background:#1e3a8a;color:#bfdbfe}.gd.k{background:#831843;color:#fbcfe8}}
.cr{width:50px;height:50px;border-radius:50%;background:#fff;color:#0b6e99;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:14px;margin:0 auto 6px;border:2px solid #0b6e99;flex:none}.cr.o{background:#ffd9a8;color:#7a4a00;border-color:#e8a84f}#ptr{position:fixed;top:0;left:0;right:0;z-index:60;display:flex;justify-content:center;pointer-events:none;transform:translateY(-60px);transition:transform .2s}#ptr span{margin-top:10px;width:34px;height:34px;box-sizing:border-box;background:var(--card);border:1px solid var(--bd);border-radius:50%;box-shadow:0 4px 14px rgba(0,0,0,.15);position:relative}#ptr span:after{content:"";position:absolute;inset:7px;border-radius:50%;border:3px solid var(--bd);border-top-color:var(--ac)}#ptr.go span:after{animation:ptrs .7s linear infinite}@keyframes ptrs{to{transform:rotate(360deg)}}html{overscroll-behavior-y:contain}.live{display:flex;align-items:center;justify-content:center;gap:8px;margin-top:12px;background:#dc2626;color:#fff;font-weight:800;font-size:14px;border-radius:12px;padding:11px 12px}.next .hbc{font-size:11px;opacity:.7;text-align:center;margin-top:6px}
.live.fin{background:rgba(255,255,255,.22)}
.live .dot{width:10px;height:10px;border-radius:50%;background:#fff;animation:lvp 1.2s infinite}@keyframes lvp{50%{opacity:.25}}.cr.lg,.cr.lg.o{background:#fff;border-color:var(--bd,#e5e7eb);padding:3px;overflow:hidden}.lgm{width:18px;height:18px;object-fit:contain;vertical-align:-4px;margin-right:5px;background:#fff;border-radius:4px;padding:1px}.sptb td .lgm{width:20px;height:20px}.cr.lg img{width:100%;height:100%;object-fit:contain;display:block}
.next{display:block;border-radius:18px;background:linear-gradient(135deg,#0a4f70,#0b6e99);color:#fff;padding:16px;text-decoration:none}.next .lab{font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;opacity:.85;margin-bottom:8px}.next .sp{background:rgba(255,255,255,.2);color:#fff}.next .gd,.next .gd.k{background:#fff}.next .gd{color:#1e40af}.next .gd.k{color:#9d174d}
.spdd{max-width:720px;margin:0 auto;padding:6px 16px 4px;display:flex;gap:8px;align-items:center;position:relative;z-index:6}.ddw{position:relative}.ddb{display:flex;align-items:center;gap:6px;border:1px solid var(--bd);background:var(--card);color:var(--tx);border-radius:999px;padding:7px 8px 7px 13px;font-size:13px;font-family:inherit;cursor:pointer;white-space:nowrap}.ddb span{color:var(--mu);font-weight:600}.ddb b{font-weight:800}.ddb i{font-style:normal;color:var(--mu);font-size:11px;padding-right:4px}.ddb.act{border-color:var(--ac);background:color-mix(in srgb,var(--ac) 14%,transparent)}.ddb.act span,.ddb.act b{color:var(--ac)}
.ddm{position:absolute;top:calc(100% + 6px);left:0;min-width:170px;background:var(--card);border:1px solid var(--bd);border-radius:14px;box-shadow:0 10px 28px rgba(0,0,0,.22);overflow:hidden;z-index:40}.ddo{display:flex;justify-content:space-between;align-items:center;width:100%;border:0;border-top:1px solid var(--bd);background:none;color:var(--tx);padding:12px 14px;font-size:14px;font-family:inherit;text-align:left;cursor:pointer}.ddo:first-child{border-top:0}.ddo:hover{background:var(--bg)}.ddo.on{font-weight:800;color:var(--ac)}.ddo.on:after{content:"✓"}.ddc{border:0;background:none;color:var(--ac);font-weight:700;font-size:13px;font-family:inherit;cursor:pointer;padding:6px 4px}
@media(min-width:900px){.spdd{max-width:1040px}}
.hu{font-size:11px;font-weight:700;padding:3px 8px;border-radius:999px;background:var(--bd);color:var(--mu);white-space:nowrap}.hu.h{background:var(--ac);color:#fff}
.vs{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;gap:8px;margin:12px 0 8px;text-align:center}.vs .n{font-size:14px;font-weight:700}.vs .m{font-size:13px;opacity:.95}.vs .m b{display:block;font-size:26px}
.cd{display:flex;gap:6px;justify-content:center;margin-top:10px}.cd div{background:rgba(255,255,255,.16);border-radius:10px;padding:6px 10px;text-align:center;font-size:10px}.cd b{display:block;font-size:20px}
.row2{display:block;background:var(--card);border:1px solid var(--bd);border-radius:14px;padding:10px 12px;color:inherit;text-decoration:none}.row2:hover,.mc:hover{border-color:var(--ac)}.row2 .r1{display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:6px}.row2 .r2{display:grid;grid-template-columns:46px 1fr;gap:10px;align-items:center}.row2 .d{text-align:center;font-size:10px;color:var(--mu);font-weight:700;line-height:1.2}.row2 .d b{display:block;font-size:17px;color:var(--tx)}.row2 .t{font-weight:700;font-size:15px;line-height:1.3}
.mc{display:block;background:var(--card);border:1px solid var(--bd);border-radius:16px;padding:12px 14px;color:inherit;text-decoration:none}.mc .h2{display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:8px}.mc>.meta{margin-bottom:6px}
.tm{display:grid;grid-template-columns:38px 1fr auto;gap:10px;align-items:center;margin:6px 0}.tm .cr{width:38px;height:38px;font-size:10px;margin:0;border-width:1.5px;letter-spacing:-.3px}.tm .n{font-weight:700;font-size:15px}.tm .s{font-weight:800;font-size:20px}.tm.lose .n,.tm.lose .s{color:var(--mu);font-weight:600}
.badge{display:inline-block;font-size:11px;font-weight:800;padding:3px 9px;border-radius:999px;background:#16a34a;color:#fff;white-space:nowrap}.badge.l{background:#dc2626}.badge.t{background:#94a3b8}
#splist{display:grid;gap:8px}
</style></head><body><header><h1>Hjarta Akureyrar</h1><div class="wx" id="wx"></div></header><nav class="tabbar"><button data-v="news" class="on" onclick="setView('news')"><svg viewBox="0 0 24 24"><path d="M4 5h13v14H6a2 2 0 0 1-2-2z"/><path d="M17 9h3v8a2 2 0 0 1-2 2"/><path d="M7 9h7M7 12h7M7 15h4"/></svg>Fréttir</button><button data-v="ev" onclick="setView('ev')"><svg viewBox="0 0 24 24"><rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M8 3v4M16 3v4"/></svg>Viðburðir</button><button data-v="sp" onclick="setView('sp')"><svg viewBox="0 0 24 24"><path d="M8 4h8v5a4 4 0 0 1-8 0zM8 6H5a3 3 0 0 0 3 4M16 6h3a3 3 0 0 1-3 4M12 13v4M8 20h8M10 17h4"/></svg>Íþróttir</button><button data-v="fl" onclick="setView('fl')"><svg viewBox="0 0 24 24"><path d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z"/></svg>Flug</button><button data-v="of" onclick="setView('of')"><svg viewBox="0 0 24 24"><path d="M3 12V4h8l9 9-8 8z"/><circle cx="7.5" cy="8.5" r="1.2"/></svg>Tilboð</button></nav><div id="viewNews"><div class="chips" id="chips"></div><div class="strip" id="strip"></div><div class="wrap"><main id="list"></main><aside><div class="top" id="top"></div></aside></div></div><div id="viewEv" hidden><div class="chips" id="evchips"></div><div class="evwrap"><div id="evlist"></div></div></div><div id="viewSp" hidden><div class="chips" id="spteams"></div><div class="spdd" id="spdd"></div><div class="seg" id="spseg"></div><div class="spwrap"><div id="splist"></div></div></div><div id="viewFl" hidden><div class="chips" id="flchips"></div><div class="flwrap"><div id="fllist"></div></div></div><div id="viewOf" hidden><div class="chips" id="ofchips"></div><div class="ofwrap"><div id="oflist"></div></div></div>
<script>
const WEATHER=__WEATHER__;
function wxIcon(t,night){t=(t||"").toLowerCase();const h=s=>t.indexOf(s)>=0;
const CL=(f,k,x,y,z)=>'<path transform="translate('+(x||0)+' '+(y||0)+') scale('+(z||1)+')" d="M9 25a6 6 0 0 1-.7-11.95A8 8 0 0 1 23.6 12 5.5 5.5 0 0 1 23.5 25z" fill="'+f+'" stroke="'+k+'" stroke-width="1.4" stroke-linejoin="round"/>';
const D=(x,y,c)=>'<path d="M'+x+' '+y+'l-1.6 4" stroke="'+(c||"#2563eb")+'" stroke-width="2" stroke-linecap="round"/>';
const SUN=(x,y,r)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="#fbbf24"/>'+[0,45,90,135,180,225,270,315].map(a=>'<path d="M'+x+' '+(y-r-2.2)+'v-2.8" transform="rotate('+a+' '+x+' '+y+')" stroke="#fbbf24" stroke-width="1.8" stroke-linecap="round"/>').join("");
const MOON=(x,y)=>'<path transform="translate('+x+' '+y+')" d="M12 3a9 9 0 1 0 9 12A7.5 7.5 0 0 1 12 3z" fill="#fde68a" stroke="#d6a516" stroke-width="1"/>';
const LT="#e2e8f0",LK="#94a3b8",GT="#9ca3af",GK="#4b5563",DT="#6b7280";
let g;
if(h("þrum"))g=CL(DT,GK)+'<path d="M17 20l-3.5 5h3l-1.5 5 5-7h-3.2l2-3z" fill="#facc15" stroke="#a16207" stroke-width=".8" stroke-linejoin="round"/>';
else if(h("slydd"))g=CL(GT,GK)+D(11,26)+'<circle cx="17.5" cy="28" r="1.3" fill="#e0f2fe" stroke="#64748b" stroke-width=".6"/>'+D(23,26);
else if(h("snjó")||h("él"))g=CL(GT,GK)+[11,17,23].map(x=>'<circle cx="'+x+'" cy="28" r="1.5" fill="#fff" stroke="#64748b" stroke-width=".7"/>').join("");
else if(h("skúr"))g=SUN(9,9,3.4)+CL(DT,GK,3,-2,.95)+D(12,26)+D(18,26)+D(24,26);
else if(h("rign"))g=CL(DT,GK)+D(11,26)+D(17,26)+D(23,26);
else if(h("súld"))g=CL(GT,GK)+D(12,27,"#60a5fa")+D(19,27,"#60a5fa");
else if(h("þok"))g='<g stroke="#94a3b8" stroke-width="2.4" stroke-linecap="round"><path d="M5 12h22M8 18h20M5 24h22"/></g>';
else if(h("heiðskír"))g=night?MOON(5,5):SUN(16,16,6);
else if(h("léttskýj"))g=night?MOON(4,2)+CL(LT,LK,6,4,.8):SUN(11,11,4.6)+CL(LT,LK,5,3,.85);
else if(h("hálfskýj")||h("skýjað með"))g=night?MOON(3,0)+CL(GT,GK,3,3,.88):SUN(10,10,4.2)+CL(GT,GK,2,3,.9);
else if(h("skýj"))g=CL(GT,GK);
else g=night?MOON(5,5):CL(LT,LK);
return'<svg class="wxi" viewBox="0 0 32 32" aria-hidden="true">'+g+'</svg>'}
const WXD={N:0,NNA:22,NA:45,ANA:67,A:90,ASA:112,SA:135,SSA:157,S:180,SSV:202,SV:225,VSV:247,V:270,VNV:292,NV:315,NNV:337};
function wxWind(f,d){if(f===null||f===undefined)return"";const g=WXD[(d||"").toUpperCase()];const a=g===undefined?"":'<span class="wxa" style="transform:rotate('+(g+180)+'deg)">↑</span>';return a+Math.round(f)+" m/s"}
function wxT(v){return'<span class="'+(v>=0?"hot":"cold")+'">'+Math.round(v)+"°</span>"}
function wxLink(d){return"https://www.gottvedur.is/vedur/spar/3471/"}
function renderWx(){const b=document.getElementById("wx");if(!WEATHER||!WEATHER.now){b.hidden=true;return}const n=WEATHER.now,DN=["Sun","Mán","Þri","Mið","Fim","Fös","Lau"];
let h='<a class="wxc now" target="_blank" rel="noopener" href="'+wxLink("")+'" title="Veðrið núna á Akureyri"><div class="wxd">Núna</div><div class="wxt">'+wxIcon(n.W,n.night)+" "+(n.T===null?"–":wxT(n.T))+'</div><div class="wxw">'+wxWind(n.F,n.D)+"</div></a>";
WEATHER.days.forEach(d=>{const dt=new Date(d.date+"T12:00:00Z");h+='<a class="wxc" target="_blank" rel="noopener" href="'+wxLink(d.date)+'" title="Spá kl. 12:00"><div class="wxd">'+DN[dt.getUTCDay()]+" "+dt.getUTCDate()+"."+(dt.getUTCMonth()+1)+'</div><div class="wxt">'+wxIcon(d.W,false)+" "+wxT(d.T)+'</div><div class="wxw">'+wxWind(d.F,d.D)+"</div></a>"});
b.innerHTML=h}
const NEWS=__DATA__;const EVENTS=__EVENTS__;const OFFERS=__OFFERS__;const STAND=__STAND__;const LOGOS=__LOGOS__;const FLIGHTS=__FLIGHTS__;let flCat="Allt";let ofCat="Allt",ofTimer=null;let spSport="",spGen="",spMode="fix",spTeam="",spOpen="";let evSrc="Allt",evSport="",evGen="",evRes=false;const API="__API__";let TOP=[];let cur="Allt";const CM={"Fréttamiðlar":"Fréttir","Nærsveitir":"Nærsveitir","Íþróttir":"Íþróttir"};NEWS.forEach(n=>{n.category=n.category||"Fréttamiðlar";n.cats=n.cats||[CM[n.category]||"Bærinn"]});const ORDER=["Fréttir","Bærinn","Nærsveitir","Íþróttir"];
function ago(d){if(!d)return"";const m=(Date.now()-new Date(d))/6e4;if(m<60)return"fyrir "+Math.max(1,Math.round(m))+" mín.";if(m<1440)return"fyrir "+Math.round(m/60)+" klst.";return"fyrir "+Math.round(m/1440)+" d."}
function track(n){if(!API)return;try{const k="c:"+n.link;if(!localStorage.getItem(k)){localStorage.setItem(k,"1");fetch(API+"/click",{method:"POST",body:n.link,keepalive:true})}}catch(e){}}
function strip(){const t=document.getElementById("strip");t.innerHTML="";if(cur==="Mest lesið")return;let L=TOP.map(k=>NEWS.find(n=>n.link===k)).filter(Boolean).slice(0,5);const real=L.length>0;if(!real)L=NEWS.slice(0,5);t.appendChild(el("h3","",real?"Mest lesið":"Mest lesið (nýjustu í bili)"));const r=el("div","row");L.forEach((n,i)=>{const a=el("a","");a.href=n.link;a.target="_blank";a.rel="noopener";a.onclick=()=>track(n);const x=el("div","t");x.appendChild(el("b","",String(i+1)));x.appendChild(document.createTextNode(n.title));a.appendChild(x);a.appendChild(el("small","",n.source));r.appendChild(a)});t.appendChild(r)}
function side(){const t=document.getElementById("top");t.innerHTML="";t.appendChild(el("h3","","Mest lesið"));let L=TOP.map(k=>NEWS.find(n=>n.link===k)).filter(Boolean).slice(0,5);if(!L.length){L=NEWS.slice(0,5);t.appendChild(el("div","none","Enn fáir smellir – nýjustu fréttir í bili."))}const o=document.createElement("ol");L.forEach(n=>{const li=document.createElement("li");const a=el("a","");a.href=n.link;a.target="_blank";a.rel="noopener";a.onclick=()=>track(n);const d=document.createElement("div");d.appendChild(document.createTextNode(n.title));d.appendChild(el("small","",n.source));a.appendChild(d);li.appendChild(a);o.appendChild(li)});t.appendChild(o)}
function el(t,c,x){const e=document.createElement(t);if(c)e.className=c;if(x)e.textContent=x;return e}
function render(){const names=["Allt","Mest lesið",...ORDER.filter(c=>NEWS.some(n=>n.cats.includes(c)))];const ch=document.getElementById("chips");ch.innerHTML="";
strip();names.forEach(n=>{const b=el("button","chip"+(n===cur?" on":"")+(n==="Mest lesið"?" mest":""),n);b.onclick=()=>{cur=n;render()};ch.appendChild(b)});
const l=document.getElementById("list"),sE=document.getElementById("strip");document.getElementById("viewNews").insertBefore(sE,document.querySelector("#viewNews .wrap"));l.innerHTML="";
let LIST=NEWS.filter(n=>cur==="Allt"||n.cats.includes(cur));if(cur==="Mest lesið"){LIST=TOP.map(k=>NEWS.find(n=>n.link===k)).filter(Boolean);if(!LIST.length){LIST=NEWS.slice(0,10);l.appendChild(el("div","sub","Enn er ekki nóg af smellum – hér eru nýjustu fréttir á meðan."))}}
const GRS=["#0b6e99,#5cc0e8","#7a4b2a,#e0a96d","#166534,#86efac","#4b3fa8,#8f7bf0","#b4452f,#f0a35c","#0f766e,#5eead4"];
function GR(s){let h=0;(s||"").split("").forEach(c=>{h+=c.charCodeAt(0)});return"linear-gradient(135deg,"+GRS[h%6].split(",").join(",")+")"}
function nImg(n,cls){const im=el("div",cls);im.style.background=GR(n.source);const fb=()=>im.appendChild(el("span","nfb",n.source));if(n.image){const i=document.createElement("img");i.src=n.image;i.loading="lazy";i.referrerPolicy="no-referrer";i.onerror=()=>{i.remove();fb()};im.appendChild(i)}else fb();return im}
function nLink(n,c){const a=el("a",c);a.href=n.link;a.target="_blank";a.rel="noopener";a.onclick=()=>track(n);return a}
function nMeta(n,w){const m=el("div","meta");m.appendChild(el(w?"b":"span","src",n.source));m.appendChild(document.createTextNode(" · "+ago(n.date)));return m}
if(LIST.length>=3){const hi=Math.max(0,LIST.slice(0,6).findIndex(n=>n.image));const H=LIST.splice(hi,1)[0];const a=nLink(H,"nhero");a.appendChild(nImg(H,"nhim"));const tx=el("div","nhtx");tx.appendChild(el("span","ntag",cur==="Mest lesið"?"Mest lesið":"Nýjast"));tx.appendChild(el("h2","",H.title));tx.appendChild(nMeta(H,true));a.appendChild(tx);l.appendChild(a);
const two=el("div","ntwo");LIST.splice(0,2).forEach(n=>{const c=nLink(n,"nmid");c.appendChild(nImg(n,"nmim"));const b=el("div","nmb");b.appendChild(nMeta(n,false));b.appendChild(el("h3","",n.title));c.appendChild(b);two.appendChild(c)});l.appendChild(two)}
LIST.forEach(n=>{const a=el("a","item");a.href=n.link;a.target="_blank";a.rel="noopener";a.onclick=()=>track(n);
const im=el("div","img");if(n.image){const i=document.createElement("img");i.src=n.image;i.loading="lazy";i.referrerPolicy="no-referrer";i.onerror=()=>{i.remove();im.textContent=n.source};im.appendChild(i)}else im.textContent=n.source;
const b=el("div","body");b.appendChild(nMeta(n,false));
b.append(el("h2","",n.title));if(n.summary&&n.summary.length>3)b.append(el("p","",n.summary));a.append(im,b);l.appendChild(a)})}
function pd(s){const p=s.split("-");return new Date(+p[0],+p[1]-1,+p[2])}
const DAYS=["sun","mán","þri","mið","fim","fös","lau"],MON=["jan","feb","mar","apr","maí","jún","júl","ágú","sep","okt","nóv","des"];
function fd(d){return d.getDate()+". "+MON[d.getMonth()]}
function setView(v){closeCard();document.getElementById("viewNews").hidden=(v!=="news");document.getElementById("viewEv").hidden=(v!=="ev");document.getElementById("viewOf").hidden=(v!=="of");document.getElementById("viewSp").hidden=(v!=="sp");document.getElementById("viewFl").hidden=(v!=="fl");document.querySelectorAll(".tabbar button").forEach(b=>b.classList.toggle("on",b.dataset.v===v));if(v==="ev")renderEv();if(v==="of")renderOf();if(v==="sp")renderSp();if(v==="fl")renderFl();window.CV=v;if(window.__ping)window.__ping();try{history.replaceState(null,"",v==="news"?location.pathname+location.search:"#"+v);sessionStorage.setItem("flipi",v)}catch(e){}window.scrollTo(0,0)}
const CATS={"Kaffi":["#7a4b2a","#d9a066","☕"],"Matur":["#b4452f","#f0a35c","🍽️"],"Afþreying":["#4b3fa8","#8f7bf0","🎟️"],"Þjónusta":["#0f766e","#5eead4","✂️"],"Verslun":["#be185d","#f9a8d4","🛍️"],"Heilsa":["#166534","#86efac","💪"]};
const LONGD=["sunnudagur","mánudagur","þriðjudagur","miðvikudagur","fimmtudagur","föstudagur","laugardagur"],LONG={"sun":"sunnudaga","mán":"mánudaga","þri":"þriðjudaga","mið":"miðvikudaga","fim":"fimmtudaga","fös":"föstudaga","lau":"laugardaga"};
function art(o,cls){const c=CATS[o.category]||["#0b6e99","#5cc0e8","⭐"],d=el("div",cls);d.style.background="linear-gradient(135deg,"+c[0]+","+c[1]+")";d.appendChild(document.createTextNode(c[2]));if(o.image){const i=document.createElement("img");i.src=o.image;i.alt=o.business;i.loading="lazy";i.referrerPolicy="no-referrer";i.onerror=()=>i.remove();d.appendChild(i)}return d}
function ofState(o,t){const iso=t.getFullYear()+"-"+String(t.getMonth()+1).padStart(2,"0")+"-"+String(t.getDate()).padStart(2,"0");if(o.until&&o.until<iso)return"expired";if(o.from&&o.from>iso)return"later";if(o.days&&o.days.length&&!o.days.includes(DAYS[t.getDay()]))return"notday";return"ok"}
function daysText(o){return(o.days&&o.days.length)?"Gildir "+o.days.map(d=>LONG[d]||d).join(", "):"Gildir alla daga"}
function today0(){const n=new Date();return new Date(n.getUTCFullYear(),n.getUTCMonth(),n.getUTCDate())}
function renderOf(){const t=today0(),box=document.getElementById("oflist"),ch=document.getElementById("ofchips");const all=OFFERS.filter(o=>ofState(o,t)!=="expired");
const cats=["Allt",...new Set(all.map(o=>o.category||"Annað"))];ch.innerHTML="";cats.forEach(c=>{const b=el("button","chip"+(c===ofCat?" on":""),c);b.onclick=()=>{ofCat=c;renderOf()};ch.appendChild(b)});
box.innerHTML="";const rank=o=>ofState(o,t)==="ok"?0:1;const L=all.filter(o=>ofCat==="Allt"||(o.category||"Annað")===ofCat).sort((a,b)=>rank(a)-rank(b)||a.business.localeCompare(b.business,"is"));
if(!L.length){box.appendChild(el("div","sub","Engin tilboð í þessum flokki."));return}
L.forEach(o=>{const st=ofState(o,t),c=el("button","oc");c.onclick=()=>openCard(o);const a=art(o,"oart");a.appendChild(el("span","ocat",o.category||"Annað"));
const b=el("div","obody");b.appendChild(el("div","obiz",o.business));b.appendChild(el("div","otxt",o.offer));
b.appendChild(el("span","opill"+(st==="ok"?" ok":""),st==="ok"?"Gildir í dag":st==="later"?"Hefst "+fd(pd(o.from)):daysText(o)));c.append(a,b);box.appendChild(c)})}
function closeCard(){const m=document.getElementById("ofmodal");if(m)m.remove();if(ofTimer){clearInterval(ofTimer);ofTimer=null}document.body.style.overflow=""}
function openCard(o){closeCard();const t=today0(),st=ofState(o,t);const m=el("div","omodal");m.id="ofmodal";m.onclick=e=>{if(e.target===m)closeCard()};
const c=el("div","ocard"),a=art(o,"oart"),x=el("button","ox","×");x.onclick=closeCard;x.setAttribute("aria-label","Loka");a.appendChild(x);
const b=el("div","ocb");b.appendChild(el("div","obiz",o.business));b.appendChild(el("div","otxt",o.offer));
b.appendChild(el("div","ostat"+(st==="ok"?" ok":""),st==="ok"?"✔ Gildir í dag":st==="later"?"Hefst "+fd(pd(o.from)):"Gildir ekki í dag – "+daysText(o).toLowerCase()));
if(o.details)b.appendChild(el("div","odet",o.details));b.appendChild(el("div","orow",daysText(o)));if(o.until)b.appendChild(el("div","orow","Gildir til og með "+fd(pd(o.until))));if(o.address)b.appendChild(el("div","orow","📍 "+o.address));
const ck=el("div","oclock");b.appendChild(ck);const tick=()=>{const n=new Date(),p=v=>String(v).padStart(2,"0");ck.textContent="Sýndu starfsmanni þetta kort · "+LONGD[n.getDay()]+" "+fd(n)+" kl. "+p(n.getHours())+":"+p(n.getMinutes())+":"+p(n.getSeconds())};tick();ofTimer=setInterval(tick,1000);
c.append(a,b);m.appendChild(c);document.body.appendChild(m);document.body.style.overflow="hidden"}
document.addEventListener("keydown",e=>{if(e.key==="Escape"){closeCard();if(spOpen){spOpen="";renderSp()}}});document.addEventListener("click",e=>{if(spOpen&&!e.target.closest(".ddm")){spOpen="";renderSp()}});
function renderEv(){const n0=new Date(),t=new Date(n0.getUTCFullYear(),n0.getUTCMonth(),n0.getUTCDate()),box=document.getElementById("evlist"),ch=document.getElementById("evchips");
const KO=["Tónlist","Leiklist","Uppistand","Sýningar","Fjölskylda","Fræðsla","Íþróttir"];const all=EVENTS.filter(e=>e.source!=="Íþróttir"&&(e.res||pd(e.end)>=t));const srcs=["Allt",...KO.filter(k=>all.some(e=>e.kind===k))];ch.innerHTML="";
srcs.forEach(s=>{const b=el("button","chip"+(s===evSrc?" on":""),s);b.onclick=()=>{evSrc=s;renderEv()};ch.appendChild(b)});
const resMode=false;
box.innerHTML="";const cmp=(a,b)=>a.start<b.start?-1:a.start>b.start?1:((a.time||"")<(b.time||"")?-1:1);
const L=all.filter(e=>(evSrc==="Allt"||e.kind===evSrc)&&(resMode?!!e.res:!(e.res&&pd(e.start)<t))).sort(resMode?(a,b)=>cmp(b,a):cmp);
if(!L.length){box.appendChild(el("div","sub",resMode?"Engin úrslit síðustu daga.":"Engir viðburðir fundust."));return}
let last="";L.forEach(e=>{const s=pd(e.start),ongoing=s<t&&!e.res,key=ongoing?"gangi":e.start;
if(key!==last){last=key;let h="Í gangi";if(!ongoing){const diff=Math.round((s-t)/864e5);h=(diff===0?"Í dag · ":diff===1?"Á morgun · ":diff===-1?"Í gær · ":"")+DAYS[s.getDay()]+". "+fd(s)+(s.getFullYear()!==t.getFullYear()?" "+s.getFullYear():"")}box.appendChild(el("h3","evh",h))}
const a=el("a","item");a.href=e.link;a.target="_blank";a.rel="noopener";
const im=el("div","img");if(e.image){const i=document.createElement("img");i.src=e.image;i.loading="lazy";i.referrerPolicy="no-referrer";i.onerror=()=>{i.remove();im.textContent=fd(s)};im.appendChild(i)}else im.textContent=fd(s);
const b=el("div","body"),m=el("div","meta");m.appendChild(el("span","src",e.venue||e.sport||e.source));let when=e.time?"kl. "+e.time:"";if(e.end!==e.start)when+=(when?" · ":"")+fd(s)+" – "+fd(pd(e.end));if(when)m.appendChild(document.createTextNode(" · "+when));
b.append(m,el("h2","",e.title));if(e.res)b.appendChild(el("p","","Úrslit: "+e.res));if(e.note){const tg=el("div","tags");e.note.split(" · ").forEach(x=>tg.appendChild(el("span","tag"+(x==="Ókeypis"?" free":""),x)));b.appendChild(tg)}
a.append(im,b);box.appendChild(a)})}
const FLAGIS="data:image/svg+xml,"+encodeURIComponent("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 25 18'><rect width='25' height='18' fill='#02529c'/><rect x='7' width='4' height='18' fill='#fff'/><rect y='7' width='25' height='4' fill='#fff'/><rect x='8' width='2' height='18' fill='#dc1e35'/><rect y='8' width='25' height='2' fill='#dc1e35'/></svg>");
const LAL={"Þór Þorlákshöfn":["Þór Þ.","Þór Þorl."],"Þór Þ.":["Þór Þorlákshöfn"],"Þór Ak.":["Þór","Þór Akureyri"],"Þór Akureyri":["Þór"],"Þór":["Þór Ak.","Þór Akureyri"]};
function logoUrl(n){n=(n||"").trim();if(!n)return"";if(/(^| )U-?20( |$)/i.test(n))return FLAGIS;const base=n.replace(/ (B|U|U[0-9]+|ungmenni)$/,"");const c=[n,base].concat(LAL[n]||[],LAL[base]||[]);for(const k of c)if(LOGOS[k])return LOGOS[k];for(const k of c){const k2=k.replace(/[.]/g,"");if(LOGOS[k2])return LOGOS[k2]}return""}
function lg(n){const u=logoUrl(n);if(!u)return null;const im=document.createElement("img");im.className="lgm";im.src=u;im.alt="";im.referrerPolicy="no-referrer";im.onerror=function(){im.remove()};return im}
function renderTab(box){const G=STAND.filter(g=>(!spSport||g.sport===spSport)&&(!spGen||g.gender===spGen)&&(!spTeam||g.rows.some(r=>r.me&&(r.t==="Þór Ak."?"Þór":r.t)===spTeam)));
if(!G.length){box.appendChild(el("div","sub","Engar töflur fundust."));return}
const SO=["Handbolti","Fótbolti","Körfubolti","Blak","Íshokkí"];G.sort((a,b)=>SO.indexOf(a.sport)-SO.indexOf(b.sport)||(a.gender<b.gender?-1:a.gender>b.gender?1:0));
G.forEach(g=>{const h=el("div","sph"),t=el("h3","evh",g.sport+" · "+g.gender+" · "+g.comp);t.style.margin="0";const a=el("a","","Nánar ›");a.href=g.link;a.target="_blank";a.rel="noopener";h.append(t,a);box.appendChild(h);
const anyD=g.rows.some(r=>r.d>0),anyG=g.rows.some(r=>r.g),cols=["#","Lið","L","U"].concat(anyD?["J"]:[]).concat(["T"]).concat(anyG?["Mörk"]:[]).concat(["Stig"]);
const tb=el("table","sptb"),hr=el("tr");cols.forEach(c=>hr.appendChild(el("th","",c)));tb.appendChild(hr);
g.rows.forEach(r=>{const tr=el("tr",r.me?"me":"");const v=[r.n,r.t,r.p,r.w].concat(anyD?[r.d]:[]).concat([r.l]).concat(anyG?[r.g]:[]).concat([r.pts]);v.forEach((x,i)=>{const td=el("td",i===v.length-1?"pt":"",i===1?"":String(x));if(i===1){const im=lg(x);if(im)td.appendChild(im);td.appendChild(document.createTextNode(String(x)))}tr.appendChild(td)});tb.appendChild(tr)});box.appendChild(tb)})}
const FLD={"mán":"mánudögum","þri":"þriðjudögum","mið":"miðvikudögum","fim":"fimmtudögum","fös":"föstudögum","lau":"laugardögum","sun":"sunnudögum"},FLO=["mán","þri","mið","fim","fös","lau","sun"];
function flDays(a){const d=FLO.filter(x=>(a||[]).includes(x)).map(x=>FLD[x]);return d.length?"Flogið á "+(d.length>1?d.slice(0,-1).join(", ")+" og "+d[d.length-1]:d[0]):""}
const FLN={"sun":0,"mán":1,"þri":2,"mið":3,"fim":4,"fös":5,"lau":6},FLCOL=["#0b6e99","#e8730c","#7c3aed","#0f766e"],FLMF=["janúar","febrúar","mars","apríl","maí","júní","júlí","ágúst","september","október","nóvember","desember"];
let flF="",flOut=null,flRet=null,flVm=null;
function flKey(d){return d.getFullYear()+"-"+d.getMonth()+"-"+d.getDate()}
function flIso(d){return d.getFullYear()+"-"+String(d.getMonth()+1).padStart(2,"0")+"-"+String(d.getDate()).padStart(2,"0")}
function flOn(f,d){return f.days.some(x=>FLN[x]===d.getDay())&&d>=pd(f.from)&&d<=pd(f.until)}
function flNext(W,t0){let d=new Date(t0);for(let i=0;i<500;i++){if(W.some(f=>flOn(f,d)))return d;d=new Date(d.getFullYear(),d.getMonth(),d.getDate()+1)}return null}
function flRange(f){const s=pd(f.start),e=pd(f.end),y=e.getFullYear();if(s.getFullYear()===y&&s.getMonth()===e.getMonth())return s.getDate()+"."+"–"+e.getDate()+". "+MON[e.getMonth()]+" "+y;return fd(s)+(s.getFullYear()!==y?" "+s.getFullYear():"")+" – "+fd(e)+" "+y}
function flSrc(f){return f.link&&f.link.indexOf("//")>0?f.link.split("//")[1].split("/")[0].replace("www.",""):""}
function flBtn(f,href,txt){const a=el("a","fbtn",txt);a.href=href;a.target="_blank";a.rel="noopener";return a}
function flTrip(f,t0){const c=el("div","fc"),top=el("div","ftop"),tt=el("div","");tt.appendChild(el("div","fr","Akureyri → "+f.to));tt.appendChild(el("div","fo",f.operator+" · leiguflug"));top.append(tt,el("div","fe",f.flag||"✈️"));c.appendChild(top);
c.appendChild(el("div","fwhen",flRange(f)));const dd=Math.round((pd(f.start)-t0)/864e5);c.appendChild(el("span","fpill"+(dd>0&&dd<=14?" w":""),dd>1?"Eftir "+dd+" daga":dd===1?"Á morgun":dd===0?"Í dag":"Ferðin er hafin"));
if(f.times)c.appendChild(el("div","fs","🕐 "+f.times));if(f.price)c.appendChild(el("div","fwhen",f.price));if(f.note)c.appendChild(el("div","fs",f.note));
const ft=el("div","ffoot");ft.appendChild(el("span","fs",flSrc(f)?"Heimild: "+flSrc(f):""));if(f.link)ft.appendChild(flBtn(f,f.link,f.linkText||"Skoða ›"));c.appendChild(ft);return c}
function flCal(W,t0){const c=el("div","fc"),sel=W.filter(f=>!flF||f.short===flF);if(!flVm)flVm=new Date(t0.getFullYear(),t0.getMonth(),1);
const last=W.reduce((m,f)=>pd(f.until)>m?pd(f.until):m,t0),lastM=new Date(last.getFullYear(),last.getMonth(),1),firstM=new Date(t0.getFullYear(),t0.getMonth(),1);
const nx=flNext(sel.length?sel:W,t0),ops=[...new Set(W.map(f=>f.operator))].join(", ");
c.appendChild(el("div","fo",ops+" · áætlunarflug"));c.appendChild(el("div","fr","Akureyri → "+W.map(f=>f.short||f.to).join(" og ")));
const nl=el("div","fs");if(nx){const fl=W.filter(f=>flOn(f,nx));nl.innerHTML="Næsta flug: <b>"+DAYS[nx.getDay()]+" "+fd(nx)+"</b> · "+fl.map(f=>f.short||f.to).join(" + ")}else nl.textContent="Engin flug framundan";c.appendChild(nl);
if(W.length>1){const ch=el("div","fch");["Allt",...W.map(f=>f.short||f.to)].forEach(x=>{const on=(x==="Allt"?!flF:x===flF),b=el("button","chip"+(on?" on":""),x);b.onclick=()=>{flF=(x==="Allt"?"":x);flOut=null;flRet=null;renderFl()};ch.appendChild(b)});c.appendChild(ch)}
const nav=el("div","fnav"),pv=el("button","",""),nm=el("button","","");pv.textContent="‹";nm.textContent="›";pv.disabled=flVm<=firstM;nm.disabled=flVm>=lastM;
pv.onclick=()=>{flVm=new Date(flVm.getFullYear(),flVm.getMonth()-1,1);renderFl()};nm.onclick=()=>{flVm=new Date(flVm.getFullYear(),flVm.getMonth()+1,1);renderFl()};
nav.append(pv,el("b","",FLMF[flVm.getMonth()]+" "+flVm.getFullYear()),nm);c.appendChild(nav);
const g=el("div","fgrid");FLO.forEach(x=>g.appendChild(el("div","h",x)));
const y=flVm.getFullYear(),m=flVm.getMonth(),st=(new Date(y,m,1).getDay()+6)%7,n=new Date(y,m+1,0).getDate();for(let i=0;i<st;i++)g.appendChild(el("div","",""));
for(let d=1;d<=n;d++){const dt=new Date(y,m,d),fl=sel.filter(f=>flOn(f,dt)),past=dt<t0,x=el("div","fx");
const isO=flOut&&flKey(flOut.d)===flKey(dt),isR=flRet&&flKey(flRet)===flKey(dt);
if(fl.length){x.classList.add("f");x.style.background=FLCOL[W.indexOf(fl[0])%FLCOL.length]}if(past)x.classList.add("past");if(flKey(dt)===flKey(t0))x.classList.add("td");if(isO||isR)x.classList.add("sel");
if(flOut&&!flRet&&dt>flOut.d&&flOn(flOut.f,dt))x.classList.add("cr");
if(isO)x.appendChild(el("small","","út"));else if(isR)x.appendChild(el("small","","heim"));x.appendChild(document.createTextNode(String(d)));
x.onclick=()=>{if(past)return;if(flOut&&flKey(flOut.d)===flKey(dt)){flOut=null;flRet=null}else if(fl.length&&(!flOut||flRet||dt<flOut.d||fl[0]!==flOut.f)){flOut={d:dt,f:fl[0]};flRet=null}else if(flOut&&!flRet&&dt>flOut.d&&flOn(flOut.f,dt)){flRet=dt}renderFl()};g.appendChild(x)}
c.appendChild(g);
const lg=el("div","fleg");W.forEach(f=>{const s=el("span","","");const i=el("i","");i.style.background=FLCOL[W.indexOf(f)%FLCOL.length];s.append(i,f.short||f.to);lg.appendChild(s)});c.appendChild(lg);
const dt=el("div","fdet");
if(flOut){const f=flOut.f;dt.innerHTML="<b>Út:</b> "+DAYS[flOut.d.getDay()]+" "+fd(flOut.d)+" · Akureyri → "+(f.short||f.to)+(flRet?"<br><b>Heim:</b> "+DAYS[flRet.getDay()]+" "+fd(flRet):"<br><span class=fs>Veldu heimferðardag á dagatalinu (merktir með brotalínu), eða bókaðu aðra leið.</span>");
const href=(flRet?f.bookRT:f.bookOW)||f.link;if(href)dt.appendChild(flBtn(f,href.replace("{dd}",flIso(flOut.d)).replace("{rd}",flRet?flIso(flRet):""),flRet?"Bóka fram og til baka á "+f.operator+" ›":"Bóka aðra leið á "+f.operator+" ›"));
dt.appendChild(el("div","fs","Tímar og verð sjást hjá "+f.operator+", og þar er hægt að breyta dögum."+(f.note?" "+f.note:"")))}
else dt.textContent="Smelltu á litaðan dag til að skoða flug og bóka.";c.appendChild(dt);return c}
function renderFl(){const n0=new Date(),t0=new Date(n0.getUTCFullYear(),n0.getUTCMonth(),n0.getUTCDate()),box=document.getElementById("fllist");document.getElementById("flchips").innerHTML="";box.innerHTML="";
const W=FLIGHTS.filter(f=>f.kind==="weekly"&&pd(f.until)>=t0),blocks=[];
if(W.length){const nx=flNext(W,t0);blocks.push({d:nx||new Date(9999,0,1),n:flCal(W,t0)})}
FLIGHTS.filter(f=>f.kind!=="weekly").forEach(f=>{const s=pd(f.start);if(s<t0)return;blocks.push({d:s,n:flTrip(f,t0)})});
if(!blocks.length){box.appendChild(el("div","sub","Engin flug skráð."));return}
blocks.sort((a,b)=>a.d-b.d);blocks.forEach(b=>box.appendChild(b.n));
box.appendChild(el("div","fnote","Upplýsingar eru skráðar eftir heimasíðum flugfélaga og ferðaskrifstofa og geta breyst. Staðfestu alltaf tíma og verð við bókun."))}
const nk=x=>(x==="Þór Ak."?"Þór":x||"").toLowerCase().replace(/[ .]/g,"");let HBL={},hbT=0,BBL={},bbT={};
const fid=e=>e.fiba||((e.live||"").match(/\/u\/KKI\/(\d+)/)||[])[1]||"";
function bbPoll(id){if(!API||!id||Date.now()-(bbT[id]||0)<25000)return;bbT[id]=Date.now();fetch(API+"/kki?id="+id).then(r=>r.json()).then(d=>{if(!d||!d.home)return;BBL[id]={h:d.home.score,a:d.away.score,st:d.state,period:d.period,pt:d.periodType,clock:d.clock||""};const v=document.getElementById("viewSp");if(v&&!v.hidden)renderSp()}).catch(function(){})}
const bbTxt=b=>b.pt==="OVERTIME"?"Framlenging "+b.clock:b.st==="break"?(b.period===2?"Hálfleikur":"Eftir "+b.period+". leikhluta"):b.period+". leikhluti "+b.clock;
const OLDT=["Þór/KA"];
function hbPoll(){if(!API||Date.now()-hbT<25000)return;hbT=Date.now();fetch(API+"/hb").then(r=>r.json()).then(d=>{const m={};["upcoming","finished","live"].forEach(k=>(d[k]||[]).forEach(g=>{m[nk(g.home.name)+"|"+nk(g.away.name)]={h:g.home.score,a:g.away.score,clock:g.clock,st:g.status,url:"https://www.hbstatz.is/"+(g.reportUrl||"").replace(/^[/]/,"")}}));HBL=m;const v=document.getElementById("viewSp");if(v&&!v.hidden)renderSp()}).catch(function(){})}
function renderSp(){const n0=new Date(),t=new Date(n0.getUTCFullYear(),n0.getUTCMonth(),n0.getUTCDate()),box=document.getElementById("splist"),dd=document.getElementById("spdd");
const TN=x=>x==="Þór Ak."?"Þór":x;const all=EVENTS.filter(e=>e.source==="Íþróttir");dd.innerHTML="";
const tb=document.getElementById("spteams");tb.innerHTML="";const TO=["Þór","KA","KA/Þór","SA"];const tms=[...new Set(all.flatMap(e=>(e.teams||[]).map(TN)).concat(STAND.flatMap(g=>g.rows.filter(r=>r.me).map(r=>TN(r.t)))))].filter(x=>OLDT.indexOf(x)<0).sort((a,b)=>(TO.indexOf(a)<0?9:TO.indexOf(a))-(TO.indexOf(b)<0?9:TO.indexOf(b)));
if(spTeam&&tms.indexOf(spTeam)<0)spTeam="";
if(tms.length>1)["Öll lið",...tms].forEach(x=>{const v=x==="Öll lið"?"":x,b=el("button","chip"+(v===spTeam?" on":""),x);b.onclick=()=>{spTeam=v;renderSp()};tb.appendChild(b)});
const sOrd=["Handbolti","Fótbolti","Körfubolti","Blak","Íshokkí"];const sps=new Set(["Fótbolti"].concat(all.filter(e=>!spTeam||(e.teams||[]).map(TN).indexOf(spTeam)>=0).map(e=>e.sport)));STAND.filter(g=>!spTeam||g.rows.some(r=>r.me&&TN(r.t)===spTeam)).forEach(g=>sps.add(g.sport));const sp=["Allt",...[...sps].sort((x,y)=>(sOrd.indexOf(x)<0?9:sOrd.indexOf(x))-(sOrd.indexOf(y)<0?9:sOrd.indexOf(y)))];if(spSport&&sp.indexOf(spSport)<0)spSport="";
const sg=document.getElementById("spseg");sg.innerHTML="";[["Næstu leikir","fix"],["Úrslit","res"],["Tafla","tab"]].forEach(a=>{const b=el("button",spMode===a[1]?"on":"",a[0]);b.onclick=()=>{spMode=a[1];renderSp()};sg.appendChild(b)});
const mkdd=(key,lab,def,opts,cur,set)=>{const w=el("div","ddw"),b=el("button","ddb"+(cur?" act":""));b.appendChild(el("span","",lab));b.appendChild(el("b","",cur||def));b.appendChild(el("i","","▾"));
b.onclick=e=>{e.stopPropagation();spOpen=(spOpen===key?"":key);renderSp()};w.appendChild(b);
if(spOpen===key){const m=el("div","ddm");opts.forEach(o=>{const v=o===def?"":o,i=el("button","ddo"+(v===cur?" on":""),o);i.onclick=e=>{e.stopPropagation();set(v);spOpen="";renderSp()};m.appendChild(i)});w.appendChild(m)}return w};
dd.appendChild(mkdd("sport","Íþrótt","Allt",sp,spSport,v=>{spSport=v}));dd.appendChild(mkdd("gen","Kyn","Allir",["Allir","Karlar","Konur"],spGen,v=>{spGen=v}));
if(spSport||spGen){const c=el("button","ddc","Hreinsa");c.onclick=()=>{spSport="";spGen="";spOpen="";renderSp()};dd.appendChild(c)}
const cmp=(a,b)=>a.start<b.start?-1:a.start>b.start?1:((a.time||"")<(b.time||"")?-1:1);
const spRes=(spMode==="res");box.innerHTML="";if(spMode==="tab"){renderTab(box);return}
const L=all.filter(e=>(!spSport||e.sport===spSport)&&(!spGen||e.gender===spGen)&&(!spTeam||(e.teams||[]).map(TN).indexOf(spTeam)>=0)&&(spRes?!!e.res:!e.res)).sort(spRes?(a,b)=>cmp(b,a):cmp);
if(!L.length){box.appendChild(el("div","sub",spRes?"Engin úrslit síðustu daga.":(spTeam?"Engir leikir framundan hjá "+spTeam+" í bili – sjáðu Töflu eða Úrslit.":"Engir leikir framundan.")));return}
const SPI={"Fótbolti":"⚽","Handbolti":"🤾","Körfubolti":"🏀","Blak":"🏐","Íshokkí":"🏒"};
function spLab(e){const d=el("div","lb");d.appendChild(el("span","sp",(SPI[e.sport]||"🏅")+" "+e.sport));if(e.gender)d.appendChild(el("span","gd"+(e.gender==="Konur"?" k":""),e.gender));return d}
function crest(n,cls){const w=(n||"").replace(/[^A-Za-zÀ-ÿÞþÐðÆæÖö ]/g,"").trim().split(" ").filter(Boolean);const c=(w.length>1?w.map(x=>x[0]).join("").slice(0,3):(w[0]||"?").slice(0,3)).toUpperCase();const d=el("div","cr"+(cls?" "+cls:""),c);const u=logoUrl(n);if(u){const im=document.createElement("img");im.src=u;im.alt="";im.referrerPolicy="no-referrer";im.onload=function(){d.textContent="";d.classList.add("lg");d.appendChild(im)};}return d}
function spInfo(e){const p=(e.note||"").split(" · "),home=p[0]==="Heimaleikur",away=p[0]==="Útileikur";const tm=e.title.split(" – ");return{home:home,away:away,t1:tm[0]||e.title,t2:tm[1]||"",rest:p.filter(x=>x!=="Heimaleikur"&&x!=="Útileikur")}}
const firstDay=L[0].start;let lastDay="";
L.forEach(e=>{const s=pd(e.start),I=spInfo(e),diff=Math.round((s-t)/864e5);
if(!spRes&&e.start!==lastDay){lastDay=e.start;box.appendChild(el("h3","evh",(diff===0?"Í dag · ":diff===1?"Á morgun · ":"")+DAYS[s.getDay()]+". "+fd(s)+(s.getFullYear()!==t.getFullYear()?" "+s.getFullYear():"")))}
if(spRes){const sc=(e.res||"").split("–"),a1=parseInt(sc[0]),a2=parseInt(sc[1]);const c=el("a","mc");c.href=e.link;c.target="_blank";c.rel="noopener";
const h=el("div","h2");h.appendChild(spLab(e));let bd="",bc="";if((I.home||I.away)&&!isNaN(a1)&&!isNaN(a2)){const m=I.home?a1:a2,o=I.home?a2:a1;bd=m>o?"Sigur":m<o?"Tap":"Jafntefli";bc=m>o?"":m<o?" l":" t"}if(bd)h.appendChild(el("span","badge"+bc,bd));c.appendChild(h);
c.appendChild(el("div","meta",DAYS[s.getDay()]+". "+fd(s)+(I.rest.length?" · "+I.rest.join(" · "):"")));
[[I.t1,a1,a1<a2,I.home],[I.t2,a2,a2<a1,I.away]].forEach(x=>{const r=el("div","tm"+(x[2]?" lose":""));r.appendChild(crest(x[0],x[3]?"":"o"));r.appendChild(el("div","n",x[0]));r.appendChild(el("div","s",isNaN(x[1])?"":String(x[1])));c.appendChild(r)});
box.appendChild(c);return}
if(!spRes&&I.t2&&e.start===firstDay){const c=el("a","next");c.href=e.link;c.target="_blank";c.rel="noopener";const hb=HBL[nk(I.t1)+"|"+nk(I.t2)],bb=e.sport==="Körfubolti"?BBL[fid(e)]:null,bon=bb&&bb.st!=="upcoming";c.appendChild(el("div","lab",diff===0?"Leikur dagsins":"Næsti leikur"));c.appendChild(spLab(e));
const v=el("div","vs"),L1=el("div",""),R1=el("div","");L1.appendChild(crest(I.t1,I.away?"o":""));L1.appendChild(el("div","n",I.t1));R1.appendChild(crest(I.t2,I.home?"o":""));R1.appendChild(el("div","n",I.t2));
const m=el("div","m",(diff===0?"Í dag":diff===1?"Á morgun":DAYS[s.getDay()]+". "+fd(s)));m.appendChild(el("b","",hb&&hb.st!=="upcoming"?hb.h+" – "+hb.a:bon?bb.h+" – "+bb.a:(e.time||"–")));if(I.rest[0])m.appendChild(document.createTextNode(I.rest[0]));v.append(L1,m,R1);c.appendChild(v);
const tp=(e.time||"").split(":"),ts=new Date(Date.UTC(s.getFullYear(),s.getMonth(),s.getDate(),+tp[0]||0,+tp[1]||0)),ms=ts-new Date();
if(API&&e.sport==="Handbolti"&&ms<=9e5&&ms>-108e5)hbPoll();if(API&&e.sport==="Körfubolti"&&fid(e)&&ms<=9e5&&ms>-108e5)bbPoll(fid(e));const bl=bon&&bb.st!=="finished",hl=(hb&&(hb.st==="live"||hb.st==="halftime"))||bl,fin=(hb&&hb.st==="finished")||(bon&&bb.st==="finished");if(fin||hl||(ms<=0&&ms>-108e5&&e.time)){const lv=el("div","live"+(fin?" fin":""));if(!fin)lv.appendChild(el("span","dot"));lv.appendChild(document.createTextNode(fin?"Leik lokið – sjá tölfræði ›":hl?"Í beinni · "+(bl?bbTxt(bb):hb.clock)+" – sjá beina tölfræði ›":"Leikur í gangi – sjá beina tölfræði ›"));c.appendChild(lv);const u=(hb&&hb.url)||e.live;if(u)c.href=u}if(hb&&hb.st!=="upcoming")c.appendChild(el("div","hbc","Staða og tölfræði frá hbstatz.is"));if(bon)c.appendChild(el("div","hbc","Staða frá FIBA LiveStats"));
if(ms>0){const cd=el("div","cd"),dd=Math.floor(ms/864e5),hh=Math.floor(ms%864e5/36e5),mm=Math.floor(ms%36e5/6e4);[[dd,"dagar"],[hh,"klst."],[mm,"mín."]].forEach(x=>{const d=el("div","");d.appendChild(el("b","",String(x[0])));d.appendChild(document.createTextNode(x[1]));cd.appendChild(d)});c.appendChild(cd)}
box.appendChild(c);return}
const c=el("a","row2");c.href=e.link;c.target="_blank";c.rel="noopener";const r1=el("div","r1");r1.appendChild(spLab(e));if(I.home||I.away)r1.appendChild(el("span","hu"+(I.home?" h":""),I.home?"Heima":"Úti"));c.appendChild(r1);
const r2=el("div","r2"),d=el("div","d");r2.style.gridTemplateColumns="56px 1fr";d.appendChild(el("b","",e.time||"–"));const w=el("div","");const tt=el("div","t");if(I.t1&&I.t2){const a1=lg(I.t1),a2=lg(I.t2);if(a1)tt.appendChild(a1);tt.appendChild(document.createTextNode(I.t1+" – "));if(a2)tt.appendChild(a2);tt.appendChild(document.createTextNode(I.t2))}else tt.textContent=e.title;w.appendChild(tt);w.appendChild(el("div","meta",I.rest.filter(Boolean).join(" · ")));r2.append(d,w);c.appendChild(r2);box.appendChild(c)})}
(function(){const p=document.createElement("div");p.id="ptr";const sp=document.createElement("span");p.appendChild(sp);document.body.appendChild(p);let y0=null,dy=0,busy=false;
function reset(){p.style.transition="transform .2s";p.style.transform="translateY(-60px)"}
document.addEventListener("touchstart",function(e){if(busy||window.scrollY>0||e.touches.length!==1){y0=null;return}y0=e.touches[0].clientY;dy=0;p.style.transition="none"},{passive:true});
document.addEventListener("touchmove",function(e){if(y0===null||busy)return;dy=e.touches[0].clientY-y0;if(dy<=0||window.scrollY>0){dy=0;reset();return}const k=Math.min(dy*0.5,70);sp.style.transform="rotate("+(dy*3)+"deg)";p.style.transform="translateY("+(k-60)+"px)"},{passive:true});
document.addEventListener("touchend",function(){if(y0===null)return;const go=dy>110;y0=null;if(go){busy=true;sp.style.transform="";p.classList.add("go");p.style.transition="transform .2s";p.style.transform="translateY(0)";setTimeout(function(){location.reload()},250)}else reset()},{passive:true});
document.addEventListener("touchcancel",function(){y0=null;reset()},{passive:true});})();
function svSt(){try{sessionStorage.setItem("st",JSON.stringify({v:1,spSport:spSport,spGen:spGen,spMode:spMode,spTeam:spTeam,evSrc:evSrc,flCat:flCat,ofCat:ofCat}))}catch(e){}}
["renderSp","renderEv","renderOf","renderFl"].forEach(function(n){const f=window[n];if(typeof f==="function")window[n]=function(){f.apply(null,arguments);svSt()}});
const ST0=(function(){let o={};try{o=JSON.parse(sessionStorage.getItem("st")||"{}")}catch(e){}return o})();
if(ST0.v){spSport=ST0.spSport||"";spGen=ST0.spGen||"";spMode=ST0.spMode||"fix";spTeam=ST0.spTeam||"";evSrc=ST0.evSrc||"Allt";flCat=ST0.flCat||"Allt";ofCat=ST0.ofCat||"Allt"}
(function(){let v="";try{v=(location.hash||"").slice(1);if(!v&&!location.hash)v=sessionStorage.getItem("flipi")||""}catch(e){}if(["ev","of","sp","fl"].indexOf(v)>=0)setView(v)})();
(function(){if(!API)return;let id="";try{id=localStorage.getItem("vid")||"";if(!id){id=Math.random().toString(36).slice(2)+Date.now().toString(36);localStorage.setItem("vid",id)}}catch(e){id="s"+Math.random().toString(36).slice(2)+Date.now().toString(36)}
let lastT=0,lastV="";function ping(){if(document.hidden)return;const v=window.CV||"news";if(v===lastV&&Date.now()-lastT<20000)return;lastT=Date.now();lastV=v;try{navigator.sendBeacon(API+"/visit",JSON.stringify({i:id,v:v}))}catch(e){}}
window.__ping=ping;ping();setInterval(ping,120000);document.addEventListener("visibilitychange",function(){if(!document.hidden)ping()})})();
setTimeout(function(){if(ST0.y&&ST0.w===(window.CV||"news"))window.scrollTo(0,ST0.y)},120);
function svY(){try{const o=JSON.parse(sessionStorage.getItem("st")||"{}");o.y=window.scrollY;o.w=window.CV||"news";sessionStorage.setItem("st",JSON.stringify(o))}catch(e){}}
window.addEventListener("pagehide",svY);document.addEventListener("visibilitychange",function(){if(document.hidden)svY()});
setInterval(function(){const v=document.getElementById("viewSp");if(v&&!v.hidden&&spMode==="fix"&&!spOpen)renderSp()},30000);renderWx();if(API&&WEATHER)fetch(API+"/vedur").then(r=>r.json()).then(v=>{if(v&&v.T!==null&&v.T!==undefined){WEATHER.now.T=v.T;WEATHER.now.F=v.F;WEATHER.now.D=v.D;WEATHER.now.night=v.night;renderWx()}}).catch(()=>{});render();side();strip();if(API)fetch(API+"/top").then(r=>r.json()).then(t=>{TOP=t;side();strip();if(cur==="Mest lesið")render()}).catch(()=>{});
</script></body></html>"""


COUNTER_URL = "https://akureyri-smellir.hermannh2000.workers.dev"  # slóð á Cloudflare Worker (fyllt út þegar hann er tilbúinn)


# ---------- Veður ----------
WX_ID = "3471"  # Akureyri hjá Veðurstofu Íslands
WX_URL = "https://xmlweather.vedur.is/?op_w=xml&lang=is&view=xml&ids=" + WX_ID


def _wx_get(kind):
    import xml.etree.ElementTree as ET
    req = urllib.request.Request(WX_URL + "&type=" + kind, headers={"User-Agent": "Mozilla/5.0 (AkureyriFrettir)"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return ET.fromstring(r.read())


def _wx_num(el, tag):
    try:
        return float((el.findtext(tag) or "").strip().replace(",", "."))
    except ValueError:
        return None


def read_weather():
    """Veðrið núna og spá næstu 3 daga á Akureyri (Veðurstofa Íslands). Fellur aftur á gömlu skrána ef þetta bregst."""
    now_utc = datetime.utcnow()  # Ísland er á UTC allt árið
    today = now_utc.strftime("%Y-%m-%d")
    pts = []
    for f in _wx_get("forec").iter("forecast"):
        ft = (f.findtext("ftime") or "").strip().replace(" ", "T")[:19]
        if ft:
            pts.append({"t": ft, "T": _wx_num(f, "T"), "F": _wx_num(f, "F"), "R": _wx_num(f, "R"),
                        "D": (f.findtext("D") or "").strip(), "W": (f.findtext("W") or "").strip()})
    if not pts:
        raise ValueError("engin spágögn")
    pts.sort(key=lambda x: x["t"])
    cur = None
    try:
        obs = []
        for o in _wx_get("obs").iter("station"):
            tm = (o.findtext("time") or "").strip().replace(" ", "T")[:19]
            if tm and _wx_num(o, "T") is not None:
                obs.append({"t": tm, "T": _wx_num(o, "T"), "F": _wx_num(o, "F"), "R": _wx_num(o, "R"),
                            "D": (o.findtext("D") or "").strip(), "W": (o.findtext("W") or "").strip()})
        if obs:
            cur = max(obs, key=lambda x: x["t"])
    except Exception as e:
        print("X  Veður (mæling): %s" % e)
    nowkey = now_utc.strftime("%Y-%m-%dT%H:%M:%S")
    nxt = next((x for x in pts if x["t"] >= nowkey), pts[0])
    if cur is None:
        cur = dict(nxt)
    elif not cur.get("W"):
        cur["W"] = nxt.get("W", "")
    if cur.get("R") is None:
        cur["R"] = nxt.get("R")  # mælingin hefur oft ekki lýsingu, notum spána fyrir sama tíma
    days = {}
    for x in pts:
        if x["t"][:10] > today:
            days.setdefault(x["t"][:10], []).append(x)
    out = []
    for d in sorted(days)[:3]:
        mid = min(days[d], key=lambda x: abs(int(x["t"][11:13]) - 12))  # spáin kl. 12:00
        if mid["T"] is None:
            continue
        out.append({"date": d, "T": mid["T"], "F": mid["F"], "D": mid["D"], "W": mid["W"], "R": mid.get("R")})
    if not out:
        raise ValueError("engin dagagögn")
    return {"upd": now_utc.strftime("%d.%m %H:%M"), "now": {"T": cur["T"], "F": cur["F"], "D": cur["D"], "W": cur["W"], "R": cur.get("R"), "night": _wx_night(now_utc)}, "days": out}


def _wx_night(t):
    """Nálgun á hvort er nótt á Akureyri (sólarris/sólsetur reiknað úr degi ársins)."""
    import math
    n = t.timetuple().tm_yday
    decl = math.radians(23.44) * math.sin(2 * math.pi * (284 + n) / 365)
    c = -math.tan(math.radians(65.68)) * math.tan(decl)
    if c >= 1:
        return True
    if c <= -1:
        return False
    half = math.degrees(math.acos(c)) / 15.0
    noon = 12 + 18.1 / 15.0
    h = t.hour + t.minute / 60.0
    return abs(h - noon) > half


def load_weather():
    try:
        w = read_weather()
        with open("weather.json", "w", encoding="utf-8") as f:
            json.dump(w, f, ensure_ascii=False, indent=1)
        print("OK Veður: %d° núna, %d dagar" % (round(w["now"]["T"] or 0), len(w["days"])))
        return w
    except Exception as e:
        print("X  Veður: %s – nota gömlu skrána" % e)
        return _load("weather.json", None)


CONTACT_EMAIL = "hjarta@hjartaakureyrar.is"  # netfang sem sýnt er í persónuverndartexta og í appinu (breyttu hér ef þú vilt annað)
PRIVACY_HTML = """<!doctype html><html lang="is"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="canonical" href="https://hjartaakureyrar.is/personuvernd.html"><title>Persónuverndarstefna – Hjarta Akureyrar</title>
<meta name="description" content="Persónuverndarstefna Hjarta Akureyrar: hvaða upplýsingar verða til þegar þú notar vefinn, í hvaða tilgangi og hver réttindi þín eru.">
<meta property="og:title" content="Persónuverndarstefna – Hjarta Akureyrar"><meta property="og:site_name" content="Hjarta Akureyrar">
<script>(function(){var t=null;try{t=localStorage.getItem("theme")}catch(e){}var d=t?t==="dark":!!(window.matchMedia&&matchMedia("(prefers-color-scheme: dark)").matches);var r=document.documentElement;if(d)r.classList.add("dark");r.style.colorScheme=d?"dark":"light"})()</script>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="site.css">
<style>.pp-date{color:var(--mute);font-size:14px;margin:6px 0 0}.prose ul{padding-left:20px}.pp-t{width:100%;border-collapse:collapse;font-size:15px;margin:10px 0 14px}.pp-t th,.pp-t td{text-align:left;vertical-align:top;padding:8px 10px 8px 0;border-bottom:1px solid var(--hair)}.pp-t th{font-size:13px;color:var(--mute);font-weight:600}.prose a{color:var(--green);text-decoration:underline;text-underline-offset:3px}.pp-wrap{overflow-x:auto}</style>
</head><body>
<div id="site-header"></div>
<main class="wrap">
<div class="page-h"><h1>Persónuverndarstefna Hjarta Akureyrar</h1><p class="pp-date">Síðast uppfært: 2. janúar 2027</p></div>
<article class="prose" style="margin-top:8px">
<h2 id="stutt">Í stuttu máli</h2>
<p>Hjarta Akureyrar safnar fréttum, viðburðum, íþróttaleikjum, flugi og öðru efni um Akureyri á einn stað. Við biðjum aldrei um nafn, netfang, kennitölu eða innskráningu, og við seljum hvorki né afhendum upplýsingar um notendur. Þessi stefna lýsir hvaða upplýsingar verða til þegar þú notar vefinn, í hvaða tilgangi og hver réttindi þín eru samkvæmt lögum nr. 90/2018 um persónuvernd og vinnslu persónuupplýsinga.</p>
<p>Ábyrgðaraðili: Hjarta Akureyrar ehf., Akureyri.<br>Netfang: <a href="mailto:__EMAIL__">__EMAIL__</a>.</p>
<h2 id="upplysingar">Hvaða upplýsingar verða til</h2>
<p>Við teljum notkun nafnlaust, til að vita hversu margir nota vefinn og hvað er skoðað. Það er það eina sem er sent til okkar.</p>
<div class="pp-wrap"><table class="pp-t"><thead><tr><th>Hvað</th><th>Til hvers</th><th>Hvar</th></tr></thead><tbody>
<tr><td>Tilviljanakennt auðkenni vafra</td><td>Telja notendur og heimsóknir</td><td>Í vafranum þínum og í talningarkerfi okkar</td></tr>
<tr><td>Hvaða síða er opin og hvenær</td><td>Sjá hvaða hlutar eru notaðir</td><td>Í talningarkerfi okkar</td></tr>
<tr><td>Smellur á frétt eða tilboð</td><td>Sýna „Mest lesið“ og vita hvað er vinsælt</td><td>Í talningarkerfi okkar, án auðkennis</td></tr>
</tbody></table></div>
<p>Auðkennið er búið til af handahófi í vafranum og tengist hvorki nafni né netfangi. Við skráum líka hvort tækið er sími, tölva eða spjaldtölva, en ekki gerð tækisins eða vafrans. Við vistum hvorki IP-tölu né staðsetningu og búum ekki til persónusnið. Vefurinn safnar ekki staðsetningu, tengiliðum, myndum eða hljóði.</p>
<h2 id="kokur">Vefkökur og geymsla í vafranum</h2>
<p>Vefurinn notar engar auglýsinga- eða rakningarkökur. Hann geymir aðeins smáar stillingar í vafranum þínum (localStorage) svo vefurinn muni val þitt: ljóst eða dökkt útlit, liðin sem þú hefur valið („Mín lið“), svar þitt við spurningu vikunnar og nafnlausa auðkennið sem notað er við talningu. Þessar upplýsingar fara ekki frá tækinu nema auðkennið við talningu. Þú getur eytt þeim hvenær sem er með því að hreinsa gögn vefsins í vafranum.</p>
<h2 id="thjonusta">Þjónusta annarra fyrirtækja</h2>
<p>Vefurinn notar nokkrar þjónustur til að virka. Þegar síða hleðst sér tækið þitt þessar þjónustur, eins og á flestum vefsíðum: GitHub Pages (hýsir vefsíðuna), Cloudflare (rekur nafnlausu talninguna), Google Fonts (letrið á vefnum) og YouTube/Google (bein útsending Akureyrarbæjar í veðurglugganum á forsíðunni). Myndir með fréttum, fasteignum og störfum eru sóttar beint af vefjum miðlanna og fyrirtækjanna sem eiga þær.</p>
<p>Við notum youtube-nocookie.com fyrir útsendinguna. Google getur samt sett kökur eða sambærilegt þegar hún hleðst. Hún hleðst þegar forsíðan er opnuð, nema stillingin „Draga úr hreyfingu“ sé virk í tækinu þínu.</p>
<p>Tenglar á aðra vefi: fréttir, viðburðir, leikir, flug, störf og fasteignir opna síður þeirra miðla og fyrirtækja sem eiga efnið. Þar gilda persónuverndarreglur þeirra, ekki okkar.</p>
<h2 id="efni">Efni frá öðrum og fyrirvari</h2>
<p>Við skrifum ekki fréttirnar sjálf. Efnið kemur frá miðlunum, félögunum og fyrirtækjunum sem eiga það, og við birtum aðeins fyrirsögn, upphaf og mynd ásamt tengli á upprunann. Höfundarréttur er hjá eigendum efnisins.</p>
<ul>
<li>Upplýsingar um viðburði, leiki, flug, opnunartíma, störf og fasteignir eru sóttar sjálfkrafa af vefjum annarra og geta verið rangar, úreltar eða breyst án fyrirvara.</li>
<li>Staðfestu alltaf tíma, verð og aðrar upplýsingar hjá viðkomandi aðila áður en þú bókar, kaupir eða mætir.</li>
<li>Hjarta Akureyrar ehf. ber ekki ábyrgð á tjóni sem rekja má til rangra upplýsinga frá öðrum eða til þess að vefurinn liggi niðri.</li>
<li>Eigandi efnis sem vill að það sé fjarlægt eða leiðrétt getur haft samband og við bregðumst við eins fljótt og hægt er.</li>
</ul>
<h2 id="auglysingar">Auglýsingar og tilboð</h2>
<p>Auglýsingar og tilboð koma beint frá fyrirtækjum á Akureyri og eru merkt sem slík. Við notum engin auglýsinganet og birtum ekki auglýsingar sem byggja á því hvað þú hefur skoðað. Auglýsendur fá aldrei upplýsingar um einstaka notendur. Tilboðin sjálf eru á ábyrgð fyrirtækjanna sem bjóða þau.</p>
<h2 id="rettindi">Geymsla, réttindi og ábendingar</h2>
<ul>
<li><b>Varðveisla:</b> talningargögn eru geymd nafnlaust og notuð í samantektir. Ítarlegum talningargögnum er eytt eftir 12 mánuði.</li>
<li><b>Réttindi þín:</b> þú átt rétt á að vita hvaða upplýsingar eru unnar um þig, fá þær leiðréttar eða þeim eytt og andmæla vinnslu. Þar sem við vitum ekki hver þú ert getum við yfirleitt ekki tengt gögn við þig, en hafðu samband á <a href="mailto:__EMAIL__">__EMAIL__</a> og við hjálpum eins og hægt er.</li>
<li><b>Börn:</b> vefurinn er fyrir almenning og safnar engum upplýsingum sem gera kleift að bera kennsl á notendur, börn sem fullorðna.</li>
<li><b>Breytingar:</b> ef stefnan breytist birtum við nýja útgáfu hér með dagsetningu.</li>
<li><b>Ábendingar:</b> sendu ábendingar og spurningar á <a href="mailto:__EMAIL__">__EMAIL__</a>. Þú átt einnig rétt á að leita til Persónuverndar (<a href="https://www.personuvernd.is" target="_blank" rel="noopener">personuvernd.is</a>).</li>
</ul>
</article>
</main>
<div id="site-footer"></div>
<script src="site.js"></script>
<script>AB.page({ page: "personuvernd", view: "more" });</script>
</body></html>"""


def write_html(items, events=None, offers=None, stand=None, flights=None, weather=None):
    wxdata = json.dumps(weather, ensure_ascii=False).replace("</", "<\\/")
    fldata = json.dumps(flights or [], ensure_ascii=False).replace("</", "<\\/")
    stdata = json.dumps(stand or [], ensure_ascii=False).replace("</", "<\\/")
    ofdata = json.dumps(offers or [], ensure_ascii=False).replace("</", "<\\/")
    data = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    evdata = json.dumps(events or [], ensure_ascii=False).replace("</", "<\\/")
    logos = dict(HOCKEY_LOGOS)  # íshokkí: IIHF-síðan er ekki með merki, þau koma frá Wikipedia
    logos.update(LOGOS)
    try:
        logos.update(_load("logos_manual.json", {}) or {})  # merki sem þú setur sjálf(ur) ganga fyrir
    except Exception:
        pass
    for t in OLD_TEAMS:  # hætt lið eru ekki lengur sýnd neins staðar
        logos.pop(t, None)
    try:  # sama merkjaskrá fyrir appið
        with open("logos.json", "w", encoding="utf-8") as lf:
            json.dump(logos, lf, ensure_ascii=False)
    except Exception:
        pass
    logodata = json.dumps(logos, ensure_ascii=False).replace("</", "<\\/")
    page = HTML.replace("__WEATHER__", wxdata).replace("__FLIGHTS__", fldata).replace("__LOGOS__", logodata).replace("__STAND__", stdata).replace("__OFFERS__", ofdata).replace("__EVENTS__", evdata).replace("__DATA__", data).replace("__API__", COUNTER_URL)
    # Nýja forsíðan (index.html) er föst skrá í repo-inu sem sækir JSON-skrárnar sjálf (2026-12-05).
    # Gamla síðan, með öllum listum og síum, er skrifuð hér sem gamla.html („Sjá allt“ á forsíðunni vísar þangað).
    with open("gamla.html", "w", encoding="utf-8") as f:
        f.write(page)
    try:
        with open("personuvernd.html", "w", encoding="utf-8") as pf:
            pf.write(PRIVACY_HTML.replace("__EMAIL__", CONTACT_EMAIL))
    except Exception:
        pass


DEEP_UA = {"User-Agent": "AkureyriFrettir/0.1 (+https://github.com/hermannhelgi4/akureyri-frettir)"}
DEEP_KEYWORDS = [k for k in KEYWORDS if k != "samherj"]  # Samherji kemur oft fyrir í fréttum sem eru ekki um Akureyri
DEEP_BUDGET = 200  # mest svo margar fréttasíður sóttar í hverri keyrslu
DEEP_BUDGET_FAST = 60  # í hraðri keyrslu (--frettir)
_robots = {}


# Greining landsmiðla (2026-12-18): hvað gerist við veitu, robots.txt og lestur greina í keyrslunni – skrifað í midlar.json
# („landsmidlar“), því Actions-loggar eru ekki aðgengilegir án innskráningar. Engin efnisgögn, aðeins stöðutextar og talningar.
DIAG = {"robots": {}, "veitur": {}, "lestur": {}}


def _diag_read(url, ok, err=None):
    d = DIAG["lestur"].setdefault(urlparse(url).netloc, {"tokst": 0, "mistokst": 0, "bannad_robots": 0, "sidasta_villa": None})
    if ok == "robots":
        d["bannad_robots"] += 1
    elif ok:
        d["tokst"] += 1
    else:
        d["mistokst"] += 1
        d["sidasta_villa"] = str(err)[:200]


def allowed(url):
    """Virðir robots.txt: sækir aðeins síður sem vefurinn leyfir sjálfvirkan aðgang að."""
    u = urlparse(url)
    base = "%s://%s" % (u.scheme, u.netloc)
    rp = _robots.get(base)
    if rp is None:
        rp = urllib.robotparser.RobotFileParser()
        try:
            req = urllib.request.Request(base + "/robots.txt", headers=DEEP_UA)
            with OPENER.open(req, timeout=10) as r:
                rp.parse(r.read().decode("utf-8", "ignore").splitlines())
            rp.modified()
            DIAG["robots"][u.netloc] = "lesið (HTTP 200)"
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                rp.disallow_all = True
            else:
                rp.allow_all = True
            DIAG["robots"][u.netloc] = "HTTP %d → %s" % (e.code, "allt bannað" if e.code in (401, 403) else "allt leyft")
        except Exception as e:
            rp.disallow_all = True
            DIAG["robots"][u.netloc] = "villa → allt bannað (%s)" % str(e)[:150]
        _robots[base] = rp
    return rp.can_fetch("AkureyriFrettir", url)


def deep_check(url):
    """Les málsgreinar fréttarinnar og athugar hvort hún fjallar um Akureyri. Texti er ekki vistaður.
    True/False = niðurstaða, None = tókst ekki (reynt aftur næst)."""
    try:
        req = urllib.request.Request(url, headers=DEEP_UA)
        with OPENER.open(req, timeout=15) as r:
            page = r.read(400000).decode("utf-8", "ignore")
    except Exception:
        return None
    page = re.sub(r"<(nav|aside|footer|header|script|style|noscript)\b.*?</\1>", " ", page, flags=re.S | re.I)
    paras = [clean(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", page, re.S | re.I)]
    paras = [p for p in paras if len(p) > 40]
    if not paras:
        return "ólesanleg"  # engar málsgreinar í HTML (t.d. síða teiknuð með JavaScript)
    lead = " ".join(paras[:3]).lower()
    body = " ".join(paras).lower()
    if any(k in lead for k in DEEP_KEYWORDS):
        return True
    return sum(body.count(k) for k in DEEP_KEYWORDS) >= 2


# ---------------------------------------------------------------------------
# Viðburðir: lesnir beint úr HTML á vefjum sem bjóða ekki upp á veitu.
# Hver vefur fær sinn lesara. Ef lesari finnur ekkert helst fyrri listi og viðvörun birtist í loggnum.
# ---------------------------------------------------------------------------
from html.parser import HTMLParser
from datetime import date, timedelta
from urllib.parse import urljoin

MONTHS_IS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "maí": 5, "mai": 5, "jún": 6, "jun": 6, "júl": 7, "jul": 7,
             "ágú": 8, "agu": 8, "sep": 9, "okt": 10, "nóv": 11, "nov": 11, "des": 12}
MONTHS_EN = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8,
             "sep": 9, "oct": 10, "nov": 11, "dec": 12}
_MON = r"(jan|feb|mar|apr|maí|mai|jún|jun|júl|jul|ágú|agu|sep|okt|nóv|nov|des)[a-záéíóúýþæö]*\.?"
RANGE_RE = re.compile(r"(\d{1,2})\.?\s*(?:" + _MON + r")?\s*[-–—]\s*(\d{1,2})\.?\s*" + _MON + r"(?:\s+(20\d\d))?", re.I)
SINGLE_RE = re.compile(r"(\d{1,2})\.\s*" + _MON + r"(?:\s+(20\d\d))?", re.I)
TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")
BLOCK_TAGS = {"p", "div", "li", "br", "h1", "h2", "h3", "h4", "h5", "tr", "td", "section", "article", "time"}


def _on_or_after(day, mon, today, year=None):
    if year:
        return date(year, mon, day)
    for y in (today.year, today.year + 1):
        try:
            d = date(y, mon, day)
        except ValueError:
            continue
        if d >= today:
            return d
    return None


def parse_dates(text, today):
    """Finnur dagsetningu eða tímabil í texta eins og '9. okt', '9.-10. okt' eða '27. nóv - 4. des'.
    Skilar (upphaf, endir) eða None. Ártal er valið þannig að endirinn sé í dag eða síðar."""
    try:
        m = RANGE_RE.search(text)
        if m:
            d1, mo1, d2, mo2, yr = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)
            m2 = MONTHS_IS[mo2.lower()]
            m1 = MONTHS_IS[mo1.lower()] if mo1 else m2
            end = _on_or_after(int(d2), m2, today, int(yr) if yr else None)
            if end is None:
                return None
            start = date(end.year, m1, int(d1))
            if start > end:
                start = date(end.year - 1, m1, int(d1))
            return start, end
        m = SINGLE_RE.search(text)
        if m:
            d = _on_or_after(int(m.group(1)), MONTHS_IS[m.group(2).lower()], today, int(m.group(3)) if m.group(3) else None)
            return (d, d) if d else None
    except (ValueError, KeyError):
        return None
    return None


def strip_dates(text):
    text = RANGE_RE.sub(" ", text)
    text = SINGLE_RE.sub(" ", text)
    text = TIME_RE.sub(" ", text)
    text = re.sub(r"\b(kl|klukkan)\.?\b", " ", text, flags=re.I)
    return re.sub(r"\s+", " ", text).strip(" -–—·|,.:")


class _Flat(HTMLParser):
    """Flatar HTML í runu af (texti | tengill | mynd) til að auðvelt sé að finna tengla og textann í kringum þá."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.t, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style", "noscript"):
            self.skip += 1
        elif tag == "a":
            self.t.append(("a", a.get("href") or ""))
        elif tag == "img":
            self.t.append(("img", a.get("src") or a.get("data-src") or "", a.get("alt") or ""))
        if tag in BLOCK_TAGS:
            self.t.append(("t", " | "))

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self.skip = max(0, self.skip - 1)
        elif tag == "a":
            self.t.append(("/a",))
        if tag in BLOCK_TAGS:
            self.t.append(("t", " | "))

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.t.append(("t", data))


def _txt(tokens):
    return clean(" ".join(x[1] for x in tokens if x[0] == "t")).strip(" |")


def link_groups(page, href_re):
    """Skilar lista yfir tengla sem passa við mynstur: {href, text, imgs, before, after}.
    Sömu tenglar sem koma tvisvar (mynd + titill) eru sameinaðir."""
    p = _Flat()
    p.feed(page)
    toks, found = p.t, []
    i = 0
    while i < len(toks):
        if toks[i][0] == "a" and href_re.search(toks[i][1]):
            j, inside = i + 1, []
            while j < len(toks) and toks[j][0] not in ("/a", "a"):
                inside.append(toks[j])
                j += 1
            found.append({"href": toks[i][1], "i": i, "j": j, "inside": inside})
            i = j
        else:
            i += 1
    groups = []
    for f in found:
        if groups and groups[-1]["href"] == f["href"]:
            g = groups[-1]
            g["inside"] += f["inside"]
            g["j"] = f["j"]
        else:
            groups.append({"href": f["href"], "i": f["i"], "j": f["j"], "inside": list(f["inside"])})
    out = []
    for k, g in enumerate(groups):
        lo = groups[k - 1]["j"] if k else max(0, g["i"] - 40)
        hi = groups[k + 1]["i"] if k + 1 < len(groups) else min(len(toks), g["j"] + 40)
        out.append({
            "href": g["href"],
            "text": _txt(g["inside"]),
            "imgs": [x for x in g["inside"] if x[0] == "img"],
            "before": _txt(toks[max(lo, g["i"] - 40):g["i"]])[-160:],
            "after": _txt(toks[g["j"]:min(hi, g["j"] + 40)])[:160],
        })
    return out


def fetch_page(url):
    if not allowed(url):
        raise RuntimeError("robots.txt bannar aðgang að " + url)
    req = urllib.request.Request(url, headers=DEEP_UA)
    with OPENER.open(req, timeout=20) as r:
        return r.read(2000000).decode("utf-8", "ignore")


READ_MORE_RE = re.compile(r"^(?:lesa\s+meira|lesa\s+nánar|meira|nánar)\b[\s:.\-–—]*|[\s:.\-–—]*\b(?:lesa\s+meira|lesa\s+nánar)\s*$", re.I)


def clean_title(t):
    t = READ_MORE_RE.sub("", t or "")
    t = READ_MORE_RE.sub("", t)
    return t.strip(" -–—·|,.:")


def _first_part(text):
    """Fyrsti hluti texta (aðskilinn með |) sem er ekki bara dagsetning eða tími."""
    for part in text.split("|"):
        p = clean_title(strip_dates(part))
        if len(p) >= 3:
            return p
    return ""


def _slug_title(slug):
    return slug.replace("-", " ").strip().capitalize()


MAK_CATS = {"2012-2013": "Leiksýningar", "2013-2014": "Tónleikar", "midar": "Uppistand", "fyrir-born": "Fyrir börn"}  # (midar-1 = „Ýmsir viðburðir“, segir ekkert)
_MAK_TOKEN = re.compile(r"(?<![\w-])(2012-2013|2013-2014|midar-1|midar|fyrir-born)(?![\w-])")


def mak_categories(page):
    """Flokkur hvers viðburðar eins og MAK skráir hann í sjálfri síðunni (ef hann finnst): {slug: flokkur}."""
    anchors = [(m.start(), m.end(), m.group(1)) for m in re.finditer(r'href="(?:https?://[^"/]+)?/is/vidburdir/([^"/?#]+)/?"', page)]
    out, prev_end, i = {}, 0, 0
    while i < len(anchors):
        slug = anchors[i][2]
        j = i
        while j + 1 < len(anchors) and anchors[j + 1][2] == slug:
            j += 1
        lo = max(prev_end, anchors[i][0] - 800)
        sel = page.rfind("</select>", 0, anchors[i][0])
        if sel >= 0:
            lo = max(lo, sel + 9)  # flokkavalmyndin sjálf er ekki hluti af spjaldinu
        chunk = page[lo:anchors[j][1]]
        toks = set(_MAK_TOKEN.findall(chunk))
        if len(toks) == 1:
            t = next(iter(toks))
            if t in MAK_CATS:
                out[slug] = MAK_CATS[t]
        prev_end = anchors[j][1]
        i = j + 1
    return out


MAK_BASE = "https://menningarfelag.is/vidburdir/"  # nýr vefur MAK (mak.is vísar þangað frá des. 2026)
MAK_TIX = re.compile(r'href="https://checkout\.tix\.is/[^"]*?/tickets/(\d+)/(?:(\d+)/?)?"')
MAK_SPAN = re.compile(r'(\d{1,2})\.\s*(?:([A-Za-zÁÐÉÍÓÚÝÞÆÖáðéíóúýþæö]+)\.?\s*(?=[-–]))?(?:[-–]\s*(\d{1,2})\.\s*)?([A-Za-zÁÐÉÍÓÚÝÞÆÖáðéíóúýþæö]+)\b')
MAK_SOLD = re.compile(r">\s*(?:UPPSELT|Uppselt)\s*!?\s*<")  # hnappur/merki sem segir „Uppselt“ (ekki orð í lýsingu)


def _mak_mon(w):
    return MONTHS_IS.get((w or "").lower()[:3])


def mak_hall(raw):
    """„Hof-Hamraborg“ → „Hamraborg, Hof“; „Hamrar“ → „Hamrar, Hof“; „Samkomuhúsið“ helst."""
    raw = html.unescape(raw or "").strip()
    rest = re.sub(r"^hof\s*[-–]\s*", "", raw, flags=re.I).strip()
    return rest + ", Hof" if rest.lower() in HOF_HALLS else raw


def mak_cat(flokkar):
    f = (flokkar or "").split()
    if "leikhus" in f:
        return "leikhús"
    if "tonleikar" in f:
        return "tónleikar"
    if "uppistand" in f:
        return "uppistand"
    if "barna" in f or "fjolskyldan" in f:
        return "fjölskyldan"
    return ""


def read_mak(today):
    """Menningarfélag Akureyrar (Hof, Samkomuhúsið o.fl.) af menningarfelag.is/vidburdir/.
    Hvert spjald: titill, dagur/dagar (ár úr data-month), tími, salur og „Kaupa miða“-tengill á Tix (eventId[/dateId])."""
    page = fetch_page(MAK_BASE)
    by = {}
    for b in page.split('<div class="emc-item"')[1:]:
        link = re.search(r'data-href="([^"]+)"', b)
        mo = re.search(r'data-month="(\d{4})-(\d{2})"', b)
        h2 = re.search(r"<h2[^>]*>(.*?)</h2>", b, re.S)
        if not (link and mo and h2):
            continue
        spans = [clean(html.unescape(re.sub(r"<[^>]+>", "", x))) for x in re.findall(r'<span class="gb-text text-md-[^"]*"[^>]*>(.*?)</span>', b, re.S)]
        ds = next((x for x in spans if MAK_SPAN.search(x)), "")
        m = MAK_SPAN.search(ds)
        if not m:
            continue
        y = int(mo.group(1))
        mon2 = _mak_mon(m.group(4))
        mon1 = _mak_mon(m.group(2)) or mon2
        if not mon2:
            continue
        try:
            d1 = date(y, mon1, int(m.group(1)))
            d2 = date(y + (1 if mon2 < mon1 else 0), mon2, int(m.group(3))) if m.group(3) else d1
        except ValueError:
            continue
        tm = next((x for x in spans if TIME_RE.fullmatch(x or "")), "")
        hall = next((x for x in spans if x and x != ds and x != tm), "")
        img = re.search(r'<img[^>]+src="([^"]+)"', b)
        url = link.group(1)
        e = by.get(url)
        if not e:
            e = by[url] = {"title": clean(html.unescape(re.sub(r"<[^>]+>", "", h2.group(1))))[:140], "source": "MAK / Hof", "link": url,
                           "start": d1.isoformat(), "end": d2.isoformat(), "time": tm, "image": img.group(1) if img else None,
                           "note": "", "cat0": mak_cat((re.search(r'data-flokkar="([^"]*)"', b) or [None, ""])[1]),
                           "venue": mak_hall(hall), "_dates": {}}
        e["start"], e["end"] = min(e["start"], d1.isoformat()), max(e["end"], d2.isoformat())
        for eid, did in MAK_TIX.findall(b):
            e.setdefault("tix", eid)
            if did and d1 == d2:
                e["_dates"][d1.isoformat()] = did
        if MAK_SOLD.search(b) and d1 == d2:
            e.setdefault("_sold", []).append(d1.isoformat())
    events = []
    for e in by.values():
        if len(e["_dates"]) == 1 and e["start"] == e["end"]:
            e["tixDate"] = next(iter(e["_dates"].values()))
        e["tixDates"] = e.pop("_dates")
        sold = e.pop("_sold", [])
        if sold and e["start"] == e["end"]:
            e["makSold"] = True
        if not e["tixDates"]:
            e.pop("tixDates")
        events.append(e)
    print("   MAK (menningarfelag.is): %d viðburðir, %d með Tix-tengil" % (len(events), sum(1 for e in events if e.get("tix"))))
    return events


def read_graeni(today):
    """Græni hatturinn. Dagsetning með ártali er í slóð hvers viðburðar."""
    base = "https://www.graenihatturinn.is/is"
    page = fetch_page(base)
    pat = re.compile(r"/is/[^/?#]+-(\d{2})-([a-z]{3})-(\d{4})/eid/(\d+)", re.I)
    badges = [("SOLD OUT", "Uppselt"), ("FÁIR MIÐAR", "Fáir miðar"), ("NEW EVENT", "Nýtt")]
    events = []
    for g in link_groups(page, pat):
        m = pat.search(g["href"])
        try:
            d = date(int(m.group(3)), MONTHS_EN[m.group(2).lower()], int(m.group(1)))
        except (ValueError, KeyError):
            continue
        link = urljoin(base, g["href"])
        text = g["text"].replace("|", " ")
        notes = []
        for raw, label in badges:
            if raw.lower() in text.lower():
                notes.append(label)
                text = re.sub(re.escape(raw), " ", text, flags=re.I)
        price = re.search(r"(\d{1,3}(?:\.\d{3})*)\s*kr", text, re.I)
        if price:
            notes.append(price.group(1) + " kr.")
        title = re.split(r"Græni hatturinn|Hafnarstræti", text)[0]
        title = re.sub(r"\d{1,2}\s+[A-Za-z]+\s+20\d\d.*$", "", title)
        title = clean(title).strip(" -–—·|,.:")
        if len(title) < 2 and g["imgs"]:
            title = clean(g["imgs"][0][2])
        if len(title) < 2:
            slug = g["href"].rstrip("/").split("/")[-3] if "/eid/" in g["href"] else g["href"]
            title = _slug_title(re.sub(r"-\d{2}-[a-z]{3}-\d{4}$", "", slug))
        img = urljoin(base, g["imgs"][0][1]) if g["imgs"] and g["imgs"][0][1] else None
        events.append({"title": title[:140], "source": "Græni hatturinn", "link": link, "start": d.isoformat(),
                       "end": d.isoformat(), "time": "", "image": img, "note": " · ".join(notes)})
    return events


# --- Upplýsingar af síðu hvers viðburðar (sýningar og tímar) ---
SHOW_RE = re.compile(r"\b(\d{1,2})\s*\.?\s*(jan|feb|mar|apr|maí|mai|jún|jun|júl|jul|ágú|agu|sep|okt|nóv|nov|des)\b\.?"
                     r"(?:\s+([01]?\d|2[0-3]):([0-5]\d))?", re.I)
DETAIL_TTL = 2 * 24 * 3600  # síða hvers viðburðar er sótt aftur í fyrsta lagi á 2ja daga fresti
DETAIL_VER = 6  # hækkað þegar lesarinn bætir við upplýsingum, svo gömul gögn séu sótt aftur


def main_text(page):
    """Texti aðalefnis síðunnar (<main>), án valmyndar og fótar."""
    m = re.search(r"<main.*?</main>", page, re.S | re.I)
    return page_text(m.group(0) if m else page)


def page_text(page):
    p = _Flat()
    p.feed(page)
    t = " ".join(x[1] for x in p.t if x[0] == "t")
    return re.sub(r"\s+", " ", re.sub(r"\|", " ", t)).strip()


def mak_showings(page):
    """MAK-síður eru með lista 'Dags Tími' með hverri sýningu, t.d. '09 .okt 20:00 11 .okt 20:00'."""
    t = page_text(page)
    for m in re.finditer(r"\bDags\b(.{0,1800}?)(?:\bVerð\b|Kaupa miða)", t):
        found = [(int(d), MONTHS_IS[mo.lower()], ("%02d:%s" % (int(h), mi)) if h else "")
                 for d, mo, h, mi in SHOW_RE.findall(m.group(1))]
        if found:
            return found
    return []


def showings_to_dates(showings, base):
    """Ártalið er ekki á síðunni: byrjar á ári upphafsdags og hækkar þegar mánuðir hefjast aftur."""
    out, y, prev = [], base.year, None
    for d, mo, tm in showings:
        try:
            dt = date(y, mo, d)
            if prev and dt < prev:
                y += 1
                dt = date(y, mo, d)
            elif not prev and dt < base - timedelta(days=200):
                y += 1
                dt = date(y, mo, d)
        except ValueError:
            continue
        prev = dt
        out.append((dt, tm))
    return out


def _og(page):
    for pat in (r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)',
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']'):
        m = re.search(pat, page, re.I)
        if m:
            return html.unescape(m.group(1))
    return ""


EV_IMG_CAP = 15          # mest svona margar viðburðasíður sóttar í hverri keyrslu til að finna mynd
EV_IMG_RETRY = 86400     # síða sem gaf enga mynd er reynd aftur eftir sólarhring
_BG_RE = re.compile(r"""background(?:-image)?\s*:[^;"'>]*?url\(\s*(?:&quot;|["'])?([^"')&]+?)(?:&quot;|["'])?\s*\)""", re.I)


def page_image(page, url):
    """Mynd viðburðar af síðu hans: og:image, annars fyrsta CSS background-image. Afstæð slóð → full https-slóð.
    Skilar "" ef engin mynd (eða aðeins merki/deilimynd vefsins finnst)."""
    cands = [_og(page)] + [html.unescape(m.group(1)) for m in _BG_RE.finditer(page or "")]
    for c in cands:
        c = (c or "").strip()
        if not c or c.startswith("data:"):
            continue
        full = urljoin(url, c)
        if full.startswith("http://"):
            full = "https://" + full[7:]
        if not full.startswith("https://") or re.search(r"(?i)logo|favicon|icon|placeholder|default[-_]?share", full):
            continue
        return full
    return ""


def fill_event_images(events, imgs):
    """Varaleið (ekki íþróttaleikir): viðburður án myndar fær og:image (eða background-image) af síðu sinni.
    Niðurstaðan geymist í events_img.json (slóð → mynd; misheppnað: "miss:<slóð>" → tími). Ef síða svarar ekki
    stöðvast ekkert – viðburðurinn birtist áfram án myndar."""
    now, fetched, got = time.time(), 0, 0
    for e in events:
        if e.get("image") or e.get("sport") or not str(e.get("link", "")).startswith("http"):
            continue
        link = e["link"]
        if imgs.get(link):
            e["image"] = imgs[link]
            continue
        if now - float(imgs.get("miss:" + link) or 0) < EV_IMG_RETRY or fetched >= EV_IMG_CAP:
            continue
        fetched += 1
        try:
            im = page_image(fd_fetch(link), link)
        except Exception as ex:
            print("   Mynd viðburðar: tókst ekki að sækja %s (%s)" % (link, str(ex)[:80]))
            im = ""
        if im:
            imgs[link] = im
            imgs.pop("miss:" + link, None)
            got += 1
            for x in events:  # aðrar sýningar sama viðburðar
                if x.get("link") == link and not x.get("image") and not x.get("sport"):
                    x["image"] = im
        else:
            imgs["miss:" + link] = now
    if fetched:
        print("Myndir viðburða af síðu viðburðar (og:image/background): %d síður sóttar, %d myndir fundust" % (fetched, got))


FREE_RE = re.compile(r"enginn\s+aðgangseyrir|ókeypis|frítt|frír\s+aðgangur|aðgangur\s+frír", re.I)
NUM = r"(\d{1,3}(?:\.\d{3})*)"
PRICE_RE = re.compile(NUM + r"(?:\s*[-–]\s*" + NUM + r")?\s*(?:kr|isk)\b", re.I)


def parse_price(text):
    """Finnur verð í texta síðu: 'Verð: 7.900 kr.', 'Verð frá - 6.900 kr.' eða 'Verð: Enginn aðgangseyrir'."""
    for m in re.finditer(r"\bVerð\b(\s*frá)?\s*[-–:]*\s*(.{0,45})", text, re.I):
        seg, fra = m.group(2), bool(m.group(1))
        if FREE_RE.search(seg):
            return "Ókeypis"
        pm = PRICE_RE.search(seg)
        if pm:
            lo, hi = pm.group(1), pm.group(2)
            if hi:
                return "%s–%s kr." % (lo, hi)
            return ("Frá %s kr." if fra else "%s kr.") % lo
    return ""


HOF_HALLS = {"hamraborg", "hamrar", "naust", "nausti", "kaldi", "setberg", "black box"}


def mak_venue(page):
    """Staður viðburðar eins og MAK skrifar hann (t.d. Hamraborg, Hamrar, Samkomuhúsið).
    Salir í Hofi fá „, Hof“ aftan við svo fólk viti hvar salurinn er."""
    m = re.search(r'<div class="location">\s*([^<]+?)\s*</div>', page)
    if not m:
        return ""
    raw = html.unescape(m.group(1)).strip()
    if raw.lower() in HOF_HALLS:
        return raw + ", Hof"
    return raw


MAK_SHOW = re.compile(r'<a href="https://checkout\.tix\.is/[^"]*?/tickets/(\d+)/(\d+)/?"[^>]*>(.*?)</a>', re.S)


def mak_detail(page, e, today):
    """Síða viðburðar á menningarfelag.is: hver sýning er tengill á Tix (…/tickets/<eventId>/<dateId>/) með „11. des.“ og „19:00 – fös.“.
    Skilar sýningum sem [dagur, tími, dateId, uppselt]."""
    raw = []
    for eid, did, inner in MAK_SHOW.findall(page):
        t = clean(html.unescape(re.sub(r"<[^>]+>", " ", inner)))
        m = SHOW_RE.search(t)
        if not m:
            continue
        tm = TIME_RE.search(t[m.end():] if m.group(3) is None else t)
        raw.append(((int(m.group(1)), MONTHS_IS[m.group(2).lower()], ("%02d:%s" % (int(tm.group(1)), tm.group(2))) if tm else ""),
                    did, bool(re.search(r"\buppselt\b", t, re.I))))
    sh = showings_to_dates([r[0] for r in raw], date.fromisoformat(e["start"]))
    out = []
    if len(sh) == len(raw):
        out = [[d.isoformat(), tm, r[1], r[2]] for (d, tm), r in zip(sh, raw)]
    return {"showings": out, "image": _og(page), "price": parse_price(page_text(page)), "venue": "", "txt": main_text(page)[:900],
            "sold": bool(MAK_SOLD.search(page)) and not out}


def graeni_detail(page, e, today):
    m = re.search(r"\b\d{2}\.\d{2}\.20\d\d\s+([01]?\d|2[0-3]):([0-5]\d)\b", page_text(page))
    txt = ""
    for pat in (r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)',
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:description["\']'):
        md = re.search(pat, page, re.I)
        if md:
            txt = clean(html.unescape(md.group(1)))[:900]
            break
    if len(txt) < 40:  # annars lýsingin sjálf á síðunni (textinn á eftir „Kaupa miða“)
        full = main_text(page)  # aðeins aðalefni síðunnar, ekki valmynd og fótur
        i = full.find("Kaupa miða")
        if i >= 0:
            txt = full[i + 10:i + 910]
    return {"time": ("%02d:%s" % (int(m.group(1)), m.group(2))) if m else "", "image": _og(page),
            "price": parse_price(page_text(page)), "txt": txt}


# --- Miðasölur: Tix, Midix og Stubb (viðburðir á Akureyri) ---
# Staðir á Akureyri (hluti af nafni staðar eða titli). Bættu við hér ef staður vantar.
AK_PLACE = re.compile(
    r"akureyri|akureyrar|leyni bar|sjallinn|glerárkirkja|ketilkaffi|hlíðarfjall|ka-heimil|ka heimil|boginn\b|múlaberg|"
    r"pósthúsbar|kaffi ilmur|greifinn|skjaldborg|verkmenntaskól|"
    # Eyjafjarðarsveit. „eyjafjörð/eyjafirð/eyjafjarð“ ná ekki Eyjafjöllum (Eyjafjöll/-fjöllum/-fjalla) á Suðurlandi
    r"freyvang|laugaborg|hrafnagil|sólgarð|eyjafjarðarsveit|eyjafjörð|eyjafirð|eyjafjarð", re.I)
# Þessir viðburðir eru þegar inni frá opinberu síðunum (MAK/Hof, Samkomuhúsið) eða Græna hattinum – ekki tekið aftur
AK_SKIP = re.compile(
    r"\bhof\b|hamraborg|samkomuhús|menningarhúsið|menningarfélag|\bmak\b|\bhamrar\b|\bnaust(?:i)?\b|\bkaldi\b|setberg|black box|"
    r"græni hatturinn|graeni", re.I)
SPORT_WORDS = re.compile(r"körfubolti|handbolti|fótbolti|blak\b|íshokkí|\bdeild\b|\bbikar|\bEHF\b|úrvalsdeild|mjólkurbikar|"
                         r"\bsports\b|íþróttir", re.I)
MIDASALA = "Miðasala"
MID_DATE = re.compile(r"(\d{1,2})\.?\s+(janúar|febrúar|mars|apríl|maí|júní|júlí|ágúst|september|október|nóvember|desember)\s+(20\d\d)", re.I)
MID_SLUG = re.compile(r"-(\d{1,2})-([a-z]{3})[a-z]*-(20\d\d)(?:-\d+)?/eid/(\d+)", re.I)


def _is_ak(place, title=""):
    """Á Akureyri (eftir stað/titli) og ekki þegar inni frá MAK/Hof eða Græna hattinum."""
    hay = (place or "") + " | " + (title or "")
    if AK_SKIP.search(place or ""):
        return False
    return bool(AK_PLACE.search(hay))


def _mid_norm(title):
    return re.sub(r"\W+", "", (title or "").lower())


def read_midix(today):
    base = "https://www.midix.is/is"
    page = fetch_page(base)
    pat = re.compile(r"/eid/\d+")
    out, total = [], 0
    for g in link_groups(page, pat):
        total += 1
        text = g["text"]
        d = None
        ms = MID_SLUG.search(g["href"])
        if ms:
            try:
                d = date(int(ms.group(3)), MONTHS_EN[ms.group(2).lower()], int(ms.group(1)))
            except (ValueError, KeyError):
                d = None
        md = MID_DATE.search(text)
        if not d and md:
            try:
                d = date(int(md.group(3)), MONTHS_IS[md.group(2)[:3].lower()], int(md.group(1)))
            except (ValueError, KeyError):
                d = None
        if not d:
            continue
        if md:
            before, after = text[:md.start()], text[md.end():]
        else:
            before, after = text, ""
        price = PRICE_RE.search(after)
        venue = after[:price.start()] if price else after
        venue = clean(venue).strip(" |-–—·,.:")
        notes = []
        for raw, label in (("UPPSELT", "Uppselt"), ("FÁIR MIÐAR", "Fáir miðar"), ("NÝTT", "Nýtt")):
            if re.search(raw, before + " " + after, re.I) and label not in notes:
                notes.append(label)
        title = clean(re.sub(r"UPPSELT!?|FÁIR MIÐAR|NÝTT|Kaupa miða", " ", before, flags=re.I)).strip(" |-–—·,.:")
        if len(title) < 2 and g["imgs"]:
            title = clean(g["imgs"][0][2])
        if len(title) < 2:
            continue
        venue = re.sub(r"UPPSELT!?|FÁIR MIÐAR|NÝTT|Kaupa miða", " ", venue, flags=re.I)
        venue = clean(venue).strip(" |-–—·,.:")
        if not _is_ak(venue, title):
            continue
        if price:
            notes.append(re.sub(r"\s*kr\.?$", " kr.", price.group(0).strip(), flags=re.I))
        img = urljoin(base, g["imgs"][0][1]) if g["imgs"] and g["imgs"][0][1] else None
        out.append({"title": title[:140], "source": MIDASALA, "site": "Midix", "link": urljoin(base, g["href"]),
                    "start": d.isoformat(), "end": d.isoformat(), "time": "", "image": img,
                    "note": " · ".join(notes), "venue": venue})
    print("   Midix: %d tenglar á forsíðu, %d á Akureyri" % (total, len(out)))
    return out


_DET = {}  # sameiginlegt minni (events_detail.json) – fyllt út í collect_events
TIX_PAGES = ["https://tix.is/", "https://tix.is/collection/nytt", "https://tix.is/collection/popular",
             "https://tix.is/collection/spennandi-hatidir-a-naestunni"]
TIX_EVENT = re.compile(r"/event/(\d+)(?:/([a-z0-9\-]+))?", re.I)


TIX_CACHE = "tix_cache.json"
TIX_LOW = 20000        # elstu auðkenni sem eru skoðuð (eldri viðburðir eru liðnir eða langtímaviðburðir á forsíðu)
TIX_BUDGET = 800       # mest svo mörg auðkenni sótt í hverri keyrslu (restin kemur í næstu keyrslum)
TIX_AHEAD = 60         # leita svona langt fyrir ofan hæsta þekkta auðkenni (nýir viðburðir)
TIX_VER = 3            # hækka þegar staðasían (AK_PLACE) breytist, svo áður hafnaðir viðburðir séu skoðaðir aftur


def tix_fetch(eid):
    """Sækir gögn eins viðburðar frá Tix. Skilar None ef viðburðurinn er ekki til; kastar villu ef netið bilar."""
    url = "https://tix.is/api/proxy?id=" + eid
    req = urllib.request.Request(url, headers=DEEP_UA)
    try:
        with OPENER.open(req, timeout=20) as r:
            body = r.read(3000000).decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        if e.code in (400, 404, 410, 500):
            return None
        raise
    if not body.strip():
        return None
    try:
        data = json.loads(body)
    except ValueError:
        return None
    return data if data else None


def tix_slug(name):
    t = name.lower().translate(str.maketrans({"á": "a", "ð": "d", "é": "e", "í": "i", "ó": "o", "ú": "u", "ý": "y", "ö": "o", "æ": "ae"}))
    t = t.replace("þ", "th")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


FEW_TICKETS = "Fáir miðar"  # sama orðalag og Græni hatturinn notar
TIX_STATUS = {}  # (dagur, tími) -> [(nafn staðlað, „Uppselt“/„Fáir miðar eftir“)] – fyllt í read_tix


def tix_date_status(x):
    """Staða einnar Tix-sýningar. Tix gefur (des. 2026): SoldOut true/false, SaleStatus 0 = NoStatus, 1 = FewTickets, 2 = SoldOut.
    Fjöldi lausra miða er EKKI gefinn (Capacity/Remaining = -1, Prices[].Quota/Remaining = null; aðeins Sold)."""
    txt = str(x.get("SaleStatusText") or "").lower().replace(" ", "")
    if x.get("SoldOut") or x.get("SaleStatus") == 2 or "soldout" in txt:
        return "Uppselt"
    if x.get("SaleStatus") == 1 or txt == "fewtickets":
        return FEW_TICKETS
    return ""


def tix_status(data):
    """Staða sýninga á Akureyri sem eru inni frá öðrum síðum (MAK/Hof, Samkomuhúsið o.fl.), svo hægt sé að merkja þær.
    Tix gefur aðeins upp „uppselt“ eða „fáir miðar eftir“, ekki fjölda lausra sæta (sætakortið er bannað í robots.txt)."""
    out = []
    for g in data if isinstance(data, list) else [data]:
        if not isinstance(g, dict):
            continue
        name = _mid_norm(g.get("Name") or "")
        for x in g.get("Dates") or []:
            place = (x.get("Venue") or "") + " " + (x.get("Hall") or "")
            if not (AK_SKIP.search(place) or AK_PLACE.search(place)):  # Hof, Samkomuhúsið, Græni hatturinn … og aðrir staðir á Akureyri
                continue
            sd = x.get("StartDate") or ""
            st = tix_date_status(x)
            if st and len(sd) >= 16:
                out.append([name, sd[:10], sd[11:16], st])
    return out


def tix_match_status(e):
    """Staða frá Tix fyrir viðburð af annarri síðu: sami dagur og tími og nafnið passar (annað inniheldur hitt, eða sama upphaf)."""
    if e.get("site") == "Tix" or not e.get("time"):
        return ""
    n = _mid_norm(e.get("title") or "")
    for t, st in TIX_STATUS.get((e["start"], e["time"]), []):
        if n and t and (n in t or t in n or n[:12] == t[:12]):
            return st
    return ""


# Handvirk verðleiðrétting (Hermann bað um, 2026-12-31): Tix gefur upp tvo verðflokka en rétt verð er eitt. Lykill = Tix-viðburðarnúmer.
# Hefur engin áhrif eftir að viðburðurinn er liðinn – má þá taka út.
TIX_VERD = {"22690": "6.990 kr."}  # Áramótin með Herra Hnetusmjör í Sjallanum, 31.12.2026


def tix_events(eid, slug, data):
    ev = []
    for g in data if isinstance(data, list) else [data]:
        if not isinstance(g, dict):
            continue
        name = clean(g.get("Name") or "")
        slug = slug or tix_slug(name)
        link = "https://tix.is/event/%s%s" % (eid, ("/" + slug) if slug else "")
        for x in g.get("Dates") or []:
            venue = x.get("Venue") or x.get("Hall") or ""
            if not _is_ak(venue + " " + (x.get("Hall") or ""), name):
                continue
            sd = x.get("StartDate") or ""
            if len(sd) < 10:
                continue
            notes = []
            if tix_date_status(x):
                notes.append(tix_date_status(x))
            lo, hi = x.get("MinPrice"), x.get("MaxPrice")
            if str(eid) in TIX_VERD:
                notes.append(TIX_VERD[str(eid)])
            elif lo:
                fmt = lambda n: "{:,}".format(int(n)).replace(",", ".")
                notes.append((fmt(lo) + (" – " + fmt(hi) if hi and hi != lo else "")) + " kr.")
            img = g.get("EventImagePath") if g.get("HasEventImage") else (g.get("PosterImagePath") if g.get("HasPosterImage") else None)
            src = MIDASALA
            # Leiksýning í Freyvangi = Freyvangsleikhúsið (aðrir viðburðir þar, t.d. tónleikar, haldast undir Miðasölu)
            if re.search(r"freyvang", venue + " " + (x.get("Hall") or ""), re.I) and "leikhús" in (x.get("Categories") or "").lower():
                src, venue = FREYVANGUR, "Freyvangur, Eyjafjarðarsveit"
            ev.append({"title": name[:140], "source": src, "site": "Tix", "link": link, "start": sd[:10], "end": sd[:10],
                       "time": sd[11:16] if len(sd) >= 16 and sd[11:16] != "00:00" else "", "image": img,
                       "note": " · ".join(notes), "venue": venue, "cat0": x.get("Categories") or "", "detail": False,
                       "txt": clean(re.sub(r"<[^>]+>", " ", g.get("Description") or ""))[:400]})
    return ev


def read_tix(today):
    """Tix er ekki með lista yfir alla viðburði, svo ég fer yfir auðkennin (númerin) sjálf.
    Niðurstaða hvers númers er geymd í tix_cache.json svo aðeins ný númer og Akureyrarviðburðir eru sótt aftur."""
    cache = _load(TIX_CACHE, {})
    slugs = {}
    for url in TIX_PAGES:
        try:
            page = fetch_page(url)
        except Exception as e:
            print("   Tix %s: %s" % (url, str(e)[:100]))
            continue
        for m in TIX_EVENT.finditer(page):
            if m.group(2):
                slugs[m.group(1)] = m.group(2)
            else:
                slugs.setdefault(m.group(1), None)
    known = [int(i) for i in list(slugs) + [k for k, v in cache.items() if not v.get("miss")] if i.isdigit()]
    hi = (max(known) if known else TIX_LOW) + TIX_AHEAD
    now = time.time()

    def stale(i):
        c = cache.get(str(i))
        if not c:
            return True
        if not c.get("miss") and c.get("v") != TIX_VER:
            return True                            # skoðaður með eldri staðasíu
        age = now - c.get("ts", 0)
        if c.get("ev") or c.get("st"):
            return age > 3 * 3600                  # Akureyrarviðburður (eða staða MAK-sýningar): sótt aftur á 3 klst. fresti
        if c.get("miss"):
            return age > (2 * 86400 if i > hi - 150 else 30 * 86400)  # ný númer gætu orðið til síðar
        return age > 7 * 86400                     # viðburður ekki á Akureyri: skoðaður aftur á viku fresti

    todo = [i for i in range(hi, TIX_LOW - 1, -1) if stale(i)][:TIX_BUDGET]
    allowed_ok = allowed("https://tix.is/api/proxy?id=1")
    if not allowed_ok:
        print("VIÐVÖRUN Tix: robots.txt bannar aðgang að gagnaslóðinni")
        todo = []

    def one(i):
        eid = str(i)
        try:
            data = tix_fetch(eid)
        except Exception:
            return eid, "err"
        if data is None:
            return eid, {"ts": now, "miss": 1, "ev": []}
        st = tix_status(data)
        c = {"ts": now, "v": TIX_VER, "ev": tix_events(eid, slugs.get(eid), data)}
        if st:
            c["st"] = st
        return eid, c

    res = pmap(one, todo, workers=6)
    errs = 0
    for eid, c in res:
        if c == "err":
            errs += 1
        else:
            cache[eid] = c
    out = []
    TIX_STATUS.clear()
    for eid, c in cache.items():
        for e in c.get("ev", []):
            if str(eid) in TIX_VERD:  # handvirk verðleiðrétting gildir líka um viðburði úr skyndiminni (sótt á 3 klst. fresti)
                e = dict(e)
                parts = [p for p in (e.get("note") or "").split(" · ") if p and not re.search(r"\d\s*kr\.$", p)]
                e["note"] = " · ".join(parts + [TIX_VERD[str(eid)]])
            out.append(e)
        for t, d, tm, st in c.get("st", []):
            TIX_STATUS.setdefault((d, tm), []).append((t, st))
    # geymi aðeins það sem er nýlegt
    keep = {k: v for k, v in cache.items() if now - v.get("ts", 0) < 60 * 86400}
    with open(TIX_CACHE, "w", encoding="utf-8") as f:
        json.dump(keep, f, ensure_ascii=False)
    print("   Tix: %d númer skoðuð núna (%d villur), %d í minni, %d sýningar á Akureyri (hæsta númer %d)" % (
        len(todo), errs, len(keep), len(out), hi - TIX_AHEAD))
    return out


STUBB_PAGES = ["https://stubb.is/events?category=concerts", "https://stubb.is/events", "https://stubb.is/"]
STUBB_DATE = re.compile(r"^(\d{1,2})\s+(jan|feb|mar|apr|maí|jún|júl|ágú|sep|okt|nóv|des)\b", re.I)
STUBB_NAME_KEYS = ("name", "title", "eventName")
STUBB_DATE_KEYS = ("startDate", "start", "date", "eventDate", "startTime", "dateTime", "startsAt")


def _walk(x, found):
    if isinstance(x, dict):
        if any(isinstance(x.get(k), str) for k in STUBB_NAME_KEYS) and any(isinstance(x.get(k), str) and re.match(r"20\d\d-\d\d-\d\d", x.get(k)) for k in STUBB_DATE_KEYS):
            found.append(x)
        for v in x.values():
            _walk(v, found)
    elif isinstance(x, list):
        for v in x:
            _walk(v, found)


# --- Stubb: viðburðir eru sóttir af einstökum viðburðasíðum (gagnaslóð Stubbs, /api/, er bönnuð í robots.txt og er ekki notuð) ---
STUBB_CACHE = "stubb_cache.json"
STUBB_BUDGET = 150      # mest svo margar viðburðasíður í hverri keyrslu (robots.txt biður um 1 sek. bil); restin kemur í næstu keyrslum
STUBB_SPORT_VENUE = re.compile(r"skautahöll|höllin|íþrótta|ka-?heimil|boginn|greifavöll|akureyrarvöll|sundlaug|keiluhöll", re.I)
STUBB_TEAM_TITLE = re.compile(r"^.{2,40}\s-\s.{2,40}$")

def stubb_event(x, code, today):
    """Viðburður úr gögnum viðburðasíðu. Skilar None ef þetta er íþróttaleikur, ekki á Akureyri eða liðinn."""
    ser = str(x.get("seriesId") or "")
    title = clean(str(x.get("name") or ""))
    ds = str(x.get("timeOfEvent") or "")
    ven = clean(str(x.get("eventLocationName") or ""))
    if not title or not re.match(r"20\d\d-\d\d-\d\d", ds) or x.get("hideEvent") or x.get("eventActive") is False:
        return None
    if ser.startswith("is.sport") or SPORT_WORDS.search(str(x.get("eventSeriesName") or "") + " " + title):
        return None
    if STUBB_TEAM_TITLE.match(title) and STUBB_SPORT_VENUE.search(ven):
        return None  # íþróttaleikur sem er skráður sem „aðrir viðburðir“
    if ds[:10] < today.isoformat() or not _is_ak(ven, title):
        return None
    dac = x.get("directAccessCode")
    link = "https://stubb.is/%s" % dac if dac else "https://stubb.is/events/%s" % code
    img = x.get("imageUrl") or x.get("imageUrlLandscape")
    return {"title": title[:140], "source": MIDASALA, "site": "Stubb", "link": link, "start": ds[:10], "end": ds[:10],
            "time": ds[11:16] if len(ds) >= 16 and ds[11:16] != "00:00" else "",
            "image": img if isinstance(img, str) and img.startswith("http") else None,
            "note": "Uppselt" if x.get("soldOut") else "", "venue": ven, "detail": False}


def read_stubb(today):
    base = "https://stubb.is"
    try:
        if not (allowed(base + "/sitemap.xml") and allowed(base + "/events/x")):
            print("VIÐVÖRUN Stubb: robots.txt bannar aðgang")
            return []
        sm = fetch_page(base + "/sitemap.xml")
    except Exception as e:
        print("X  Stubb: sitemap.xml tókst ekki (%s)" % e)
        return []
    codes = list(dict.fromkeys(re.findall(r"<loc>https://stubb\.is/events/([A-Za-z0-9]+)</loc>", sm)))
    cache = _load(STUBB_CACHE, {})
    now = time.time()

    def stale(c):
        v = cache.get(c)
        if not v or v.get("v") != TIX_VER:  # skoðuð með eldri staðasíu (sama útgáfunúmer og Tix)
            return True
        return bool(v.get("ev")) and now - v.get("ts", 0) > 12 * 3600  # Akureyrarviðburður: skoðaður aftur tvisvar á dag

    todo = [c for c in codes if stale(c)][:STUBB_BUDGET]
    errs = 0
    for c in todo:
        try:
            page = fetch_page("%s/events/%s" % (base, c))
            m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
            x = json.loads(m.group(1))["props"]["pageProps"]["serverData"] if m else None
            ev = stubb_event(x, c, today) if isinstance(x, dict) else None
            cache[c] = {"ts": now, "v": TIX_VER, "ev": [ev] if ev else []}
        except Exception as e:
            errs += 1
            if errs <= 3:
                print("   Stubb %s: %s" % (c, str(e)[:100]))
        time.sleep(1.0)
    cache = {k: v for k, v in cache.items() if k in set(codes)}
    with open(STUBB_CACHE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)
    out, seen = [], set()
    for v in cache.values():
        for e in v.get("ev", []):
            if e["start"] >= today.isoformat() and (e["link"], e["start"], e.get("time", "")) not in seen:
                seen.add((e["link"], e["start"], e.get("time", "")))  # tími með: tvær sýningar sama dag haldast
                out.append(e)
    left = len([c for c in codes if c not in cache])
    print("   Stubb: %d af %d viðburðasíðum skoðaðar núna (%d villur, %d eftir), %d viðburðir á Akureyri" % (
        len(todo), len(codes), errs, left, len(out)))
    return out


def read_midasala(today):
    """Tix, Midix og Stubb saman. Ef ein síða bilar helst það sem hún átti fyrir í fyrri lista."""
    old = _load("events.json", [])
    # Sami viðburður frá tveimur ólíkum miðasölum er tekinn einu sinni (sú fyrsta vinnur),
    # en tvær sýningar frá SÖMU síðu sama dag með ólíkum tíma haldast báðar (t.d. kl. 19:30 og aukatónleikar 21:30)
    res, first, kept = [], {}, set()
    for site, fn in (("Tix", read_tix), ("Midix", read_midix), ("Stubb", read_stubb)):
        try:
            found = fn(today)
        except Exception as e:
            print("X  Miðasala %s: tókst ekki (%s)" % (site, e))
            found = []
        if not found:
            held = [e for e in old if e.get("source") == MIDASALA and e.get("site") == site]
            if held:
                print("   %s: ekkert nýtt fannst, held %d eldri viðburðum" % (site, len(held)))
            found = held
        for e in found:
            key = (_mid_norm(e["title"]), e["start"])
            if key in first and first[key] != site:
                continue  # sama sýning frá annarri miðasölusíðu
            first.setdefault(key, site)
            k2 = (site, key, e.get("time", ""))
            if k2 in kept:
                continue
            kept.add(k2)
            res.append(e)
    return res


# (nafn, lesari á lista, lesari á síðu viðburðar, bið í sek. milli beiðna, mest margar síður í hverri keyrslu)
def _lyst_amount(cost):
    """Verð sem heil tala í krónum. Aukastafir (1–2 stafir á eftir . eða ,) eru fjarlægðir og síðan þúsundaskil:
    „4.900 kr.“, „4900“, „4900.00“, „4900,0“, „4.900,0“ og „4,900.00“ verða allt 4900."""
    m = re.search(r"\d[\d.,\s]*\d|\d", cost or "")
    if not m:
        return None
    t = m.group(0).replace(" ", "")
    t = re.sub(r"[.,]\d{1,2}$", "", t)  # aukastafir
    t = re.sub(r"[.,]", "", t)  # þúsundaskil
    return int(t) if t.isdigit() else None


def read_lyst(today):
    """Lyst í Lystigarðinum (lyst.is). Vefurinn notar The Events Calendar (WordPress) sem býður upp á JSON-viðmót."""
    url = "https://lyst.is/wp-json/tribe/events/v1/events?per_page=50&start_date=%s" % today.isoformat()
    data = fetch_json(url)
    events = []
    for e in data.get("events") or []:
        link = (e.get("url") or "").strip()
        sd = (e.get("start_date") or "")[:16]
        if not link or len(sd) < 10:
            continue
        title = clean(re.sub(r"<[^>]+>", " ", html.unescape(e.get("title") or "")))
        notes = []
        if re.search(r"uppselt", title, re.I):
            title = clean(re.sub(r"[\s\-–—·|:]*uppselt[\s\-–—·|:]*", " ", title, flags=re.I))
            notes.append("Uppselt")
        title = title.strip(" -–—·|,.:")
        if len(title) < 2:
            continue
        cost = html.unescape(re.sub(r"<[^>]+>", "", str(e.get("cost") or ""))).strip()
        amount = _lyst_amount(cost)
        if len(events) < 3:
            print("   Lyst: verð í gögnum %r -> %r kr." % (e.get("cost"), amount))
        if amount:
            notes.append("{:,}".format(amount).replace(",", ".") + " kr.")
        elif cost.lower() in ("ókeypis", "free", "0") or amount == 0:
            notes.append("Ókeypis")
        img = e.get("image")
        img = img.get("url") if isinstance(img, dict) else None
        desc = clean(re.sub(r"<[^>]+>", " ", html.unescape(e.get("description") or "")))[:600]
        tm = sd[11:16] if len(sd) >= 16 else ""
        ed = (e.get("end_date") or sd)[:10]
        events.append({"title": title[:140], "source": "Lyst", "link": link, "start": sd[:10],
                       "end": max(ed, sd[:10]), "time": tm, "image": img, "note": " · ".join(notes),
                       "venue": "Lyst í Lystigarðinum", "txt": desc})
    return events


FREYVANGUR = "Freyvangsleikhúsið"
FREYVANGUR_PAGES = ["https://freyvangur.is/", "https://freyvangur.is/panta-mida/", "https://freyvangur.is/feed/"]


def read_freyvangur(today):
    """Freyvangsleikhúsið (Eyjafjarðarsveit) selur miða á Tix. Tix-tenglar eru sóttir af freyvangur.is
    (forsíða, „Panta miða“ og fréttaveita) og sýningarnar lesnar úr gögnum Tix: dagur, tími, verð og miðatengill."""
    ids = []
    for u in FREYVANGUR_PAGES:
        try:
            page = fetch_page(u)
        except Exception as e:
            print("   Freyvangur %s: %s" % (u, str(e)[:100]))
            continue
        for m in TIX_EVENT.finditer(page):
            if "tix.is" in page[max(0, m.start() - 30):m.start()] and m.group(1) not in ids:
                ids.append(m.group(1))
    if not allowed("https://tix.is/api/proxy?id=1"):
        print("VIÐVÖRUN Freyvangur: robots.txt hjá Tix bannar aðgang")
        return []
    out = []
    for eid in ids:
        try:
            data = tix_fetch(eid)
        except Exception as e:
            print("   Freyvangur Tix %s: %s" % (eid, str(e)[:100]))
            continue
        for g in (data if isinstance(data, list) else [data]) if data else []:
            if not isinstance(g, dict):
                continue
            name = clean(g.get("Name") or "")
            link = "https://tix.is/event/%s/%s" % (eid, tix_slug(name))
            img = g.get("EventImagePath") if g.get("HasEventImage") else (g.get("PosterImagePath") if g.get("HasPosterImage") else None)
            for x in g.get("Dates") or []:
                sd = x.get("StartDate") or ""
                if len(sd) < 10 or sd[:10] < today.isoformat():
                    continue
                notes = ["Uppselt"] if x.get("SoldOut") else []
                lo, hi = x.get("MinPrice"), x.get("MaxPrice")
                if lo:
                    fmt = lambda n: "{:,}".format(int(n)).replace(",", ".")
                    notes.append((fmt(lo) + (" – " + fmt(hi) if hi and hi != lo else "")) + " kr.")
                out.append({"title": name[:140], "source": FREYVANGUR, "link": link, "start": sd[:10], "end": sd[:10],
                            "time": sd[11:16] if len(sd) >= 16 and sd[11:16] != "00:00" else "", "image": img,
                            "note": " · ".join(notes), "venue": "Freyvangur, Eyjafjarðarsveit",
                            "txt": clean(re.sub(r"<[^>]+>", " ", g.get("Description") or ""))[:400]})
    print("   Freyvangur: %d Tix-tenglar á freyvangur.is, %d sýningar framundan" % (len(ids), len(out)))
    return out


# Akureyrarkirkja (2026-12-17, Hermann): tónleikar sem eru hvorki á Tix né öðrum miðasölum – handskráðir hér (ekki í events.json,
# sem er búin til upp á nýtt í hverri fullri keyrslu). read_kirkja skilar aðeins tónleikum sem eru ekki liðnir.
KIRKJA_TONLEIKAR = [
    {"title": "Hátíðlegir orgeltónleikar", "start": "2026-12-20", "time": "16:00", "note": "Ókeypis",
     "link": "https://www.visitakureyri.is/en/whats-on/hatidlegir-orgeltonleikar-i-akureyrarkirkju",
     "txt": "Hátíðlegir orgeltónleikar í Akureyrarkirkju. Pétur Nói Stefánsson leikur á orgel."},
    {"title": "Orgel & trompet", "start": "2026-12-27", "time": "16:00", "note": "2.500 kr.",
     "link": "https://www.visitakureyri.is/en/whats-on/orgel-trompet",
     "txt": "Tónleikar í Akureyrarkirkju. Pétur Nói Stefánsson leikur á orgel og Ingunn Erla Sigurðardóttir á trompet."},
]


def read_kirkja(today):
    """Handskráðir tónleikar í Akureyrarkirkju (KIRKJA_TONLEIKAR) – liðnir tónleikar detta út."""
    return [{"title": k["title"], "source": "Akureyrarkirkja", "link": k["link"], "start": k["start"], "end": k["start"],
             "time": k["time"], "image": None, "note": k["note"], "venue": "Akureyrarkirkja", "txt": k["txt"]}
            for k in KIRKJA_TONLEIKAR if k["start"] >= today.isoformat()]


EVENT_SOURCES = [
    ("Lyst", read_lyst, None, 1, 0),  # lyst.is – JSON-viðmót, engin síða hvers viðburðar sótt
    (FREYVANGUR, read_freyvangur, None, 1, 0),  # freyvangur.is → Tix (Eyjafjarðarsveit, alltaf Leiklist)
    ("MAK / Hof", read_mak, mak_detail, 5, 15),  # MAK biður um 5 sek. bil (Crawl-delay)
    ("Græni hatturinn", read_graeni, graeni_detail, 1, 25),
    (MIDASALA, read_midasala, graeni_detail, 1, 20),  # Tix, Midix og Stubb (síður sóttar aðeins fyrir Midix; sama kerfi og Græni hatturinn)
    ("Akureyrarkirkja", read_kirkja, None, 1, 0),  # handskráðir tónleikar (KIRKJA_TONLEIKAR)
]


def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


# ---------- Tilboð ----------
def demo_offers(today):
    u = (today + timedelta(days=90)).isoformat()
    soon = (today + timedelta(days=5)).isoformat()
    return [
        {"business": "Kaffihúsið Bylgjan (dæmi)", "category": "Kaffi", "offer": "2 fyrir 1 af kaffi", "details": "Kaupðu einn kaffibolla og fáðu annan frítt. Gildir með öllum heitum drykkjum.", "days": [], "from": "", "until": u, "image": "", "address": "Hafnarstræti 1, Akureyri"},
        {"business": "Pizzastaðurinn Eldur (dæmi)", "category": "Matur", "offer": "2 fyrir 1 af pizzum", "details": "Gildir á þriðjudögum, borðað á staðnum.", "days": ["þri"], "from": "", "until": u, "image": "", "address": "Strandgata 5, Akureyri"},
        {"business": "Bókabúðin Blaða (dæmi)", "category": "Verslun", "offer": "10% afsláttur", "details": "10% afsláttur af öllum bókum gegn framvísun kortsins.", "days": [], "from": "", "until": u, "image": "", "address": "Skipagata 3, Akureyri"},
        {"business": "Bakaríið Brauðið (dæmi)", "category": "Matur", "offer": "Frítt kaffi með bakkelsi", "details": "Frítt kaffi þegar keypt er bakkelsi. Virka daga.", "days": ["mán", "þri", "mið", "fim", "fös"], "from": "", "until": u, "image": "", "address": "Kaupvangsstræti 7, Akureyri"},
        {"business": "Keilusalurinn Kúlan (dæmi)", "category": "Afþreying", "offer": "Önnur brautin á hálfvirði", "details": "Gildir um helgar.", "days": ["lau", "sun"], "from": "", "until": u, "image": "", "address": "Glerárgata 20, Akureyri"},
        {"business": "Hárstofan Lokkur (dæmi)", "category": "Þjónusta", "offer": "15% afsláttur af klippingu", "details": "Gildir mið–fim. Pantaðu tíma fyrirfram.", "days": ["mið", "fim"], "from": "", "until": soon, "image": "", "address": "Gránufélagsgata 9, Akureyri"},
        {"business": "Líkamsræktin Kraftur (dæmi)", "category": "Heilsa", "offer": "Frítt prufukort í 3 daga", "details": "Fyrir nýja viðskiptavini. Eitt kort á mann.", "days": [], "from": "", "until": u, "image": "", "address": "Austurbyggð 2, Akureyri"},
        {"business": "Ísbúðin Frostið (dæmi)", "category": "Matur", "offer": "2 fyrir 1 af ís í brauðformi", "details": "Gildir sunnudaga.", "days": ["sun"], "from": "", "until": u, "image": "", "address": "Glerártorg, Akureyri"},
    ]


def load_offers(today):
    raw = _load("tilbod.json", None)
    if not isinstance(raw, list):
        raw = demo_offers(today)
        print("OK Tilboð: tilbod.json fannst ekki, nota dæmi")
    out = []
    for o in raw:
        if not isinstance(o, dict) or not o.get("business") or not o.get("offer"):
            continue
        c = {"business": str(o["business"]), "offer": str(o["offer"]),
             "category": o.get("category") or "Verslun", "details": o.get("details") or "",
             "days": o.get("days") if isinstance(o.get("days"), list) else [],
             "from": o.get("from") or "", "until": o.get("until") or "",
             "image": o.get("image") or "", "address": o.get("address") or ""}
        if c["until"] and c["until"] < today.isoformat():
            continue
        out.append(c)
    print("OK Tilboð: %d" % len(out))
    return out


# ---------- Íþróttaleikir ----------
# Félögin á Akureyri sem við fylgjumst með (nöfn eins og sambandið skrifar þau)
# Þór/KA (fótbolti kvenna) var lagt niður 2026: kvennaliðin spila nú sem „Þór“ og „KA“ (gender = „Konur“ greinir þau frá körlunum).
# Fréttasíurnar (_TEAM_COMBO, _AK_SIGNAL, FOTBOLTI_SEARCHES) halda Þór/KA – fréttir um liðið teljast enn frá Akureyri.
SPORT_TEAMS = {"KA", "Þór", "KA/Þór", "SA", "Þór Ak."}
OLD_TEAMS = {"Þór/KA"}  # hætt lið: tekið úr leikjum, töflum og merkjum
SPORT_RESULT_DAYS = 21  # úrslit eru geymd svona marga daga (sjást í Úrslit-hnappnum; leikir dagsins sjást á aðallistanum)

# HSÍ (handbolti): (mót-númer, kyn). Nafn mótsins kemur úr gögnunum sjálfum.
HSI_TOURNAMENTS = [(9142, "Karlar"), (9141, "Konur"), (9140, "Karlar"), (9143, "Konur"), (9295, "Karlar"), (9303, "Konur")]


def fetch_json(url):
    if not allowed(url):
        raise RuntimeError("robots.txt bannar aðgang að " + url)
    last = None
    for attempt in range(3):  # tómt eða bilað svar kemur stundum – reyni aftur
        try:
            req = urllib.request.Request(url, headers=DEEP_UA)
            with OPENER.open(req, timeout=20) as r:
                body = r.read(5000000).decode("utf-8", "ignore")
                status = r.status
            try:
                return json.loads(body)
            except ValueError:
                raise RuntimeError("svar er ekki JSON (staða %s, %d stafir, byrjar á: %r)" % (status, len(body), body[:120]))
        except Exception as e:
            last = e
            time.sleep(3)
    raise last


HOCKEY_LOGOS = {
    "Þór": "https://www.hsi.is/logo/team/427",
    "KA": "https://www.hsi.is/logo/team/221",
    "KA/Þór": "https://www.hsi.is/logo/team/225",
    "Njarðvík": "https://upload.wikimedia.org/wikipedia/en/thumb/b/bb/Njar%C3%B0v%C3%ADkur_logo.png/120px-Njar%C3%B0v%C3%ADkur_logo.png",
    "SA": "https://upload.wikimedia.org/wikipedia/en/thumb/b/b9/Skautaf%C3%A9lag_Akureyrar_logo.png/120px-Skautaf%C3%A9lag_Akureyrar_logo.png",
    "SR": "https://upload.wikimedia.org/wikipedia/en/thumb/e/ed/Skautaf%C3%A9lag_Reykjav%C3%ADkur_logo.png/120px-Skautaf%C3%A9lag_Reykjav%C3%ADkur_logo.png",
    # U20-landsliðið í Toppdeild karla (2027-01-02, Hermann): merki ÍHÍ vistað í repo-inu. Lykillinn „lið|íþrótt“ gildir AÐEINS um íshokkí
    # (site.js crest(n, sport)); U20 í blaki fær ekki þetta merki.
    "U20|Íshokkí": "https://hjartaakureyrar.is/u20-ishokki.png",
}
LOGOS = {}  # liðsnafn -> slóð á merki (fyllist þegar leikir eru sóttir)


def add_logo(name, url):
    name, url = (name or "").strip(), (url or "").strip()
    if name and url.startswith("http") and name not in LOGOS:
        LOGOS[name] = html.unescape(url)


def read_hsi(today):
    """Handbolti: HSÍ býður upp á opið JSON með öllum leikjum móts."""
    out = []
    for tid, gender in HSI_TOURNAMENTS:
        try:
            data = fetch_json("https://www.hsi.is/api/hsi/tournaments/%d/matches" % tid).get("data", [])
        except Exception as e:
            print("X  HSÍ mót %d: tókst ekki (%s)" % (tid, e))
            continue
        statuses, n = set(), 0
        for g in data:
            home, away = (g.get("HomeTeamName") or "").strip(), (g.get("AwayTeamName") or "").strip()
            statuses.add(g.get("Status", ""))
            for nm_, tid_ in ((home, g.get("HomeTeamid")), (away, g.get("AwayTeamId"))):
                if nm_ and tid_:
                    add_logo(nm_, "https://www.hsi.is/logo/team/%s" % tid_)
            if home not in SPORT_TEAMS and away not in SPORT_TEAMS:
                continue
            dt = g.get("GameDayTime") or ""
            if len(dt) < 10:
                continue
            tm = dt[11:16] if len(dt) >= 16 and dt[11:16] != "00:00" else ""
            n += 1
            out.append({"sport": "Handbolti", "gender": gender, "comp": (g.get("TournamentName") or "").strip(),
                        "date": dt[:10], "time": tm, "home": home, "away": away,
                        "rh": (g.get("ResultHomeTeam") or "").strip(), "ra": (g.get("ResultAwayTeam") or "").strip(),
                        "venue": (g.get("StadiumName") or "").strip(),
                        "hid": g.get("HomeTeamid"), "aid": g.get("AwayTeamId"),
                        "link": ("https://www.hsi.is/match/%s" % g["GameId"]) if g.get("GameId") else "https://www.hsi.is/tournament/%d" % tid})
        nm = data[0].get("TournamentName") if data else "?"
        print("   HSÍ %s: %d leikir alls, %d hjá Akureyrarliðum, stöður %s" % (nm, len(data), n, sorted(statuses)))
    return out


# Íshokkí: Íshokkísamband Íslands birtir leiki sem töflu á stats.iihf.com (mót 99 = karlar, 100 = konur)
IHI_TOURNAMENTS = [(99, "Karlar", "Toppdeild karla"), (100, "Konur", "Toppdeild kvenna")]
IHI_NAMES = {"SA": "SA", "SR": "SR", "FJO": "Fjölnir"}  # önnur skammstöfun birtist óbreytt
# IIHF-gögnin gefa engan leikstað: hvert lið leikur heimaleiki í sinni höll (heimalið → staður)
IHI_VENUE = {"SA": "Skautahöllin á Akureyri", "SR": "Skautahöllin í Laugardal", "Fjölnir": "Egilshöll"}
IHI_ROW = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})\s+(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\s+(\d{2}:\d{2})")
IHI_TEAMS = re.compile(r"\b([A-Z][A-Z0-9]{1,3})\s+-\s+([A-Z][A-Z0-9]{1,3})\b")
IHI_SCORE = re.compile(r"\b(\d{1,2})\s+-\s+(\d{1,2})\b")


def ihi_parse(page, tid, gender, comp, link):
    """Les leikjatöfluna úr HTML síðunni (texti án merkja, hver leikur byrjar á dagsetningu og tíma)."""
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", page)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    text = re.sub(r"\s+", " ", text)
    marks = list(IHI_ROW.finditer(text))
    out = []
    for i, mk in enumerate(marks):
        seg = text[mk.end(): marks[i + 1].start() if i + 1 < len(marks) else mk.end() + 300]
        tm = IHI_TEAMS.search(seg)
        if not tm:
            continue
        h, a = IHI_NAMES.get(tm.group(1), tm.group(1)), IHI_NAMES.get(tm.group(2), tm.group(2))
        rh = ra = ""
        if "completed" in seg.lower():
            sc = IHI_SCORE.search(seg[tm.end():])
            if sc:
                rh, ra = sc.group(1), sc.group(2)
        out.append({"sport": "Íshokkí", "gender": gender, "comp": comp,
                    "date": "%s-%s-%s" % (mk.group(3), mk.group(2), mk.group(1)), "time": mk.group(4),
                    "home": h, "away": a, "rh": rh, "ra": ra, "venue": IHI_VENUE.get(h, ""), "link": link})
    return out


# Leikjadagskrá ÍHÍ á ishokki.is (2026-12-17): stats.iihf.com lokar á okkur, ishokki.is (rekinn af ÍHÍ, robots leyfir allt) birtir
# alla leiki mótsins (div.row: nr, location, time „11. sep 2026 kl.19:45“, <p>SA</p> … <p>SR</p>, úrslit í <h4>) – með réttum leikstað.
ISHOKKI_GAMES = {"Karlar": "https://ishokki.is/toppdeild-karla/leikjadagskra/",
                 "Konur": "https://ishokki.is/toppdeild-kvenna/leikjadagskra/"}
ISHOKKI_MON = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "maí": 5, "mai": 5, "jún": 6, "jun": 6, "júl": 7, "jul": 7,
               "ágú": 8, "agu": 8, "ág": 8, "sep": 9, "okt": 10, "nóv": 11, "nov": 11, "des": 12}
ISHOKKI_HALL = {"Skautasvellið Egilshöll": "Egilshöll"}  # sama heiti og áður


IHI_FINAL_MIN = 150  # 2,5 klst.: markatala verður ekki lokaúrslit fyrr (nema síðan segi skýrt „lokið“) – annars gæti staða í miðjum leik orðið „úrslit“


def ishokki_parse(page, gender, comp, link, now=None):
    """Les leikjadagskrá ishokki.is. Úrslit aðeins ef markatalan er birt (<h4>) OG annaðhvort eru 2,5 klst. liðnar frá upphafi
    eða röðin segir skýrt að leik sé lokið („Leik lokið“, „Lokið“, „Final“). now = núna í UTC (íslenskur tími), til prófunar."""
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    out = []
    for r in page.split("<div class='row'>")[1:]:
        tm = re.search(r"class='time'>\s*(\d{1,2})\.\s*([^\s<]+)\s+(\d{4})\s+kl\.?\s*(\d{1,2}):(\d{2})", r)
        teams = [html.unescape(x).strip() for x in re.findall(r"<p>([^<]*)</p>", r)]
        if not tm or len(teams) < 2:
            continue
        mon = ISHOKKI_MON.get(tm.group(2).lower().rstrip("."))
        if not mon:
            continue
        h, a = IHI_NAMES.get(teams[0], teams[0]), IHI_NAMES.get(teams[1], teams[1])
        loc = re.search(r"class='location'>([^<]*)<", r)
        venue = html.unescape(loc.group(1)).strip() if loc else ""
        venue = ISHOKKI_HALL.get(venue, venue) or IHI_VENUE.get(h, "")
        rh = ra = ""
        h4 = re.search(r"(?is)<h4>(.*?)</h4>", r)
        if h4:
            sc = re.findall(r"<span[^>]*>\s*(\d{1,2})\s*</span>", h4.group(1))
            if len(sc) == 2:
                rh, ra = sc
        if rh:
            start = datetime(int(tm.group(3)), mon, int(tm.group(1)), int(tm.group(4)), int(tm.group(5)))
            said_final = re.search(r"(?i)\b(?:leik\s+)?loki[ðd]\b|\bfinal\b", re.sub(r"<[^>]+>", " ", r))
            if not said_final and now < start + timedelta(minutes=IHI_FINAL_MIN):
                rh = ra = ""  # leikur í gangi (eða nýhafinn): engin úrslit enn
        out.append({"sport": "Íshokkí", "gender": gender, "comp": comp,
                    "date": "%s-%02d-%02d" % (tm.group(3), mon, int(tm.group(1))),
                    "time": "%02d:%s" % (int(tm.group(4)), tm.group(5)),
                    "home": h, "away": a, "rh": rh, "ra": ra, "venue": venue, "link": link})
    return out


def read_ihi(today):
    out = []
    for tid, gender, comp in IHI_TOURNAMENTS:
        url = ISHOKKI_GAMES[gender]
        try:
            rows = ishokki_parse(fetch_page(url), gender, comp, url)
        except Exception as e:
            print("X  Íshokkí %s (ishokki.is): tókst ekki (%s)" % (comp, e))
            rows = []
        if rows:
            mine = [r for r in rows if r["home"] in SPORT_TEAMS or r["away"] in SPORT_TEAMS]
            print("   Íshokkí %s (ishokki.is): %d leikir alls, %d hjá SA, lið: %s" % (
                comp, len(rows), len(mine), sorted({r["home"] for r in rows} | {r["away"] for r in rows})))
            out += mine
            continue
        url = "https://stats.iihf.com/ihi/%d/index.html" % tid  # varaleið ef IIHF opnar aftur
        try:
            rows = ihi_parse(fetch_page(url), tid, gender, comp, url)
        except Exception as e:
            print("X  Íshokkí mót %d: tókst ekki (%s)" % (tid, e))
            continue
        mine = [r for r in rows if r["home"] in SPORT_TEAMS or r["away"] in SPORT_TEAMS]
        print("   Íshokkí %s: %d leikir alls, %d hjá SA, lið: %s" % (
            comp, len(rows), len(mine), sorted({r["home"] for r in rows} | {r["away"] for r in rows})))
        out += mine
    return out


# Blak: Blaksamband Íslands (bli-web.dataproject.com). Hver leikur er með auðkennd svæði í HTML.
BLI_BASE = "https://bli-web.dataproject.com/"
# (mót-númer, kyn, nafn, fasa-númer eða None = finn fasana á forsíðu mótsins)
BLI_COMPETITIONS = [(142, "Karlar", "Unbrokendeild karla", 209), (143, "Konur", "Unbrokendeild kvenna", 211),
                    (151, "Karlar", "Bikarkeppni karla", None), (144, "Konur", "Kjörísbikar kvenna", None)]
BLI_DATE = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{4})\s*-\s*(\d{1,2}):(\d{2})")


def _bli_span(chunk, suffix):
    m = re.search(r'id="[^"]*_%s"[^>]*>([^<]*)<' % suffix, chunk)
    return html.unescape(m.group(1)).strip() if m else ""


def bli_parse_old(page, gender, comp, link):
    starts = [m.start() for m in re.finditer(r'id="[^"]*_LB_DataOra"', page)]
    out = []
    for i, s in enumerate(starts):
        chunk = page[s: starts[i + 1] if i + 1 < len(starts) else s + 6000]
        d = BLI_DATE.search(_bli_span(chunk, "LB_DataOra"))
        home, away = _bli_span(chunk, "LBL_HomeTeamName"), _bli_span(chunk, "LBL_GuestTeamName")
        if not d or not home or not away:
            continue
        hh, mm = int(d.group(4)), d.group(5)
        out.append({"sport": "Blak", "gender": gender, "comp": comp,
                    "date": "%s-%02d-%02d" % (d.group(3), int(d.group(2)), int(d.group(1))),
                    "time": "" if (hh == 0 and mm == "00") else "%02d:%s" % (hh, mm),
                    "home": home, "away": away,
                    "rh": _bli_span(chunk, "LB_SetCasa"), "ra": _bli_span(chunk, "LB_SetOspiti"),
                    "venue": _bli_span(chunk, "LB_Palasport"), "link": link})
    return out


def _bli_sets(g, it, en):
    """Fjöldi hrinu sem lið vann: fyrst LB_SetCasa/Ospiti, annars reitur með 'Set'/'Result' og heimaliðs/gestaliðs-heiti."""
    v = g.get("LB_Set" + it, "")
    if v.strip().isdigit():
        return v.strip()
    for k, val in g.items():
        kl = k.lower()
        if val.strip().isdigit() and ("set" in kl or "result" in kl or "score" in kl) and (it.lower() in kl or en.lower() in kl):
            return val.strip()
    return v


def bli_parse(page, gender, comp, link):
    """Hver leikur hefur sitt auðkenni (RADLIST_Matches_ctrlN) og tvö útlit: Label2/Label4 eða LBL_HomeTeamName/LBL_GuestTeamName.
    Ég les alla reiti eftir auðkenni leiksins svo enginn leikur týnist og dagsetning lendir alltaf á réttum leik."""
    for m in re.finditer(r"TeamLogo/\d+/\d+/TeamLogo_(\d+)\.jpg[^<]{0,60}</div>\s*</td>\s*<td[^>]*>\s*([^<]+?)\s*</td>", page):
        add_logo(html.unescape(m.group(2)), "https://images.dataproject.com/bli/TeamLogo/40/30/TeamLogo_%s.jpg" % m.group(1))
    games, order = {}, []
    for m in re.finditer(r'<span[^>]*\bid="([^"]*?RADLIST_Matches_ctrl\d+)_(\w+)"[^>]*>(.*?)</span>', page, re.S):
        # spilaðir leikir hafa oft innihald með merkingu inni í reitnum (t.d. feitletrað sigurlið): fjarlægi hana og les textann
        key, name, val = m.group(1), m.group(2), html.unescape(re.sub(r"<[^>]*>", "", m.group(3))).strip()
        if key not in games:
            games[key] = {}
            order.append(key)
        if val and name not in games[key]:
            games[key][name] = val
    # spilaðir leikir geta komið í tveimur hlutum (heimalið og gestalið sitt í hvorum) með sömu dagsetningu og stað: sameina
    merged, morder = {}, []
    for key in order:
        g = games[key]
        mk = (g.get("LB_DataOra", ""), g.get("LB_Palasport", "")) if g.get("LB_DataOra") else (key,)
        if mk not in merged:
            merged[mk] = {}
            morder.append(mk)
        for k_, v_ in g.items():
            merged[mk].setdefault(k_, v_)
    out = []
    for mk in morder:
        g = merged[mk]
        d = BLI_DATE.search(g.get("LB_DataOra", ""))
        if not d:  # spilaður leikur getur haft dagsetninguna í öðrum reit
            for v_ in g.values():
                d = BLI_DATE.search(v_)
                if d:
                    break
        home = g.get("LBL_HomeTeamName") or g.get("Label2", "")
        away = g.get("LBL_GuestTeamName") or g.get("Label4", "")
        if not d or not home or not away:
            continue
        hh, mm = int(d.group(4)), d.group(5)
        out.append({"sport": "Blak", "gender": gender, "comp": comp,
                    "date": "%s-%02d-%02d" % (d.group(3), int(d.group(2)), int(d.group(1))),
                    "time": "" if (hh == 0 and mm == "00") else "%02d:%s" % (hh, mm),
                    "home": home, "away": away,
                    "rh": _bli_sets(g, "Casa", "Home"), "ra": _bli_sets(g, "Ospiti", "Guest"),
                    "venue": g.get("LB_Palasport", ""), "link": link})
    return out or bli_parse_old(page, gender, comp, link)


def read_bli(today):
    out = []
    for cid, gender, comp, pid in BLI_COMPETITIONS:
        try:
            pids = [pid] if pid else sorted({int(x) for x in re.findall(
                r"CompetitionMatches\.aspx\?ID=%d(?:&amp;|&)PID=(\d+)" % cid,
                fetch_page(BLI_BASE + "CompetitionHome.aspx?ID=%d" % cid))})
        except Exception as e:
            print("X  Blak %s: tókst ekki að finna fasa (%s)" % (comp, e))
            continue
        rows = []
        for p in pids:
            url = BLI_BASE + "CompetitionMatches.aspx?ID=%d&PID=%d" % (cid, p)
            try:
                rows += bli_parse(fetch_page(url), gender, comp, url)
            except Exception as e:
                print("X  Blak %s (fasi %d): tókst ekki (%s)" % (comp, p, e))
            time.sleep(0.3)
        mine = [r for r in rows if r["home"] in SPORT_TEAMS or r["away"] in SPORT_TEAMS]
        print("   Blak %s: fasar %s, %d leikir alls, %d hjá KA" % (comp, pids, len(rows), len(mine)))
        past = [r for r in mine if r["date"] <= today.isoformat()]
        noresult = [r for r in past if not (r["rh"] and r["ra"])]
        print("   Blak %s: %d leikir spilaðir, %d án úrslita" % (comp, len(past), len(noresult)))
        for r in noresult[:2]:
            print("     án úrslita: %s %s – %s" % (r["date"], r["home"], r["away"]))
        out += mine
    return out


# Körfubolti: mótayfirlit KKÍ sækir leiki úr þjónustu (baskethotel.com). Við biðjum um sömu síðu og KKÍ sjálft gerir.
KKI_API = "a0d07178160bf749eb6e5e761fc623fe42e2bb57"
KKI_STATE = "zJ9uKouyG33qaF8IIQPsd7FgE2CH/uG9vnVV9mJJEDJhOjEyOntzOjE5OiJsZWFndWVfbGlua192aXNpYmxlIjtzOjE6IjEiO3M6MTc6InRlYW1fbGlua192aXNpYmxlIjtzOjE6IjEiO3M6MTc6ImdhbWVfbGlua192aXNpYmxlIjtzOjE6IjEiO3M6MTk6InBsYXllcl9saW5rX3Zpc2libGUiO3M6MToiMSI7czoxNDoiZ2FtZV9saW5rX3R5cGUiO3M6MToiMyI7czoxNzoiZ2FtZV9saW5rX2hhbmRsZXIiO3M6MTI6Im5hdmlnYXRlR2FtZSI7czoxNDoidGVhbV9saW5rX3R5cGUiO3M6MToiMyI7czoxNzoidGVhbV9saW5rX2hhbmRsZXIiO3M6MTI6Im5hdmlnYXRlVGVhbSI7czoxOToiZGF0ZV9yYW5nZV9zZWxlY3RvciI7czoxOiIxIjtzOjIwOiJzdGFnZV9sZXZlbHNfdmlzaWJsZSI7czoxOiIyIjtzOjE3OiJzaG93X2NoYW5uZWxfbG9nbyI7czoxOiIxIjtzOjE3OiJjaGFubmVsX2xvZ29fc2l6ZSI7czo1OiI0MHg0MCI7fQ=="
KKI_CLUB = 1567  # Þór Akureyri
KKI_LEAGUES = [191, 231, 190, 189, 205, 208]  # 1. deild karla/kvenna, Bónus deild karla/kvenna, VÍS bikar karla/kvenna
KKI_LINK = "https://www.kki.is/motamal/leikir-og-urslit/motayfirlit/"
KKI_NAMES_FILE = "kki_deildir.json"   # heiti hverrar deildar (league_id → nafn) eins og það kemur í leikjagögnum KKÍ
KKI_NAMES = {}                         # fyllt í read_kki; töflurnar (stand_kki) nota sama heiti


def kki_name(lg, fallback):
    """Heiti deildar úr gögnum KKÍ (sama og leikirnir), annars síðasta þekkta heiti, annars fallback."""
    if lg in KKI_NAMES:
        return KKI_NAMES[lg]
    return (_load(KKI_NAMES_FILE, {}) or {}).get(str(lg)) or fallback
KKI_DATE = re.compile(r"(\d{2})-(\d{2})-(\d{4}) (\d{2}):(\d{2})")


KKI_PARAMS = [("league_link_visible", "1"), ("team_link_visible", "1"), ("game_link_visible", "1"), ("player_link_visible", "1"),
              ("game_link_type", "3"), ("game_link_handler", "navigateGame"), ("team_link_type", "3"), ("team_link_handler", "navigateTeam"),
              ("date_range_selector", "1"), ("stage_levels_visible", "2"), ("show_channel_logo", "1"), ("channel_logo_size", "40x40")]


def kki_fresh_state():
    """„state“ er undirritað af baskethotel og fastur lykill hættir að gilda (gerðist ~mið. des. 2026: allar deildir tómar).
    Sækjum nýjan í hverri keyrslu með sömu stillingum og KKÍ notar; fasti KKI_STATE er aðeins varaleið."""
    global KKI_STATE
    try:
        kw = {"container": "6-510-container", "widget": 510}
        kw.update({"param__" + k: v for k, v in KKI_PARAMS})
        st = re.search(r"state:\s*'([^']+)'", kki_unesc(kki_fetch(kki_stand_url(**kw))))
        if st:
            KKI_STATE = st.group(1)
            return True
        print("X  Körfubolti: fann ekki nýjan state – nota fastann")
    except Exception as e:
        print("X  Körfubolti: nýr state tókst ekki (%s) – nota fastann" % e)
    return False


def kki_url(league, page, d_from, d_to):
    return ("https://widgets.baskethotel.com/widget-service/show?&api=%s&lang=is&nnav=1&nav_object=0&hide_full_birth_date=0"
            "&flash=0&request[0][container]=6-510-container&request[0][widget]=510&request[0][part]=schedule_and_results"
            "&request[0][state]=%s&request[0][param][season_id]=&request[0][param][filter][club]=%d"
            "&request[0][param][filter][league]=%d&request[0][param][filter][dateRangeFrom]=%s"
            "&request[0][param][filter][dateRangeTo]=%s&request[0][param][page]=%d"
            % (KKI_API, KKI_STATE, KKI_CLUB, league, d_from, d_to, page))


def kki_parse(raw):
    """Svarið er JavaScript með HTML-töflu innan í streng. Hver leikur er ein röð (tr)."""
    s = re.sub(r"\\[nrt]", " ", raw)
    s = re.sub(r"\\(.)", r"\1", s)
    out = []
    for row in re.split(r"<tr class=", s)[1:]:
        d = KKI_DATE.search(row)
        teams = [html.unescape(x).strip() for x in re.findall(r"team_id=\"\d+\"[^>]*>([^<]*)</a>", row)]
        texts = [html.unescape(x).strip() for x in re.findall(r"<td>([^<]*)</td>", row)]
        if not d or len(teams) < 2 or not texts:
            continue
        sc = re.search(r"(\d+)<span></span>:<span></span>(\d+)", row)
        gid, sid, lid = (re.search(k + r'="(\d+)"', row) for k in ("game_id", "season_id", "league_id"))
        link = ""
        if gid and sid:  # beinn tengill á leikinn sjálfan (tölfræði leiks) á kki.is
            link = "https://www.kki.is/motamal/leikir-og-urslit/motayfirlit/Leikur?league_id=%s&season_id=%s&game_id=%s" % (
                lid.group(1) if lid else "", sid.group(1), gid.group(1))
        out.append({"link": link, "date": "%s-%s-%s" % (d.group(3), d.group(2), d.group(1)),
                    "time": "%s:%s" % (d.group(4), d.group(5)) if d.group(4) + d.group(5) != "0000" else "",
                    "league": texts[0], "venue": texts[1] if len(texts) > 1 else "",
                    "home": teams[0], "away": teams[1],
                    "rh": sc.group(1) if sc else "", "ra": sc.group(2) if sc else ""})
    return out


def kki_fetch(url):
    if not allowed(url):
        raise RuntimeError("robots.txt bannar aðgang að widgets.baskethotel.com")
    req = urllib.request.Request(url, headers=dict(DEEP_UA, Referer="https://www.kki.is/"))
    with OPENER.open(req, timeout=25) as r:
        cs = r.headers.get_content_charset() or "latin-1"
        return r.read(3000000).decode(cs, "replace")


def read_kki(today):
    start_year = today.year if today.month >= 8 else today.year - 1
    d_from, d_to = "%d-08-01" % start_year, "%d-07-31" % (start_year + 1)
    out = []
    kki_fresh_state()
    for lg in KKI_LEAGUES:
        rows = []
        for page in range(1, 6):
            try:
                got = kki_parse(kki_fetch(kki_url(lg, page, d_from, d_to)))
            except Exception as e:
                print("X  Körfubolti deild %d síða %d: tókst ekki (%s)" % (lg, page, e))
                break
            rows += got
            if len(got) < 20:
                break
            time.sleep(0.3)
        mine = [r for r in rows if r["home"] in SPORT_TEAMS or r["away"] in SPORT_TEAMS]
        if rows and rows[0]["league"]:
            KKI_NAMES[lg] = rows[0]["league"]
        if rows:
            print("   Körfubolti deild %d (%s): %d leikir, %d hjá Þór Ak." % (lg, rows[0]["league"], len(rows), len(mine)))
        for r in mine:
            low = r["league"].lower()
            out.append({"sport": "Körfubolti", "gender": "Konur" if ("kvenna" in low or "konur" in low) else "Karlar",
                        "comp": r["league"], "date": r["date"], "time": r["time"], "home": r["home"], "away": r["away"],
                        "rh": r["rh"], "ra": r["ra"], "venue": r["venue"], "link": r.get("link") or KKI_LINK})
        time.sleep(0.3)
    if KKI_NAMES:
        try:
            names = _load(KKI_NAMES_FILE, {}) or {}
            names.update({str(k): v for k, v in KKI_NAMES.items()})
            with open(KKI_NAMES_FILE, "w", encoding="utf-8") as f:
                json.dump(names, f, ensure_ascii=False, indent=1)
        except Exception as e:
            print("X  KKÍ deildaheiti: gat ekki vistað (%s)" % e)
    return out


def fix_kki_names(stand):
    """Töflur KKÍ fá sama heiti og leikirnir (read_kki og töflurnar keyra samtímis, svo heitin eru samræmd aftur hér).
    Skilar True ef einhverju var breytt."""
    changed = False
    for g in stand or []:
        if g.get("sport") == "Körfubolti" and g.get("lg"):
            n = kki_name(g["lg"], g["comp"])
            if n != g["comp"]:
                print("   Tafla KKÍ: „%s“ → „%s“ (heiti úr leikjagögnum KKÍ)" % (g["comp"], n))
                g["comp"] = n
                changed = True
    return changed


# Fótbolti: KSÍ. Hvert mót hefur síðu með leikjum sem eftir eru og aðra með úrslitum (bæði birt í HTML).
KSI_BASE = "https://www.ksi.is"
KSI_SEARCH = ["besta", "mj%C3%B3lkurbikar", "lengjudeild", "lengjubikar"]  # Besta, Mjólkurbikar, Lengjudeild, Lengjubikar
KSI_MONTHS = {"janúar": 1, "febrúar": 2, "mars": 3, "apríl": 4, "maí": 5, "júní": 6, "júlí": 7, "ágúst": 8,
              "september": 9, "október": 10, "nóvember": 11, "desember": 12}
KSI_DATE = re.compile(r"(?:Mán|Þri|Mið|Fim|Fös|Lau|Sun)\s+(\d{1,2})\.\s+([a-zæðöáéíóúýþ]+)\s+(\d{2}):(\d{2})")
KSI_SCORE = re.compile(r"^(\d+)\s*-\s*(\d+)$")


def ksi_date(day, month, today):
    """Dagsetningar á KSÍ hafa ekki ártal – vel það ár sem gerir dagsetninguna næsta deginum í dag."""
    best = None
    for y in (today.year - 1, today.year, today.year + 1):
        try:
            d = date(y, month, day)
        except ValueError:
            continue
        if best is None or abs((d - today).days) < abs((best - today).days):
            best = d
    return best


def ksi_logos(page):
    for im in re.finditer(r"<img\b[^>]*>", page):
        tag = im.group(0)
        a_ = re.search(r'alt="([^"]+)"', tag)
        s_ = re.search(r'src="(https://comet\.ksi\.is/file\?id=[^"]+)"', tag)
        if a_ and s_:
            add_logo(html.unescape(a_.group(1)).strip(), html.unescape(s_.group(1)))


def ksi_parse(page, today, cid):
    ksi_logos(page)
    marks = [m for m in re.finditer(r"<span[^>]*>\s*((?:Mán|Þri|Mið|Fim|Fös|Lau|Sun)\s+\d{1,2}\.\s+[^<\s]+\s+\d{2}:\d{2})\s*</span>", page)]
    out = []
    for i, mk in enumerate(marks):
        chunk = page[mk.start(): marks[i + 1].start() if i + 1 < len(marks) else mk.start() + 5000]
        dm = KSI_DATE.search(mk.group(1))
        mon = KSI_MONTHS.get(dm.group(2)) if dm else None
        if not mon:
            continue
        txt = re.sub(r"(?is)<(svg|script|style)\b[^>]*/>", " ", chunk)
        txt = re.sub(r"(?is)<(svg|script|style)\b.*?</\1>", " ", txt)
        toks = [html.unescape(t).strip() for t in re.sub(r"<[^>]+>", "\n", txt).split("\n")]
        toks = [re.sub(r"\s+", " ", t) for t in toks if t.strip()]
        j = next((k for k in range(1, min(len(toks), 12)) if KSI_SCORE.match(toks[k]) or toks[k] in ("-", "–")), None)
        if j is None or j < 3 or j + 1 >= len(toks):
            continue
        sc = KSI_SCORE.match(toks[j])
        d = ksi_date(int(dm.group(1)), mon, today)
        gid = re.search(r"leikur\?id=(\d+)", chunk)
        out.append({"date": d.isoformat(), "time": "" if dm.group(3) + dm.group(4) == "0000" else "%s:%s" % (dm.group(3), dm.group(4)),
                    "venue": toks[1] if j - 2 > 1 else "", "comp": toks[j - 2], "home": toks[j - 1], "away": toks[j + 1],
                    "rh": sc.group(1) if sc else "", "ra": sc.group(2) if sc else "",
                    "link": "%s/leikir-og-urslit/felagslid/leikur?id=%s" % (KSI_BASE, gid.group(1)) if gid
                    else "%s/oll-mot/mot/?id=%s&banner-tab=matches-and-results" % (KSI_BASE, cid)})
    return out


def ksi_competitions(today):
    seasons = [today.year] + ([today.year + 1] if today.month >= 10 else [])
    found = {}
    for s in seasons:
        for name in KSI_SEARCH:
            try:
                page = fetch_page("%s/oll-mot/?tab=leit&name=%s&season=%d&pageSize=50" % (KSI_BASE, name, s))
            except Exception as e:
                print("X  KSÍ leit %s %d: tókst ekki (%s)" % (name, s, e))
                continue
            for m in re.finditer(r'href="[^"]*/oll-mot/mot/?\?id=(\d+)[^"]*"[^>]*>(.*?)</a>', page, re.S):
                label = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", m.group(2)))).strip()
                # aðeins deildin sjálf, efri/neðri hluti og úrslitakeppnir – ekki riðlar Lengjubikarsins
                if label and not re.search(r"Rið(i)?ll|deild (A|B|C)\b", label) and "Umspil" not in label:
                    found[m.group(1)] = label
            time.sleep(0.2)
    return found


def read_ksi(today):
    comps = ksi_competitions(today)
    out, seen_teams = [], set()
    for cid, label in comps.items():
        rows = []
        for suffix in ("", "&toggle=results"):
            try:
                rows += ksi_parse(fetch_page("%s/oll-mot/mot/?id=%s&banner-tab=matches-and-results%s" % (KSI_BASE, cid, suffix)), today, cid)
            except Exception as e:
                print("X  KSÍ %s: tókst ekki (%s)" % (label, e))
            time.sleep(0.2)
        mine = [r for r in rows if r["home"] in SPORT_TEAMS or r["away"] in SPORT_TEAMS]
        if mine:
            print("   KSÍ %s: %d leikir alls, %d hjá Akureyrarliðum" % (label, len(rows), len(mine)))
        for r in mine:
            low = (r["comp"] or label).lower()
            out.append({"sport": "Fótbolti", "gender": "Konur" if "kvenna" in low else "Karlar",
                        "comp": re.sub(r"\s*\b20\d\d\b", "", r["comp"] or label), "date": r["date"], "time": r["time"],
                        "home": r["home"], "away": r["away"], "rh": r["rh"], "ra": r["ra"], "venue": r["venue"], "link": r["link"]})
    print("   KSÍ: %d mót skoðuð" % len(comps))
    return out


SPORT_SOURCES = [("Handbolti", read_hsi), ("Íshokkí", read_ihi), ("Blak", read_bli), ("Körfubolti", read_kki), ("Fótbolti", read_ksi)]


def hbstatz_live():
    """Handbolti: hbstatz.is birtir leiki dagsins (í gangi og framundan) með slóð á beina tölfræði.
    Skilar (dagsetning, {(heimalið-HSÍ-nr, gestalið-HSÍ-nr): slóð})."""
    try:
        d = fetch_json("https://www.hbstatz.is/api/live.php")
    except Exception as e:
        print("X  hbstatz: tókst ekki (%s)" % e)
        return "", {}
    out = {}
    for lst in ("upcoming", "finished", "live"):
        for g in d.get(lst) or []:
            try:
                key = (int(g["home"]["hsi_id"]), int(g["away"]["hsi_id"]))
            except (KeyError, TypeError, ValueError):
                continue
            if g.get("reportUrl"):
                out[key] = "https://www.hbstatz.is/" + g["reportUrl"].lstrip("/")
    print("   hbstatz: %d leikir dagsins (%s)" % (len(out), d.get("date")))
    return d.get("date") or "", out


# Körfubolti í beinni: KKÍ sýnir leiki dagsins á forsíðunni úr Genius Sports-forriti (sama forrit og kki.is felur inn).
# Þar eru leikir gærdagsins, dagsins í dag og morgundagsins með slóð á FIBA LiveStats (númer leiks).
FIBA_WIDGET = "https://widget.wh.geniussports.com/widget/?0MLTTXJM1APRHDRGFW1S47R3OBIO1Q"
FIBA_LIVE_URL = "https://fibalivestats.dcd.shared.geniussports.com/u/KKI/%s/"
FIBA_MONTHS = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6, "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}


def fiba_parse(script):
    """Forritið skilar JavaScript með HTML í streng (var html = "..."). Skilar lista af leikjum: númer, deild, staða, liðskóðar, dagsetning."""
    m = re.search(r'var html = ("(?:[^"\\]|\\.)*");', script, re.S)
    if not m:
        return []
    page = json.loads(m.group(1))
    out = []
    for li in re.finditer(r'<li class="spls_lsmatch([^"]*)">\s*<a href="[^"]*/KKI/(\d+)/"[^>]*>(.*?)</a>\s*</li>', page, re.S):
        b = li.group(3)
        g = lambda r: (re.search(r, b) or [None, ""])[1].strip()
        names = [html.unescape(x).strip() for x in re.findall(r'teamname"\s*>([^<]*)<', b)]
        if len(names) < 2:
            continue
        ds = re.match(r"(\d{1,2}) ([A-Za-z]{3}) (\d{4})", g(r'spls_datefield"\s*>([^<]*)<'))
        out.append({"id": li.group(2), "comp": html.unescape(g(r'spls_matchcomp"\s*>([^<]*)<')),
                    "status": g(r'spls_matchstatus"\s*>([^<]*)<'), "home": names[0], "away": names[1],
                    "date": date(int(ds.group(3)), FIBA_MONTHS.get(ds.group(2), 1), int(ds.group(1))).isoformat() if ds else ""})
    return out


def fiba_matches():
    try:
        req = urllib.request.Request(FIBA_WIDGET, headers=dict(DEEP_UA, Referer="https://www.kki.is/"))
        with OPENER.open(req, timeout=20) as r:
            lst = fiba_parse(r.read(2000000).decode("utf-8", "replace"))
        print("   FIBA LiveStats: %d leikir í lista KKÍ" % len(lst))
        return lst
    except Exception as e:
        print("X  FIBA LiveStats: tókst ekki (%s)" % e)
        return []


def fiba_same(code, name):
    """Liðskóði í FIBA (t.d. ÞÓR, HAU, ÍR.) á móti nafni liðs hjá KKÍ (t.d. Þór Ak., Haukar, ÍR): fyrstu stafir fyrsta orðs."""
    c = code.rstrip(".").upper()
    w = (name.split() or [""])[0].rstrip(".").upper()
    return bool(c) and bool(w) and w.startswith(c)


def fiba_url(fiba, home, away, day, today):
    """Slóð á beina tölfræði leiksins ef hann er á lista KKÍ. Leikir í gangi hafa enga dagsetningu og teljast leikir dagsins."""
    for f in fiba:
        if not (fiba_same(f["home"], home) and fiba_same(f["away"], away)):
            continue
        when = f["date"] or today
        if when == day:
            return FIBA_LIVE_URL % f["id"]
    return ""


def handvirk_urslit(path="urslit_handvirk.json"):
    """Úrslit sem Hermann gefur upp (2027-01-02): {(íþrótt, kyn, dagur, heimalið, útilið): (h, ú)}."""
    out = {}
    try:
        rows = json.load(open(path, encoding="utf-8")).get("urslit", [])
    except FileNotFoundError:
        return out
    except Exception as e:
        print("X  urslit_handvirk.json ólæsileg (%s)" % e)
        return out
    for r in rows:
        m = re.fullmatch(r"\s*(\d{1,3})\s*[-–:]\s*(\d{1,3})\s*", str(r.get("urslit") or ""))
        if m and r.get("dagur") and r.get("heimalid") and r.get("utilid"):
            out[(r.get("ithrott"), r.get("kyn"), r["dagur"], r["heimalid"].strip(), r["utilid"].strip())] = (m.group(1), m.group(2))
    return out


def apply_handvirk(fresh, events, man):
    """Handvirk úrslit á leiki án opinberra úrslita. Opinber úrslit gilda alltaf; ef þau stangast á → VIÐVÖRUN."""
    if not man:
        return
    for m in fresh:
        k = (m.get("sport"), m.get("gender"), m.get("date"), m.get("home"), m.get("away"))
        if k not in man:
            continue
        h, a = man[k]
        if m.get("rh") and m.get("ra"):
            if (str(m["rh"]), str(m["ra"])) != (h, a):
                print("VIÐVÖRUN Úrslit stangast á: %s %s %s %s – %s: opinber %s–%s, handvirk %s–%s (opinber gildir)" % (k[0], k[1], k[2], k[3], k[4], m["rh"], m["ra"], h, a))
        else:
            m["rh"], m["ra"] = h, a
            print("   Handvirk úrslit: %s %s %s %s – %s %s–%s" % (k[0], k[1], k[2], k[3], k[4], h, a))
    for e in events:
        try:
            home, away = [x.strip() for x in e["title"].split(" – ")]
        except (KeyError, ValueError):
            continue
        k = (e.get("sport"), e.get("gender"), e.get("start"), home, away)
        if k in man and not e.get("res"):
            e["res"] = "%s–%s" % man[k]


def collect_sports(old, today):
    hb_date, hb_urls = hbstatz_live()
    fiba = fiba_matches()
    matches = []
    for name, reader in SPORT_SOURCES:
        try:
            got = reader(today)
        except Exception as e:
            print("X  Íþróttir %s: tókst ekki (%s)" % (name, e))
            got = []
        if not got:
            print("VIÐVÖRUN Íþróttir %s: engir leikir, held í fyrri lista" % name)
            keep = [e for e in old if e.get("sport") == name]
            matches_old = keep
            matches.append(("old", matches_old))
            continue
        matches.append(("new", got))
    t0 = today.isoformat()
    cutoff = (today - timedelta(days=SPORT_RESULT_DAYS)).isoformat()
    events, fresh = [], []
    for kind, lst in matches:
        if kind == "old":
            for e in lst:  # íshokkí: leikstaður á leikjum sem haldið er í (IIHF-gögnin gefa engan stað)
                if e.get("sport") == "Íshokkí":
                    v = IHI_VENUE.get((e.get("title") or "").split(" – ")[0].strip(), "")
                    parts = [p for p in (e.get("note") or "").split(" · ") if p]
                    if v and v not in parts and "Frestað" not in parts:
                        e["note"] = " · ".join(parts + [v])
            events += [e for e in lst if e.get("end", "") >= cutoff]
        else:
            fresh += lst

    man = handvirk_urslit()
    apply_handvirk(fresh, events, man)

    def played(m):
        return bool(m["rh"] and m["ra"]) and m["date"] <= t0

    def mine(m):
        return m["home"] if m["home"] in SPORT_TEAMS else m["away"]

    groups = {}
    for m in fresh:
        groups.setdefault((m["sport"], m["gender"], mine(m)), []).append(m)
    for key, lst in groups.items():
        lst.sort(key=lambda m: (m["date"], m["time"]))
        done = [m for m in lst if played(m)]
        last = ""
        if done:
            m = done[-1]
            try:
                a, b = int(m["rh"]), int(m["ra"])
                mine_home = m["home"] == key[2]
                diff = (a - b) if mine_home else (b - a)
                word = "sigur" if diff > 0 else ("tap" if diff < 0 else "jafntefli")
            except ValueError:
                word = "úrslit"
            last = "%s, %s %s–%s %s" % (word, m["home"], m["rh"], m["ra"], m["away"])
        first_up = True
        for m in lst:
            home_game = m["home"] in SPORT_TEAMS
            tags = ["Heimaleikur" if home_game else "Útileikur"]
            if m["comp"]:
                tags.append(m["comp"])
            if m["venue"]:
                tags.append(m["venue"])
            e = {"title": "%s – %s" % (m["home"], m["away"]), "source": "Íþróttir", "sport": m["sport"],
                 "gender": m["gender"], "link": m["link"], "start": m["date"], "end": m["date"],
                 "time": m["time"], "image": None, "note": " · ".join(tags),
                 "teams": [x for x in (m["home"], m["away"]) if x in SPORT_TEAMS]}
            try:
                hb = hb_urls.get((int(m.get("hid")), int(m.get("aid")))) if m["date"] == hb_date else None
            except (TypeError, ValueError):
                hb = None
            if hb:
                e["live"] = hb
            if m["sport"] == "Körfubolti" and not e.get("live"):
                fu = fiba_url(fiba, m["home"], m["away"], m["date"], t0)
                if fu:
                    e["live"] = fu
                    fid = re.search(r"/(\d{5,9})/?$", fu)
                    if fid:
                        e["fiba"] = fid.group(1)  # leikjanúmer FIBA: vefur og app sækja beina stöðu með Worker /kki?id=
            if played(m):
                if m["date"] < cutoff:
                    continue
                e["res"] = "%s–%s" % (m["rh"], m["ra"])
            else:
                if m["date"] < t0:
                    continue  # leikur liðinn en engin úrslit komin
                first_up = False
            events.append(e)
    # ef heilt mót (íþrótt + kyn) skilaði engu núna (t.d. tímabundin villa) held ég í síðustu þekktu leiki þess
    fresh_groups = {(m["sport"], m["gender"]) for m in fresh}
    for e in old:
        # (aðeins leikir liða sem við fylgjumst enn með – t.d. ekki gamlir Þór/KA-leikir)
        if (e.get("sport") and (e["sport"], e.get("gender")) not in fresh_groups and e.get("end", "") >= cutoff
                and any(t in SPORT_TEAMS for t in e.get("teams") or [])):
            events.append(e)
    # sami leikur tveggja Akureyrarliða kemur úr báðum hópum – fjarlægi tvítekningar
    seen, uniq = set(), []
    for e in events:
        k = (e["sport"], e["gender"], e["title"], e["start"])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(e)
    apply_handvirk([], uniq, man)  # leikir sem haldið var í (heimild brást) fá líka handvirk úrslit
    try:
        with open("news.json", encoding="utf-8") as f:
            ihi_results_from_news(uniq, json.load(f), today)
    except Exception as e:
        print("X  Íshokkíúrslit úr fréttum: %s" % e)
    print("OK Íþróttir: %d spjöld (leikir framundan og nýleg úrslit)" % len(uniq))
    return uniq


# Íshokkíúrslit úr fréttum (2026-12-14): stats.iihf.com lokar á sjálfvirkan lestur (robots.txt → 403 síðan ~2.12.), svo leikir sem
# haldið er í fá engin úrslit. Staðbundnir miðlar segja frá úrslitunum („Lokatölur urðu 6-1“, „töpuðu 1-6 fyrir SR-ingum“).
# Úrslit eru aðeins sett ef EIN frétt (0–3 dögum eftir leik) nefnir mótherjann, eitt kyn, eina markatölu og skýrt sigur EÐA tap.
IHI_OPP = {"SR": r"\bSR\b|SR-ing|Skautafélag\w* Reykjavíkur", "Fjölnir": r"Fjölni", "U20": r"\bU[- ]?20\b"}
IHI_NEWS_SRC = {"Akureyri.net", "Skautafélag Akureyrar", "Vikudagur", "Kaffið", "RÚV", "Vísir", "mbl.is"}
_IHI_WIN = re.compile(r"\b(?:sigur|sigri|sigraði|sigruðu|vann|vannst|unnu|lögðu)\b", re.I)
_IHI_LOSS = re.compile(r"\b(?:tap|töpuðu|tapaði|tapið|lutu|biðu lægri)\b", re.I)
_IHI_GENDER = {"Konur": re.compile(r"kvenna|kvennalið|SA-kon|konurnar|konur\b", re.I),
               "Karlar": re.compile(r"karla|karlalið|Víking", re.I)}
_IHI_SC = re.compile(r"(?<![\d.,:])(\d{1,2})\s?[-–]\s?(\d{1,2})(?![\d,.:]\d|\d)")


def ihi_results_from_news(events, news, today):
    for e in events:
        if e.get("sport") != "Íshokkí" or e.get("res") or not e.get("start") or e["start"] >= today.isoformat():
            continue
        try:
            home, away = [x.strip() for x in e["title"].split(" – ")]
        except ValueError:
            continue
        ours = home if home in SPORT_TEAMS else away
        opp = away if ours == home else home
        if ours not in SPORT_TEAMS or opp not in IHI_OPP:
            continue
        d0 = date.fromisoformat(e["start"])
        found = set()
        for n in news:
            if n.get("source") not in IHI_NEWS_SRC:
                continue
            try:
                nd = date.fromisoformat((n.get("date") or "")[:10])
            except ValueError:
                continue
            if not (d0 <= nd <= d0 + timedelta(days=3)):
                continue
            t = "%s. %s" % (n.get("title") or "", n.get("summary") or "")
            if not re.search(IHI_OPP[opp], t) or not re.search(r"íshokk|\bSA\b|Skautafélag\w* Akureyrar|Toppdeild", t, re.I):
                continue
            g = [k for k, rx in _IHI_GENDER.items() if rx.search(t)]
            scores = {tuple(sorted((int(a), int(b)))) for a, b in _IHI_SC.findall(t)}
            win, loss = bool(_IHI_WIN.search(t)), bool(_IHI_LOSS.search(t))
            if g != [e.get("gender")] or len(scores) != 1 or win == loss:
                continue
            lo, hi = next(iter(scores))
            if lo == hi:
                continue
            o, th = (hi, lo) if win else (lo, hi)  # (okkar mörk, þeirra)
            found.add(((o, th) if ours == home else (th, o), n["source"], n["title"]))
        res = {r for r, _, _ in found}
        if len(res) == 1:
            (rh, ra), src, title = sorted(found)[0]
            e["res"] = "%d–%d" % (rh, ra)
            print("   Íshokkíúrslit úr frétt: %s %s (%s) %s – „%s“ (%s)" % (e["start"], e["title"], e["gender"], e["res"], title, src))
        elif len(res) > 1:
            print("VIÐVÖRUN Íshokkí %s %s: fréttir stangast á %s – engin úrslit sett" % (e["start"], e["title"], sorted(res)))


# ---------- Flug frá Akureyri ----------
# Gögnin eru handskráð í flug.json (sjá demo_flights fyrir sniðið). Flug með "until" sem er liðið hverfa sjálfkrafa.
def load_flights(today):
    """Aðeins staðfest flug. kind=weekly: fast vikuleg áætlun (dagatal). kind=trip: ein ferð með upphafs- og lokadegi."""
    raw = _load("flug.json", None)
    if not isinstance(raw, list):
        print("X  Flug: flug.json fannst ekki")
        return []
    out, skipped = [], 0
    for f in raw:
        if not isinstance(f, dict) or not f.get("to") or not f.get("operator"):
            continue
        if f.get("confirmed") is not True:
            skipped += 1
            continue
        days = f.get("days") if isinstance(f.get("days"), list) else []
        kind = f.get("kind") or ("weekly" if days and f.get("from") and f.get("until") else "trip")
        c = {"kind": kind, "to": str(f["to"]), "short": str(f.get("short") or f["to"]), "operator": str(f["operator"]), "days": days,
             "from": f.get("from") or "", "until": f.get("until") or "", "start": f.get("start") or f.get("from") or "",
             "end": f.get("end") or f.get("until") or "", "times": f.get("times") or "", "price": f.get("price") or "",
             "note": f.get("note") or "", "link": f.get("link") or "", "linkText": f.get("linkText") or "", "flag": f.get("flag") or "",
             "bookRT": f.get("bookRT") or "", "bookOW": f.get("bookOW") or ""}
        if kind == "weekly" and not (c["from"] and c["until"] and days):
            continue
        if kind != "weekly" and not (c["start"] and c["end"]):
            continue
        last = c["until"] if kind == "weekly" else c["end"]
        if last < today.isoformat():
            continue
        if kind != "weekly" and c["start"] < today.isoformat():
            continue  # ferðin dettur út daginn eftir brottför
        out.append(c)
    print("OK Flug: %d staðfest (%d óstaðfest ekki sýnd)" % (len(out), skipped))
    return out


# ---------- Ferðir ferðaskrifstofa með beinu flugi frá Akureyri ----------
# Býr til ferdir.json: {"trips": [...], "packages": [...], "unclear": [...], "skipped": [...]}
#  - trips: leiguflug ferðaskrifstofu (eigið spjald, sama snið og kind=trip í flug.json)
#  - packages: pakkaferðir á áætlunarflugi (easyJet, Icelandair o.fl.); birtast undir dagatali þess flugs
#  - unclear: ekki birt (óljóst hvort áætlunar- eða leiguflug, eða dagsetningar vantar)
# flug.json (handskráð) er aldrei snert. Ferð sem er þegar handskráð þar er ekki tekin með.
# Uppselt er aðeins merkt þegar það stendur skýrt á síðu ferðaskrifstofunnar.
FD_EVERY_HOURS = 3          # lesararnir keyra mest á 3 klst. fresti
FD_UA = DEEP_UA
_fd_last = {}
_fd_pages = {}
# Yfirlitssíða hverrar ferðaskrifstofu: tengill línunnar þegar hún hefur fleiri en eina ferð með sama flugi.
# Verdi: „Ferðir í sölu“ (engin tilfærsla; ferðir frá Akureyri eru merktar AEY). Sían „Sérferðir frá Akureyri“ hefur enga eigin slóð.
FD_OVERVIEW = {"Aventura": "https://aventura.is/is/beintfraakureyri",
               "Verdi Travel": "https://www.verditravel.is/is/ferdir",
               "Úrval Útsýn": "https://www.uu.is/sol",
               "Kompaníferðir": "https://kompaniferdir.is/einstaklingsferdir",
               "Tripical": "https://tripical.is/",
               "Atlantis Travel": "https://www.atlantistravel.is/",
               "Heimsferðir": "https://www.heimsferdir.is/content/content.aspx?id=2837916"}

FD_MONTHS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "maí": 5, "mai": 5, "jún": 6, "jun": 6, "júl": 7, "jul": 7,
             "ágú": 8, "ág": 8, "agu": 8, "sep": 9, "okt": 10, "nóv": 11, "nov": 11, "des": 12}
FD_MW = r"(jan\w*|feb\w*|mar\w*|apr\w*|maí|mai|jún\w*|júl\w*|ág\w*|sep\w*|okt\w*|nóv\w*|des\w*)"
FD_R2 = re.compile(r"(\d{1,2})\.\s*" + FD_MW + r"\.?\s*(20\d\d)?\s*[–\-→]\s*(\d{1,2})\.\s*" + FD_MW + r"\.?\s*(20\d\d)", re.I)
FD_R1 = re.compile(r"(\d{1,2})\.?\s*[–\-]\s*(\d{1,2})\.\s*" + FD_MW + r"\.?\s*(20\d\d)", re.I)
FD_RN = re.compile(r"(\d{1,2})\.(\d{1,2})\.(20\d\d)?\s*[–\-]\s*(\d{1,2})\.(\d{1,2})\.(20\d\d)")
FD_DAYIDX = {"mán": 0, "þri": 1, "mið": 2, "fim": 3, "fös": 4, "lau": 5, "sun": 6}
# Staðir sem eru flognir um annan flugvöll (pakkaferð á áætlunarflugi þangað)
FD_VIA = {"brighton": ["london"], "liverpool": ["manchester", "london"], "coventry": ["manchester", "london"]}
FD_FLAGS = {"krak": "🇵🇱", "gdansk": "🇵🇱", "porto": "🇵🇹", "tenerife": "🇪🇸", "kanar": "🇪🇸", "alicante": "🇪🇸",
            "valencia": "🇪🇸", "amsterdam": "🇳🇱", "verona": "🇮🇹", "madonna": "🇮🇹", "edinb": "🇬🇧", "london": "🇬🇧",
            "manchester": "🇬🇧", "vilni": "🇱🇹", "zurich": "🇨🇭", "prag": "🇨🇿", "budapest": "🇭🇺", "riga": "🇱🇻"}
FD_AIRLINE = re.compile(r"\b(Enter\s?air|Smartwings|Transavia|Neos|Atlantic Airways|Titan Airways|Niceair|Edelweiss|Jet2|Sunclass)\b", re.I)


def fd_fetch(url):
    """Sækir síðu ef robots.txt leyfir og virðir Crawl-delay (minnst 1 sek. milli síðna á sama vef)."""
    if not allowed(url):
        raise RuntimeError("robots.txt bannar " + url)
    u = urlparse(url)
    rp = _robots.get("%s://%s" % (u.scheme, u.netloc))
    try:
        gap = max(1.0, float(rp.crawl_delay("AkureyriFrettir") or 1)) if rp else 1.0
    except Exception:
        gap = 1.0
    wait = _fd_last.get(u.netloc, 0) + gap - time.time()
    if wait > 0:
        time.sleep(wait)
    if url in _fd_pages:
        return _fd_pages[url]
    try:
        with OPENER.open(urllib.request.Request(url, headers=FD_UA), timeout=25) as r:
            page = r.read(3000000).decode("utf-8", "ignore")
            _fd_pages[url] = page
            return page
    finally:
        _fd_last[u.netloc] = time.time()


def fd_nocomments(s):
    return re.sub(r"(?s)<!--.*?-->", " ", s)


def fd_text(s):
    s = fd_nocomments(s)
    s = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?s)<[^>]+>", "\n", s)
    s = html.unescape(s).replace("\u00a0", " ")
    return "\n".join(l.strip() for l in s.split("\n") if l.strip())


def fd_month(w):
    w = w.lower().strip(". ")
    for k, v in FD_MONTHS.items():
        if w.startswith(k):
            return v
    return None


def fd_range(t):
    """(upphaf, endir) aðeins ef ártal er þekkt, annars None."""
    from datetime import date as _d
    t = t.replace("\u00a0", " ")
    m = FD_R2.search(t)
    if m:
        d1, m1, y1, d2, m2, y2 = m.groups()
        mo1, mo2 = fd_month(m1), fd_month(m2)
        if mo1 and mo2:
            y2 = int(y2)
            y1 = int(y1) if y1 else (y2 - 1 if mo1 > mo2 else y2)
            return _d(y1, mo1, int(d1)), _d(y2, mo2, int(d2))
    m = FD_R1.search(t)
    if m:
        d1, d2, mw, y = m.groups()
        mo = fd_month(mw)
        if mo:
            return _d(int(y), mo, int(d1)), _d(int(y), mo, int(d2))
    m = FD_RN.search(t)
    if m:
        d1, m1, y1, d2, m2, y2 = m.groups()
        y2 = int(y2)
        y1 = int(y1) if y1 else (y2 - 1 if int(m1) > int(m2) else y2)
        return _d(y1, int(m1), int(d1)), _d(y2, int(m2), int(d2))
    return None


def fd_norm(s):
    s = (s or "").lower()
    for a, b in (("ó", "o"), ("á", "a"), ("é", "e"), ("í", "i"), ("ú", "u"), ("ý", "y"), ("ö", "o"), ("ð", "d"),
                 ("þ", "th"), ("æ", "ae"), ("ń", "n"), ("ü", "u")):
        s = s.replace(a, b)
    return s.replace("gatwick", "").replace("kraka", "krakow").strip()


def fd_flag(to):
    n = fd_norm(to)
    for k, v in FD_FLAGS.items():
        if k in n:
            return v
    return ""


def fd_dmy(d):
    return "%d.%d.%d" % (d.day, d.month, d.year)


def fd_dm(d):
    return "%d.%d." % (d.day, d.month)


def fd_mentions(txt):
    t = txt.lower()
    return [n for n, k in (("easyJet", "easyjet"), ("Icelandair", "icelandair"), ("áætlunarflug", "áætlunarflug")) if k in t]


def fd_airline(txt):
    m = FD_AIRLINE.search(txt)
    if not m:
        return ""
    a = m.group(1)
    return {"enterair": "Enter Air", "enter air": "Enter Air", "smartwings": "Smartwings", "transavia": "Transavia"}.get(a.lower(), a)


def fd_span(d0, d1):
    if d0.year == d1.year and d0.month == d1.month:
        return "%d.–%d.%d.%d" % (d0.day, d1.day, d1.month, d1.year)
    if d0.year == d1.year:
        return "%s–%s" % (fd_dm(d0), fd_dmy(d1))
    return "%s–%s" % (fd_dmy(d0), fd_dmy(d1))


def fd_flies(cal, d):
    return cal["from"] <= d.isoformat() <= cal["until"] and d.weekday() in [FD_DAYIDX[x] for x in cal["days"] if x in FD_DAYIDX]


def fd_match(dest, deps, cals, ment=(), notes=None):
    """Dagatal áætlunarflugs sem passar við áfangastað og brottfarir. Allar brottfarir verða að passa,
    nema síðan nefni flugfélagið (eða „áætlunarflug“): þá mega ~10% (hátíðarfrávik) vera utan dagatals."""
    nd = fd_norm(dest)
    targets = [nd] + FD_VIA.get(nd, [])
    if not deps:
        return None, None
    cand = []
    for c in cals:
        cn = fd_norm(c.get("short") or c.get("to"))
        hit = next((t for t in targets if t and (t in cn or cn in t)), None)
        if hit:
            cand.append((c, hit, [d for d in deps if not fd_flies(c, d)]))
    # 1) dagatal þar sem ALLAR brottfarir passa
    for c, hit, miss in cand:
        if not miss:
            return c, (hit != nd and hit)
    # 2) síðan nefnir flugfélagið og aðeins örfá frávik (≤10%, minnst 10 brottfarir)
    for c, hit, miss in cand:
        if (c["operator"] in ment or "áætlunarflug" in ment) and len(miss) <= len(deps) // 10:
            if notes is not None:
                notes.append("%s → %s %s: brottför utan dagatals %s" % (dest, c["operator"], c.get("short"), ", ".join(fd_dmy(d) for d in miss)))
            return c, (hit != nd and hit)
    return None, None


def fd_nights(ns):
    ns = sorted(set(ns))
    word = "nótt" if ns[-1] % 10 == 1 and ns[-1] % 100 != 11 else "nætur"
    if len(ns) == 1:
        return "%d %s" % (ns[0], word)
    return "%s eða %d %s" % (", ".join(map(str, ns[:-1])), ns[-1], word)


# --- einstakir lesarar: skila lista af hráum ferðum {agency, to, deps:[(date, nights|None, soldout)], end, link, text, ...}
def fd_aventura(log):
    from datetime import date as _d, timedelta as _td
    base = "https://aventura.is"
    page = fd_nocomments(fd_fetch(base + "/is/beintfraakureyri"))
    m = re.search(r'\{"settings":\{"id":\d+.*?\}\}(?=\s*<)', page, re.S)
    if not m:
        raise RuntimeError("fann ekki gögn um brottfarir")
    fd = json.loads(html.unescape(m.group(0)))["form_data"]
    city = str(fd["cities_from"][0]["cities"][0]["id"])
    names = {str(d["id"]): d["name"] for lst in fd["destinations"].values() for d in lst}
    slugs = {}
    for href in re.findall(r'href="(https://aventura\.is/is/[a-z]+aey)"', page):
        slugs.setdefault(href.rsplit("/", 1)[1][:-3], href)
    out = []
    for did, deps in (fd.get("charter_dates", {}).get(city) or {}).items():
        name = names.get(did, did)
        key = fd_norm(name).replace("krakow", "kraka")
        link = slugs.get(key) or "%s/is/%saey" % (base, key)
        try:
            st = fd_text(fd_fetch(link))
        except Exception as e:
            log.append("Aventura %s: %s" % (name, e))
            st = ""
        lines = st.split("\n")
        items = []
        for ds, nights in sorted(deps.items()):
            d0 = _d.fromisoformat(ds)
            sold = False
            for i in range(len(lines)):
                r = fd_range(" ".join(lines[i:i + 2]))
                if r and r[0] == d0:
                    sold = "UPPSELT" in " ".join(lines[i:i + 3]).upper()
                    break
            n = sorted(set(nights))
            items.append((d0, n, sold))
        dynamic = len(items) > 6
        out.append({"agency": "Aventura", "to": name, "link": link, "text": st, "airline": fd_airline(st),
                    "items": items, "dynamic": dynamic,
                    "title": "%s – flug og hótel" % name})
    return out


def fd_verdi(log):
    base = "https://www.verditravel.is"
    page = fd_nocomments(fd_fetch(base + "/is/ferdir"))
    out = []
    for m in re.finditer(r'<div class="single__trip[^"]*airport-aey[^"]*"(.*?)(?=<div class="single__trip|$)', page, re.S):
        block = m.group(1)
        a = re.search(r'href="(/is/ferdir/[^"]+)"[^>]*>([^<]+)<', block)
        if not a:
            continue
        link, title = urllib.parse.urljoin(base, a.group(1)), html.unescape(a.group(2)).strip()
        lt = fd_text(block)
        price = re.search(r"Verð frá\s*\n?\s*([\d.]+)\s*kr", lt)
        try:
            st = fd_text(fd_fetch(link))
        except Exception as e:
            log.append("Verdi %s: %s" % (title, e))
            continue
        head = "\n".join(st.split("\n")[:60])
        # uppselt: merki á listanum eða rétt við fyrirsögn ferðasíðunnar
        sold = bool(re.search(r"^Uppselt$", lt, re.M)) or bool(re.search(re.escape(title) + r"\s*\nUppselt\b", head))
        out.append({"agency": "Verdi Travel", "title": title, "link": link, "text": st, "list": lt,
                    "soldout": sold, "price": price.group(1) if price else ""})
    return out


HF_API = "https://kerfi.heimsferdir.cloud/api/departures/AEY"   # síða Heimsferða „Frá Akureyri“ sækir ferðirnar héðan (JSON)


def fd_heimsferdir(log):
    """Heimsferðir (2027-01-02): {"offers": [...]} – col_a áfangastaður, col_d tengill (startDate/endDate), kind tegund,
    price eða solar.adults.per = verð á mann. 60+ ferðir eru sama flug og venjulegu ferðirnar – sleppt.
    Ein lína á (áfangastað, dagana): lægsta verðið („frá“), merkt „bara flug“ (kind flight) eða „pakkaferð“."""
    from datetime import date as _d
    data = json.loads(fd_fetch(HF_API))
    best = {}
    for o in data.get("offers") or []:
        if not isinstance(o, dict) or re.search(r"60\s*\+", o.get("kind") or ""):
            continue
        link = o.get("col_d") or ""
        q = urllib.parse.parse_qs(urlparse(link).query)
        try:
            d0 = _d.fromisoformat((o.get("depart_date") or q.get("startDate", [""])[0])[:10])
            d1 = _d.fromisoformat(q["endDate"][0][:10])
        except Exception:
            log.append("Heimsferðir: dagsetningar vantar (%s)" % (o.get("col_a") or "?"))
            continue
        to = re.sub(r"(?i)\s*[-–]\s*flogi[ðd] fr[áa] akureyri.*$", "", (o.get("col_a") or "").strip())
        price = o.get("price") or ((o.get("solar") or {}).get("adults") or {}).get("per")
        try:
            price = int(round(float(price)))
        except (TypeError, ValueError):
            price = None
        basis = "bara flug" if (o.get("kind") or "").lower() == "flight" else "pakkaferð"
        k = (fd_norm(to), d0, d1)
        r = {"agency": "Heimsferðir", "title": to, "to": to, "link": link, "start": d0, "end": d1, "text": "", "soldout": False,
             "price": price, "basis": basis, "nights": o.get("col_e") or ""}
        if k not in best or (price is not None and (best[k]["price"] is None or price < best[k]["price"])):
            best[k] = r
    return list(best.values())


def fd_transatlantic(log):
    """Transatlantic (2027-01-02): sérferðir merktar „beint flug frá Akureyri“ með skýrum dögum (ártal). Ferðir án dagsetninga
    fara ekki inn. Verð á mann í tvíbýli af síðu ferðarinnar. robots: Crawl-delay 5 (fd_fetch virðir það)."""
    from datetime import date as _d
    base = "https://www.transatlantic.is"
    page = fd_nocomments(fd_fetch(base + "/is/serferdir"))
    out = []
    for m in re.finditer(r'<div class="item ([\w-]+)\s*">(.*?)(?=<div class="item [\w-]+\s*">|$)', page, re.S):
        blk = m.group(2)
        a = re.search(r'href="(/is/serferdir/[^"]+)"', blk)
        h2 = re.search(r"<h2>(.*?)</h2>", blk, re.S)
        if not a or not h2:
            continue
        title = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", h2.group(1)))).strip()
        txt = fd_text(blk)
        if not re.search(r"(?i)beint\s+flug\s+fr[áa]\s+akureyri", title + " " + txt):
            continue
        rg = fd_range(title) or fd_range(txt)
        if not rg:
            ban = " ".join(re.findall(r"<p>([^<]*)</p>", (re.search(r'class="banner"(.*?)</div>\s*</div>', blk, re.S) or [None, ""])[1] if re.search(r'class="banner"', blk) else ""))
            yr = re.search(r"\b(20\d\d)\b", title)
            rg = fd_range("%s %s" % (ban, yr.group(1))) if yr and ban else None
        if not rg:
            log.append("Transatlantic · %s: engar dagsetningar – ekki birt" % title)
            continue
        d0, d1 = rg
        if d1 < datetime.now().date():
            continue
        to = re.search(r"(?i)\btil\s+([A-ZÁÐÉÍÓÚÝÞÆÖ][\w-]+)", title)
        if to:
            to = to.group(1)
        else:
            segs = [x.strip() for x in title.split("|")]
            segs = [re.sub(r"(?i)aðventuferð|beint flug fr[áa] akureyri|\b20\d\d\b", "", x).strip(" -") for x in segs]
            to = next((x for x in segs if x), title)
        link = urllib.parse.urljoin(base, a.group(1))
        price = ""
        try:
            st = fd_text(fd_fetch(link))
            pm = re.search(r"(?i)ver[ðd][^\n]{0,40}(?:2ja|tveggja)\s*manna[^\n:]*:?\s*([\d.]{5,})", st)
            if pm:
                price = "%s kr. á mann í tvíbýli" % pm.group(1)
        except Exception as e:
            log.append("Transatlantic · %s: síða ferðar (%s)" % (title, e))
        out.append({"agency": "Transatlantic", "title": title, "to": to, "link": link, "start": d0, "end": d1, "text": "",
                    "soldout": bool(re.search(r"(?i)\buppselt\b", txt)), "price": price, "basis": "pakkaferð"})
    return out


def fd_uu(log):
    from datetime import date as _d
    base = "https://www.uu.is"
    page = fd_nocomments(fd_fetch(base + "/sol"))
    out = []
    for m in re.finditer(r"<article[^>]*>(.*?)</article>", page, re.S):
        art = m.group(1)
        a = re.search(r"href='([^']+)'", art) or re.search(r'href="([^"]+)"', art)
        if not a:
            continue
        href = html.unescape(a.group(1))
        q = urllib.parse.parse_qs(urlparse(href).query)
        at = fd_text(art)
        if q.get("originID", [""])[0] != "181103" and "AKUREYRI" not in at.upper():
            continue
        try:
            d0, d1 = _d.fromisoformat(q["startDate"][0]), _d.fromisoformat(q["endDate"][0])
        except Exception:
            log.append("Úrval Útsýn: ártal vantar (%s)" % at[:40])
            continue
        nm = re.search(r'data-alt="([^"]+)"', art)
        title = html.unescape(nm.group(1)) if nm else at.split("\n")[0]
        price = re.search(r"([\d.]+)\s*ISK", at)
        out.append({"agency": "Úrval Útsýn", "title": title, "to": title.split("-")[-1].strip().title(),
                    "link": href, "start": d0, "end": d1, "text": at, "soldout": bool(re.search(r"\buppselt\b", at, re.I)),
                    "price": price.group(1) if price else ""})
    return out


def fd_kompani(log):
    base = "https://kompaniferdir.is"
    page = fd_nocomments(fd_fetch(base + "/einstaklingsferdir"))
    out = []
    for href in sorted(set(re.findall(r'href="(/einstaklingsferdir/[^"#?]+)"', page))):
        url = urllib.parse.urljoin(base, href)
        try:
            st = fd_text(fd_fetch(url))
        except Exception as e:
            log.append("Kompaníferðir %s: %s" % (url, e))
            continue
        frm = re.search(r"Flug frá\s*\n\s*([A-Z]{3})", st)
        sel = st.split("Veldu brottför", 1)[1][:400] if "Veldu brottför" in st else ""
        dest = re.search(r"Flug til ([A-ZÁÉÍÓÚÞÆÖ][\wáéíóúýþæöð]+) frá Akureyri", st) or \
            re.search(r"til ([A-ZÁÉÍÓÚÞÆÖ][\wáéíóúýþæöð]+)", st)
        to = dest.group(1) if dest else st.split("\n")[0].split("|")[0].strip()
        out.append({"agency": "Kompaníferðir", "title": st.split("\n")[0].split("|")[0].strip(), "to": to, "link": url,
                    "from": frm.group(1) if frm else "", "range": fd_range(st), "text": st,
                    "soldout": bool(re.search(r"\buppselt\b", sel, re.I)), "airline": fd_airline(st)})
    return out


def fd_tripical(log):
    sm = fd_fetch("https://tripical.is/product-sitemap.xml")
    out = []
    for u in re.findall(r"<loc>([^<]+)</loc>", sm):
        if "akureyri" not in u.lower():
            continue
        page = fd_fetch(u)
        st = fd_text(page)
        if not re.search(r"flug\s+frá\s+akureyri|akureyri\s*[-–]\s*\w+\s+kl\.", st, re.I):
            continue
        hotels = re.findall(r"^.+\*{3,5}.*$", st, re.M)
        sold_h = [h for h in hotels if "UPPSELT" in h.upper()]
        oos = 'class="stock out-of-stock"' in page
        title = st.split("\n")[0].split(" - Tripical")[0]
        to = re.search(r"til ([A-ZÁÉÍÓÚÞÆÖ][\wáéíóúýþæöðńą]+)", title)
        out.append({"agency": "Tripical", "title": title, "to": to.group(1) if to else title, "link": u,
                    "range": fd_range(st), "text": st, "airline": fd_airline(st),
                    "soldout": oos or (bool(hotels) and len(sold_h) == len(hotels))})
    return out


def fd_atlantis(log):
    base = "https://www.atlantistravel.is"
    page = fd_nocomments(fd_fetch(base + "/"))
    out = []
    for href, label in set(re.findall(r'href="(/[^"#?]+)"[^>]*>\s*([^<]*Akureyri[^<]*)<', page)):
        url = urllib.parse.urljoin(base, href)
        st = fd_text(fd_fetch(url))
        to = re.sub(r"(?i)\s*frá akureyri.*", "", html.unescape(label)).strip()
        out.append({"agency": "Atlantis Travel", "title": html.unescape(label).strip(), "to": to, "link": url,
                    "range": fd_range(st), "text": st, "airline": fd_airline(st),
                    "soldout": bool(re.search(r"^\s*uppselt\s*$", st, re.I | re.M))})
    return out


FD_READERS = [("Aventura", fd_aventura), ("Verdi Travel", fd_verdi), ("Heimsferðir", fd_heimsferdir),
              ("Úrval Útsýn", fd_uu), ("Kompaníferðir", fd_kompani), ("Tripical", fd_tripical), ("Atlantis Travel", fd_atlantis),
              ("Transatlantic", fd_transatlantic)]
FD_OVERVIEW.setdefault("Transatlantic", "https://www.transatlantic.is/is/serferdir")
# „Bóka hjá …“ (þágufall) þegar tvær ferðaskrifstofur selja sama flug (eitt spjald, einn takki á hvora)
FD_DAT = {"Heimsferðir": "Heimsferðum", "Kompaníferðir": "Kompaníferðum"}


def fd_kr(n):
    try:
        return "{:,}".format(int(n)).replace(",", ".") + " kr."
    except (TypeError, ValueError):
        return str(n or "")


# „Tenerife Frá Akureryi“ (Úrval Útsýn, 2026-12-18): „Frá Akureyri“ (líka innsláttarvillur, t.d. Akureryi) er ekki hluti áfangastaðar
FD_FROM_AK = re.compile(r"(?i)\s*[-–,]?\s*fr[áa]\s+akur\w*\s*$")


def fd_clean_to(to):
    return FD_FROM_AK.sub("", to or "").strip() or (to or "")


IFV_URL = "https://www.innanlandsflugvellir.is/akureyrarflugvollur"
IFV_IGNORE = {"glasgow"}   # Hermann 2027-01-02: Glasgow í skoðun – sleppt í bili
IFV_ALIAS = {"madonna": "verona"}   # skíðaferð Kompaníferða til Madonna er flogin til Veróna (spjaldið heitir Veróna)


def fd_weekly_check(prev, flights, trips, packages):
    """Einu sinni í viku: „Bein flug frá Akureyri“ á innanlandsflugvellir.is borið saman við Flug-flipann. Bætir ENGU við –
    aðeins „VANTAR Á FLUG-FLIPA“ í log + GITHUB_STEP_SUMMARY og ferdir.json „vikuleg“."""
    import os
    try:
        if (datetime.now(timezone.utc) - datetime.fromisoformat(prev.get("checked", ""))).days < 7:
            return prev
    except Exception:
        pass
    try:
        t = fd_text(fd_fetch(IFV_URL))
    except Exception as e:
        print("X  Vikuleg athugun flugs: %s" % e)
        return prev
    seg = t.split("Bein flug frá Akureyri", 1)[-1].split("Reykjavíkurflugvöllur", 1)[0]
    lines = [l.strip() for l in seg.split("\n") if l.strip() and l.strip() not in ("Flugfélag", "Tímabil")]
    ours = " ".join(fd_norm(x) for x in [f.get("to", "") + " " + f.get("short", "") for f in flights if isinstance(f, dict)]
                    + [t.get("to", "") for t in trips] + [p.get("dest", "") + " " + p.get("to", "") for p in packages])
    ours = ours.replace("zürich", "zurich")
    missing, listed = [], []
    for i in range(0, len(lines) - 1, 2):
        airline, period = lines[i].strip(), lines[i + 1].strip()
        dest = re.split(r",", period)[0].strip()
        key = fd_norm(dest.split()[0]) if dest else ""
        if not key:
            continue
        listed.append("%s: %s" % (airline, period))
        if key in IFV_IGNORE:
            continue
        if key.replace("ü", "u") not in ours and IFV_ALIAS.get(key, "-") not in ours:
            missing.append("%s – %s" % (airline, period))
    for m in missing:
        msg = "VANTAR Á FLUG-FLIPA (innanlandsflugvellir.is): %s" % m
        print(msg)
        try:
            if os.environ.get("GITHUB_STEP_SUMMARY"):
                with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
                    f.write("- " + msg + "\n")
        except Exception:
            pass
    print("OK Vikuleg athugun flugs: %d á lista innanlandsflugvalla, %d vantar hjá okkur" % (len(listed), len(missing)))
    return {"checked": datetime.now(timezone.utc).isoformat(timespec="seconds"), "listed": listed, "missing": missing}


def collect_ferdir(today, force=False):
    import os
    from datetime import timedelta as _td
    old = _load("ferdir.json", {}) or {}
    try:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(old.get("updated", ""))).total_seconds() / 3600
    except Exception:
        age = 999
    if not force and age < FD_EVERY_HOURS:
        print("OK Ferðir: nýlega uppfært (%.1f klst.), sleppi" % age)
        return
    flights = (_load("flug.json", []) or []) + (_load("flug_nytt.json", []) or [])
    cals = [f for f in flights if isinstance(f, dict) and f.get("kind") == "weekly" and f.get("confirmed") is True
            and f.get("from") and f.get("until") and f.get("days")]
    hand = {(fd_norm(f.get("to")), f.get("start")) for f in flights if isinstance(f, dict) and f.get("kind") == "trip"}
    trips, packages, unclear, skipped, notes, status = [], [], [], [], [], {}
    seen = set()

    seen_link = set()

    def booking(r, price, sold):
        """Bókunartakki: {agency, name (þgf.), link, basis, price, soldout}. basis = „bara flug“/„pakkaferð“ ef þekkt."""
        return {"agency": r["agency"], "name": FD_DAT.get(r["agency"], r["agency"]), "link": r["link"], "basis": r.get("basis") or "",
                "price": r.get("book_price") or "", "soldout": bool(sold)}

    def add_trip(r, to, d0, d1, sold, airline="", note="", price="", days=None):
        to = fd_clean_to(to)
        last = d1 if days else d0     # röð vikulegra fluga: helst inni fram að síðasta flugi
        if last < today:
            return
        if (fd_norm(to), d0.isoformat()) in hand:
            skipped.append("%s · %s %s: er þegar handskráð í flug.json" % (r["agency"], to, fd_dmy(d0)))
            return
        k = (fd_norm(to), d0.isoformat())
        kl = (r["link"], d0.isoformat(), d1.isoformat())  # sama slóð + sömu dagar = sama ferð (þótt heitið sé ólíkt)
        if k in seen and kl not in seen_link:
            same = next((t for t in trips if fd_norm(t["to"]) == k[0] and t["start"] == k[1] and t["end"] == d1.isoformat()
                         and r["agency"] not in [b["agency"] for b in t.get("book", [])] and not days and not t.get("days")), None)
            if same:
                same["book"].append(booking(r, price, sold))
                same["book"].sort(key=lambda b: fd_norm(b["agency"]))
                same["agency"] = " og ".join(b["agency"] for b in same["book"])
                same["operator"] = same["agency"]
                same["soldout"] = all(b["soldout"] for b in same["book"])
                # eitt verð/einn tengill ætti ekki við um báða: spjaldið sýnir takka hvors; forsíðulínan vísar á Flug-flipann
                same["price"], same["link"], same["linkText"] = "", "https://hjartaakureyrar.is/flug.html", "Sjá á Flug-flipanum ›"
                seen_link.add(kl)
                return
        if k in seen or kl in seen_link:
            return
        seen.add(k)
        seen_link.add(kl)
        t = {"kind": "trip", "to": to, "short": to, "operator": ("%s (%s)" % (airline, r["agency"])) if airline else r["agency"],
             "agency": r["agency"], "start": d0.isoformat(), "end": d1.isoformat(), "times": "", "price": price,
             "note": note, "flag": fd_flag(to), "link": r["link"], "linkText": "Skoða hjá %s ›" % FD_DAT.get(r["agency"], r["agency"]),
             "confirmed": True, "soldout": bool(sold), "source": "auto", "book": [booking(r, price, sold)]}
        if days:
            t["days"] = days
            t["last"] = d1.isoformat()
        trips.append(t)

    def add_pkg(cal, via, r, title, dates_txt, last, sold, first, dest=None):
        if last < today:
            return
        if via:
            dates_txt = "Flogið til %s · %s" % (cal.get("short") or cal["to"], dates_txt)
        packages.append({"operator": cal["operator"], "to": cal.get("short") or cal["to"], "agency": r["agency"],
                         "title": title, "dest": dest or r.get("to") or title, "dates": dates_txt,
                         "first": first.isoformat(), "last": last.isoformat(), "link": r["link"], "soldout": bool(sold)})

    def one(r, to, d0, d1, sold, airline="", note="", price="", days=None, title=None):
        """Ein ferð með upphafs- og lokadegi: pakkaferð ef hún passar við áætlunarflug, annars eigið spjald."""
        ment = fd_mentions(r.get("text", ""))
        to = fd_clean_to(to)
        cal, via = fd_match(to, [d0], cals, ment, notes)
        if cal:
            nm = re.sub(r"(?i)\s*frá akureyri\s*$", "", title or r.get("title") or to)
            add_pkg(cal, via, r, nm, fd_span(d0, d1), d0, sold, d0, to)
        elif ment:
            unclear.append("%s · %s %s: nefnir %s en passar ekki við dagatal" % (r["agency"], to, fd_dmy(d0), "/".join(ment)))
        else:
            add_trip(r, to, d0, d1, sold, airline, note, price, days)

    for agency, fn in FD_READERS:
        log = []
        try:
            raw = fn(log)
            status[agency] = "ok" if raw else "tómt"
            if not raw:
                msg = "VIÐVÖRUN Ferðir %s: lesarinn skilaði engum ferðum (tómt)" % agency
                print(msg)
                try:
                    if os.environ.get("GITHUB_STEP_SUMMARY"):
                        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
                            f.write("- " + msg + "\n")
                except Exception:
                    pass
        except Exception as e:
            print("X  Ferðir %s: %s – held síðustu þekktu ferðum" % (agency, e))
            status[agency] = "villa"
            for t in old.get("trips", []):
                if t.get("agency") == agency and (t.get("last") or t.get("start", "")) >= today.isoformat():
                    trips.append(t)
            for p in old.get("packages", []):
                if p.get("agency") == agency and p.get("last", "") >= today.isoformat():
                    packages.append(p)
            continue
        notes.extend(log)
        for r in raw:
            try:
                if agency == "Aventura":
                    live = [it for it in r["items"] if it[0] >= today]
                    if not live:
                        continue
                    ment = fd_mentions(r["text"])
                    cal, via = fd_match(r["to"], [it[0] for it in live], cals, ment, notes)
                    if cal:
                        open_ = [it for it in live if not it[2]] or live
                        if r["dynamic"]:
                            txt = "Allir flugdagar %s – %s" % (fd_dmy(live[0][0]), fd_dmy(live[-1][0]))
                        else:
                            ds = [it[0] for it in open_]
                            dl = ", ".join(fd_dm(d) for d in ds[:-1]) + (" og " if len(ds) > 1 else "") + fd_dmy(ds[-1])
                            txt = "Brottfarir %s · %s" % (dl, fd_nights([n for it in open_ for n in it[1]]))
                        add_pkg(cal, via, r, r["title"], txt, live[-1][0], all(it[2] for it in live), live[0][0])
                    elif ment:
                        unclear.append("Aventura · %s: síðan nefnir %s en dagsetningar passa ekki við dagatal" % (r["to"], "/".join(ment)))
                    else:
                        for d0, ns, sold in live:
                            if len(ns) != 1:
                                unclear.append("Aventura · %s %s: margar lengdir en ekkert dagatal passar" % (r["to"], fd_dmy(d0)))
                                continue
                            add_trip(r, r["to"], d0, d0 + _td(days=ns[0]), sold, r["airline"])
                elif agency == "Verdi Travel":
                    rg = fd_range(r["text"]) or fd_range(r["list"])
                    to = re.sub(r"(?i)^stök flugsæti\s*-\s*|akureyri\s*-\s*|\s*frá akureyri|\s*vetur\s*\d+", "", r["title"]).strip(" -")
                    to = re.split(r"\s+[-–]\s+", to)[0].strip()
                    if not rg:
                        unclear.append("Verdi Travel · %s: engar dagsetningar á síðunni" % r["title"])
                        continue
                    d0, d1 = rg
                    ment = fd_mentions(r["text"])
                    weekly = re.search(r"vikulega á (\w+)dögum", r["text"], re.I)
                    price = ("Stök sæti frá %s kr. aðra leið (með tösku og sköttum)" % r["price"]) if r["price"] and "flugsæti" in r["title"].lower() \
                        else (("Verð frá %s kr." % r["price"]) if r["price"] else "")
                    if weekly and not ment:
                        dayk = weekly.group(1).lower()[:3]
                        dayk = {"lau": "lau", "sun": "sun", "mán": "mán", "þri": "þri", "mið": "mið", "fim": "fim", "fös": "fös"}.get(dayk, "")
                        # einstök uppseld flug í röðinni: „<dagur>. <mán>“ og næsta lína „Uppselt“
                        lines = r["text"].split("\n")
                        sold_days = []
                        for i, l in enumerate(lines[:-1]):
                            mm = re.match(r"^(\d{1,2})\.\s*" + FD_MW + r"\.?$", l, re.I)
                            if mm and re.match(r"(?i)^uppselt", lines[i + 1]):
                                sold_days.append("%s. %s" % (mm.group(1), mm.group(2)))
                        note = "Vikulega á %sdögum" % weekly.group(1).lower()
                        if sold_days:
                            note += " · uppselt: " + ", ".join(sorted(set(sold_days)))
                        add_trip(r, to, d0, d1, r["soldout"], fd_airline(r["text"]), note, price, [dayk] if dayk else None)
                    else:
                        one(r, to, d0, d1, r["soldout"], fd_airline(r["text"]), "", price, title=r["title"])
                elif agency == "Úrval Útsýn":
                    r["basis"], r["book_price"] = "pakkaferð", ("frá %s kr. á mann" % r["price"]) if r["price"] else ""
                    one(r, r["to"], r["start"], r["end"], r["soldout"], "", "",
                        ("Verð á mann frá %s kr." % r["price"]) if r["price"] else "", title=r["title"].title())
                elif agency == "Heimsferðir":
                    pr = fd_kr(r["price"]) if r["price"] else ""
                    r["book_price"] = ("frá %s%s" % (pr, " á mann" if r["basis"] == "pakkaferð" else "")) if pr else ""
                    txt = ("Pakkaferð · frá %s á mann" % pr) if r["basis"] == "pakkaferð" else ("Bara flug · frá %s" % pr)
                    one(r, r["to"], r["start"], r["end"], False, "", "", txt if pr else "", title=r["title"])
                elif agency == "Transatlantic":
                    r["book_price"] = r["price"]
                    one(r, r["to"], r["start"], r["end"], r["soldout"], "", "", ("Pakkaferð · %s" % r["price"]) if r["price"] else "Pakkaferð", title=r["title"])
                else:  # Kompaníferðir, Tripical, Atlantis
                    if r.get("from") and r["from"] != "AEY":
                        continue
                    if not r["range"]:
                        unclear.append("%s · %s: ártal vantar" % (agency, r["title"]))
                        continue
                    d0, d1 = r["range"]
                    one(r, r["to"], d0, d1, r["soldout"], r.get("airline", ""), note=r["title"], title=r["title"])
            except Exception as e:
                notes.append("%s · %s: villa við flokkun (%s)" % (agency, r.get("title") or r.get("to"), e))

    trips.sort(key=lambda t: (t["soldout"], t["start"]))
    packages.sort(key=lambda p: (p["operator"], p["soldout"], p["first"]))

    # Ein lína á hverja ferðaskrifstofu og flug: „Aventura · London, Brighton, Manchester ›“
    groups = []
    # röð áfangastaða: eftir röð dagatalsins (London, Manchester); staður flogin um flugvöll kemur beint á eftir honum
    corder = [fd_norm(c.get("short") or c.get("to")) for c in cals]
    def dkey(p):
        hub = fd_norm(p["to"])
        return (corder.index(hub) if hub in corder else 99, fd_norm(p["dest"]) != hub, p["first"])
    for p in sorted(packages, key=lambda p: (p["operator"], dkey(p))):
        g = next((g for g in groups if g["operator"] == p["operator"] and g["agency"] == p["agency"]), None)
        if g is None:
            g = {"operator": p["operator"], "agency": p["agency"], "dests": [], "_links": [], "_sold": [], "last": p["last"]}
            groups.append(g)
        if p["dest"] not in g["dests"]:
            g["dests"].append(p["dest"])
        if p["link"] not in g["_links"]:
            g["_links"].append(p["link"])
        g["_sold"].append(p["soldout"])
        g["last"] = max(g["last"], p["last"])
    for g in groups:
        links = g.pop("_links")
        g["soldout"] = all(g.pop("_sold"))
        if len(links) == 1:
            g["link"], g["linkOk"] = links[0], True
            continue
        ov = FD_OVERVIEW.get(g["agency"], "")
        ok = False
        if ov:
            try:
                page = fd_nocomments(fd_fetch(ov.split("#")[0]))
                ok = all((urlparse(l).path or l) in page for l in links)
            except Exception as e:
                notes.append("%s: gat ekki sótt yfirlitssíðu (%s)" % (g["agency"], e))
        if ok:
            g["link"], g["linkOk"] = ov, True
        else:
            g["link"], g["linkOk"] = links[0], False
            notes.append("SLÓÐ ÓLJÓS: %s · %s (%s) – yfirlitssíðan %s sýnir ekki allar ferðirnar; tengill fer á fyrstu ferðina" % (
                g["agency"], ", ".join(g["dests"]), g["operator"], ov or "(engin)"))
    groups.sort(key=lambda g: (g["operator"], g["soldout"], g["agency"]))
    data = {"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "trips": trips, "groups": groups, "packages": packages,
            "unclear": unclear, "skipped": skipped, "notes": notes, "status": status}
    data["vikuleg"] = fd_weekly_check(old.get("vikuleg") or {}, flights, trips, packages)
    with open("ferdir.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print("OK Ferðir: %d spjöld, %d pakkaferðir í %d línum, %d óljóst (%s)" % (
        len(trips), len(packages), len(groups), len(unclear), ", ".join("%s %s" % kv for kv in status.items())))


# ---------- Stöðutöflur ----------
# Hver tafla: {sport, gender, comp, link, rows:[{n, t, p, w, d, l, g, pts, me}]}  (p=leikir, w=unnir, d=jafntefli, l=töp, g="mörk fyrir-gegn")
def srow(n, team, p, w, d, l, g, pts):
    def num(x):
        try:
            return int(str(x).strip())
        except ValueError:
            return 0
    return {"n": n, "t": team, "p": num(p), "w": num(w), "d": num(d), "l": num(l), "g": g or "", "pts": num(pts),
            "me": team in SPORT_TEAMS}


def has_mine(rows):
    return any(r["me"] for r in rows)


def stand_hsi(today):
    out = []
    for tid, gender in HSI_TOURNAMENTS:
        try:
            data = fetch_json("https://www.hsi.is/api/hsi/tournaments/%d/standings" % tid).get("data", {})
            teams = (data.get("STANDINGS") or {}).get("TEAM") or []
            if data.get("Stodutafla_Display") not in ("1", 1, None) or not teams:
                continue
            rows = [srow(i + 1, t.get("TEAM_SHORT_NAME", "").strip(), t.get("MATCHES"), t.get("HOME"), t.get("TIE"),
                         t.get("LOSE"), "%s-%s" % (t.get("GOALS", 0), t.get("GOALS_RECIEVED", 0)), t.get("POINTS"))
                    for i, t in enumerate(teams)]
            if not has_mine(rows):
                continue
            try:
                comp = (fetch_json("https://www.hsi.is/api/hsi/tournaments/%d/matches" % tid).get("data") or [{}])[0].get("TournamentName") or "Handbolti"
            except Exception:
                comp = "Handbolti"
            out.append({"sport": "Handbolti", "gender": gender, "comp": comp.strip(),
                        "link": "https://www.hsi.is/tournament/%d" % tid, "rows": rows})
        except Exception as e:
            print("X  Tafla HSÍ %d: tókst ekki (%s)" % (tid, e))
    return out


def ihi_table(page):
    """Reiknar töflu úr leikjum deildarkeppninnar: 3 stig fyrir sigur, 2/1 eftir framlengingu (fleiri en 3 lotur)."""
    text = re.sub(r"(?is)<(script|style).*?</\1>", " ", page)
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    text = re.sub(r"\s+", " ", text)
    marks = list(IHI_ROW.finditer(text))
    t = {}
    for i, mk in enumerate(marks):
        seg = text[mk.end(): marks[i + 1].start() if i + 1 < len(marks) else mk.end() + 300]
        if "completed" not in seg.lower() or "Round Robin" not in seg:
            continue
        tm = IHI_TEAMS.search(seg)
        if not tm:
            continue
        sc = IHI_SCORE.search(seg[tm.end():])
        if not sc:
            continue
        a, b = int(sc.group(1)), int(sc.group(2))
        paren = re.search(r"\(([^)]*)\)", seg[tm.end():])
        periods = len(re.findall(r"\d+\s*-\s*\d+", paren.group(1))) if paren else 3
        ot = periods > 3
        h, g = IHI_NAMES.get(tm.group(1), tm.group(1)), IHI_NAMES.get(tm.group(2), tm.group(2))
        for name in (h, g):
            t.setdefault(name, {"p": 0, "w": 0, "l": 0, "gf": 0, "ga": 0, "pts": 0})
        for name, f, ag, win in ((h, a, b, a > b), (g, b, a, b > a)):
            r = t[name]
            r["p"] += 1
            r["gf"] += f
            r["ga"] += ag
            if win:
                r["w"] += 1
                r["pts"] += 2 if ot else 3
            else:
                r["l"] += 1
                r["pts"] += 1 if ot else 0
    order = sorted(t.items(), key=lambda kv: (-kv[1]["pts"], -(kv[1]["gf"] - kv[1]["ga"]), -kv[1]["gf"], kv[0]))
    return [srow(i + 1, n, r["p"], r["w"], 0, r["l"], "%d-%d" % (r["gf"], r["ga"]), r["pts"]) for i, (n, r) in enumerate(order)]


# Stöðutöflur ÍHÍ á ishokki.is (2026-12-17): stats.iihf.com lokar á okkur (robots.txt → 403), en ishokki.is (rekinn af ÍHÍ,
# robots leyfir allt) birtir opinberu töfluna sem HTML (ihistats-standings__table). Dálkar: L S SF TF T Mörk +/- Stig.
ISHOKKI_STAND = {"Karlar": "https://ishokki.is/toppdeild-karla/stadan-i-deildinni/",
                 "Konur": "https://ishokki.is/toppdeild-kvenna/stadan-i-toppdeild-kvenna/"}


def ishokki_table(page):
    """Les stöðutöflu ishokki.is. Sigrar = S + SF, töp = TF + T (eins og IIHF-taflan áður); stigin eins og ÍHÍ gefur þau."""
    m = re.search(r"(?is)<table[^>]*ihistats-standings__table.*?</table>", page)
    if not m:
        return []
    rows = []
    for tr in re.findall(r"(?is)<tr\b.*?</tr>", m.group(0)):
        code = re.search(r"(?is)ihistats-standings__code[^>]*>([^<]*)<", tr)
        name = re.search(r"(?is)ihistats-standings__name[^>]*>([^<]*)<", tr)
        if not code and not name:
            continue
        team = html.unescape((code or name).group(1)).strip()
        team = IHI_NAMES.get(team, team)
        nums = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip()
                for c in re.findall(r"(?is)<td[^>]*ihistats-standings__num[^>]*>(.*?)</td>", tr)]
        if len(nums) < 8:
            continue
        p, s, sf, tf, t, mork, _, pts = nums[:8]
        try:
            w, l = int(s) + int(sf), int(tf) + int(t)
        except ValueError:
            continue
        rows.append(srow(len(rows) + 1, team, p, w, 0, l, mork.replace(":", "-"), pts))
    return rows


def stand_ihi(today):
    out = []
    for tid, gender, comp in IHI_TOURNAMENTS:
        url = ISHOKKI_STAND[gender]
        try:
            rows = ishokki_table(fetch_page(url))
            if rows and has_mine(rows):
                out.append({"sport": "Íshokkí", "gender": gender, "comp": comp, "link": url, "rows": rows})
                continue
            print("X  Tafla íshokkí %s (ishokki.is): engin tafla" % gender)
        except Exception as e:
            print("X  Tafla íshokkí %s (ishokki.is): tókst ekki (%s)" % (gender, e))
        url = "https://stats.iihf.com/ihi/%d/index.html" % tid  # varaleið ef IIHF opnar aftur
        try:
            rows = ihi_table(fetch_page(url))
            if rows and has_mine(rows):
                out.append({"sport": "Íshokkí", "gender": gender, "comp": comp, "link": url, "rows": rows})
        except Exception as e:
            print("X  Tafla íshokkí %d: tókst ekki (%s)" % (tid, e))
    return out


def bli_table(page):
    rows = []
    parts = page.split('id="TeamName"')[1:]
    for part in parts:
        m = re.match(r">([^<]*)", part)
        if not m:
            continue
        name = html.unescape(m.group(1)).strip()
        body = re.sub(r"(?is)<(script|style).*?</\1>", " ", part[m.end(): m.end() + 12000])
        body = body.split("TeamName")[0]
        toks = html.unescape(re.sub(r"<[^>]+>", " ", body)).split()
        nums = []
        for tk in toks:
            if re.fullmatch(r"\d+", tk):
                nums.append(int(tk))
            else:
                break
        if len(nums) < 6:
            continue
        pts, played, won, lost, sw, sl = nums[:6]
        rows.append(srow(len(rows) + 1, name, played, won, 0, lost, "%d-%d" % (sw, sl), pts))
    return rows


def stand_bli(today):
    out = []
    for cid, gender, comp, pid in BLI_COMPETITIONS:
        if not pid:
            continue
        url = BLI_BASE + "CompetitionStandings.aspx?ID=%d&PID=%d" % (cid, pid)
        try:
            rows = bli_table(fetch_page(url))
            if rows and has_mine(rows):
                out.append({"sport": "Blak", "gender": gender, "comp": comp, "link": url, "rows": rows})
        except Exception as e:
            print("X  Tafla blak %s: tókst ekki (%s)" % (comp, e))
        time.sleep(0.3)
    return out


# Heitin hér eru aðeins varaleið: töflurnar fá sama heiti og leikirnir úr gögnum KKÍ (kki_name), t.d. „Bæjarins Beztu deild karla“
KKI_STAND = {190: ("Karlar", "Bónus deild karla"), 189: ("Konur", "Bónus deild kvenna"),
             191: ("Karlar", "1. deild karla"), 231: ("Konur", "1. deild kvenna")}


def kki_unesc(raw):
    s = re.sub(r"\\[nrt]", " ", raw)
    return re.sub(r"\\(.)", r"\1", s)


def kki_stand_url(**kw):
    base = "https://widgets.baskethotel.com/widget-service/show?&api=%s&lang=is&nnav=1&nav_object=0&hide_full_birth_date=0&flash=0" % KKI_API
    return base + "".join("&request[0][%s]=%s" % (k.replace("__", "]["), urllib.parse.quote(str(v), safe="")) for k, v in kw.items())


def kki_table(raw):
    s = kki_unesc(raw)
    rows = []
    for tr in re.split(r"<tr class=\"row\d\"", s)[1:]:
        tc = re.search(r"team_name[^\"]*\">(.*?)</td>", tr, re.S)  # reiturinn getur innihaldið <img> á undan nafninu
        name = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", tc.group(1))).strip() if tc else ""
        m = re.search(r"(.+)", name) if name else None
        w = re.search(r"(\d+)<span></span>/<span></span>(\d+)</td>\s*<td>(\d+)</td>", tr)
        if not m or not w:
            continue
        im = re.search(r'<img[^>]*src="(https?://[^"]+)"', tr)
        nm_ = html.unescape(m.group(1)).strip()
        if im:
            add_logo(nm_, html.unescape(im.group(1)))
        won, lost = int(w.group(1)), int(w.group(2))
        rows.append(srow(len(rows) + 1, nm_, won + lost, won, 0, lost, "", w.group(3)))
    return rows


def stand_kki(today):
    out = []
    for lg, (gender, comp) in KKI_STAND.items():
        try:
            first = kki_unesc(kki_fetch(kki_stand_url(container="view90", widget=300, param__league_id=lg)))
            season = re.search(r"season_id\s*=\s*'(\d+)'", first)
            state = re.search(r"state:\s*'([^']+)'", first)
            group = re.search(r"<option value=\"(\d+)\"", first)
            if not (season and state and group):
                print("X  Tafla KKÍ deild %d: fann ekki tímabil/state í svari" % lg)
                continue
            raw = kki_fetch(kki_stand_url(container="6-300-standings-container", widget=300, part="table", state=state.group(1),
                                          param__season_id=season.group(1), param__group_filter=group.group(1),
                                          param__showTeamLogo="1", param__teamLogoSize="40x40"))
            rows = kki_table(raw)
            if rows and has_mine(rows):
                out.append({"sport": "Körfubolti", "gender": gender, "comp": kki_name(lg, comp), "lg": lg, "link": KKI_LINK, "rows": rows})
        except Exception as e:
            print("X  Tafla KKÍ deild %d: tókst ekki (%s)" % (lg, e))
        time.sleep(0.3)
    return out


def ksi_table(page):
    ksi_logos(page)
    for tb in re.findall(r"(?is)<table\b.*?</table>", page):
        ths = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip().lower() for x in re.findall(r"(?is)<th\b.*?</th>", tb)]
        if not ths or ths[0] != "lið" or len(ths) < 8:
            continue
        rows = []
        for tr in re.findall(r"(?is)<tr\b.*?</tr>", tb):
            cells = re.findall(r"(?is)<td\b[^>]*>(.*?)</td>", tr)
            if len(cells) < 8:
                continue
            spans = [html.unescape(x).strip() for x in re.findall(r"<span[^>]*>([^<]*)</span>", cells[0])]
            spans = [x for x in spans if x]
            if len(spans) < 2:
                continue
            cl = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in cells[1:]]
            rows.append(srow(len(rows) + 1, spans[-1], cl[0], cl[1], cl[2], cl[3], cl[4], cl[6]))
        if rows:
            return rows
    return []


def stand_ksi(today):
    comps = ksi_competitions(today)
    out = []
    for cid, label in comps.items():
        try:
            rows = ksi_table(fetch_page("%s/oll-mot/mot/?id=%s&banner-tab=overview" % (KSI_BASE, cid)))
        except Exception as e:
            print("X  Tafla KSÍ %s: tókst ekki (%s)" % (label, e))
            continue
        time.sleep(0.2)
        if rows and has_mine(rows):
            comp = re.sub(r"\s*\b20\d\d\b", "", label).strip()
            out.append({"sport": "Fótbolti", "gender": "Konur" if "kvenna" in label.lower() else "Karlar",
                        "comp": comp, "link": "%s/oll-mot/mot/?id=%s&banner-tab=overview" % (KSI_BASE, cid), "rows": rows})
    # þegar deildin hefur skipst í efri/neðri hluta sýnum við bara hlutann (ekki fyrri heildartöfluna)
    names = [g["comp"] for g in out]
    return [g for g in out if not any(n.startswith(g["comp"] + " - ") for n in names)]


STAND_SOURCES = [("Handbolti", stand_hsi), ("Íshokkí", stand_ihi), ("Blak", stand_bli), ("Körfubolti", stand_kki), ("Fótbolti", stand_ksi)]


def collect_standings(today):
    old = _load("standings.json", [])
    if not isinstance(old, list):
        old = []
    # Fyrri töflur metnar upp á nýtt eftir núverandi SPORT_TEAMS (tafla þar sem hætt lið, t.d. Þór/KA, var eina „okkar“ lið fer)
    for g in old:
        for r in g.get("rows") or []:
            r["me"] = r.get("t") in SPORT_TEAMS
    old = [g for g in old if has_mine(g.get("rows") or [])]
    res = []
    for name, fn in STAND_SOURCES:
        try:
            got = fn(today)
        except Exception as e:
            print("X  Töflur %s: tókst ekki (%s)" % (name, e))
            got = []
        stamp = today.isoformat()
        for g in got:
            g["ts"] = stamp
        if not got:
            got = [g for g in old if g.get("sport") == name]
            print("VIÐVÖRUN Töflur %s: engar nýjar, held í fyrri (%d)" % (name, len(got)))
        else:
            have = {(g["gender"], g["comp"]) for g in got}
            # sama mót undir öðru heiti (t.d. „Handbolti“ í stað „Olís deild karla“) telst vera sama taflan
            have_gl = {(g["gender"], g["link"]) for g in got
                       if sum(1 for x in got if x["gender"] == g["gender"] and x["link"] == g["link"]) == 1}
            keep = []
            for g in old:
                if g.get("sport") != name or (g["gender"], g["comp"]) in have or (g["gender"], g.get("link")) in have_gl:
                    continue
                g.setdefault("ts", stamp)  # fyrri tafla sem vantar núna: haldið í allt að 14 daga
                if (today - date.fromisoformat(g["ts"])).days <= 14:
                    keep.append(g)
                    print("VIÐVÖRUN Tafla vantar núna og fyrri er haldið: %s %s %s" % (name, g["gender"], g["comp"]))
            got += keep
            print("OK Töflur %s: %d" % (name, len(got)))
        res += got
    try:
        with open("standings.json", "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
    except Exception as e:
        print("X  Töflur: gat ekki vistað (%s)" % e)
    return res


def clean_venue(v):
    """Hreinsar staðarheiti: „Glerárkirkja | | 0“ → „Glerárkirkja“ (tómir hlutar og stakar tölur fjarlægðir)."""
    parts = [p.strip() for p in re.split(r"\s*\|\s*", v or "")]
    parts = [p for p in parts if p and not re.fullmatch(r"[\d\s.,-]+", p)]
    return ", ".join(dict.fromkeys(parts))


STATUS_RE = re.compile(r"^(uppselt|fáir miðar(?: eftir)?|(?:aðeins )?\d+ miðar? eftir)$", re.I)
MAK_TIX_CACHE = "mak_tix.json"   # staða Tix-sýninga MAK eftir auðkenni (eventId → dagsetningar)


def set_status(note, st, keep_site=False):
    """Setur stöðu fremst í note og fjarlægir eldri stöðu, svo „Uppselt · Fáir miðar“ geti aldrei staðið saman.
    keep_site: staða sem síðan sjálf gaf (t.d. Græni hatturinn) víkur ekki fyrir vægari stöðu frá Tix."""
    parts = [p for p in (note or "").split(" · ") if p]
    old = [p for p in parts if STATUS_RE.match(p)]
    rest = [p for p in parts if not STATUS_RE.match(p)]
    if keep_site and old and (not st or st != "Uppselt"):
        return note or ""
    return " · ".join(([st] if st else []) + rest)


def mak_status(result, today):
    """Staða MAK-sýninga: (1) „Uppselt“ á menningarfelag.is gildir alltaf; (2) Tix eftir auðkenni (eventId + dateId,
    eða eventId + dagur/tími); (3) varaleið: nafn + dagur/tími (TIX_STATUS úr read_tix). Staðan er smíðuð upp á nýtt í hverri keyrslu."""
    mak = [e for e in result if e.get("source") == "MAK / Hof"]
    cache = _load(MAK_TIX_CACHE, {})
    now = time.time()
    soon = (today + timedelta(days=14)).isoformat()
    eids = {}
    for e in mak:
        if e.get("tix"):
            eids[e["tix"]] = min(eids.get(e["tix"], "9999"), e["start"])
    fetched = 0
    for eid, first in sorted(eids.items(), key=lambda kv: kv[1]):
        c = cache.get(eid) or {}
        ttl = 50 * 60 if first <= soon else 3 * 3600  # næstu 14 dagar: hverja fulla keyrslu (~klst.), annars á 3 klst. fresti
        if now - c.get("ts", 0) < ttl:
            continue
        try:
            data = tix_fetch(eid)
        except Exception as ex:
            print("   Tix %s: %s – nota fyrri stöðu" % (eid, str(ex)[:80]))
            continue
        dates = []
        for g in data if isinstance(data, list) else ([data] if data else []):
            for x in (g or {}).get("Dates") or []:
                sd = x.get("StartDate") or ""
                dates.append([str(x.get("EventId")), sd[:10], sd[11:16], tix_date_status(x),
                              "SoldOut=%s SaleStatus=%s %s" % (x.get("SoldOut"), x.get("SaleStatus"), x.get("SaleStatusText"))])
        cache[eid] = {"ts": now, "d": dates}
        fetched += 1
        time.sleep(1)
    for k in list(cache):  # gömul auðkenni sem eru horfin af MAK
        if k not in eids and now - cache[k].get("ts", 0) > 30 * 86400:
            del cache[k]
    try:
        with open(MAK_TIX_CACHE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False)
    except Exception:
        pass
    n_id = n_name = n_none = 0
    for e in mak:
        st, how, raw = "", "", ""
        dates = (cache.get(e.get("tix") or "") or {}).get("d") or []
        x = None
        if dates:
            x = next((d for d in dates if e.get("tixDate") and d[0] == e["tixDate"]), None)
            if not x and e.get("time"):
                x = next((d for d in dates if d[1] == e["start"] and d[2] == e["time"]), None)
            if not x:
                same = [d for d in dates if d[1] == e["start"]]
                x = same[0] if len(same) == 1 else None
        if x:
            st, how, raw = x[3], "id", x[4]
        else:
            st = tix_match_status(e)
            how = "nafn" if st else ""
        if e.get("makSold"):
            st, how = "Uppselt", how or "síða"
        if how in ("id",):
            n_id += 1
        elif how in ("nafn", "síða"):
            n_name += 1
        else:
            n_none += 1
        e["note"] = set_status(e.get("note"), st)
        e["_st"] = (how, raw)
    print("Miðastaða MAK: %d sýningar paraðar eftir Tix-auðkenni, %d eftir nafni/tíma, %d án stöðu (%d Tix-viðburðir sóttir núna)"
          % (n_id, n_name, n_none, fetched))


# Matar- og drykkjarviðburðir eru ekki birtir (eigandinn vill engan matartengdan viðburð, líka þótt skemmtun fylgi).
# Orðamörk: aðeins heil orð/orðhlutar sem byrja orðið (eða enda samsett orð, t.d. jóla|hlaðborð), svo „Skilaboðaskjóðan“ o.fl. haldist.
_W = "A-Za-zÁÐÉÍÓÚÝÞÆÖáðéíóúýþæö"
FOOD_RE = re.compile(
    r"(?<![" + _W + r"])(?:"
    r"sk[aö]t(?:a|u|una|unni|unnar)(?![" + _W + r"])|sköt(?:u)?(?:veisl|hlaðborð|messa)[" + _W + r"]*|"   # skata, skötuveisla
    r"brönsi?(?![" + _W + r"])|brunch|"
    r"[" + _W + r"]*hlaðborð[" + _W + r"]*|"                                                         # hlaðborð, jólahlaðborð
    r"smakk[" + _W + r"]*|[" + _W + r"]*smökk(?:un|unin|unar)[" + _W + r"]*|"                       # smakk, vínsmökkun
    r"matseðil[" + _W + r"]*|matseðl[" + _W + r"]*|"
    r"kvöldverð[" + _W + r"]*|dinner|hádegisverð[" + _W + r"]*|"
    r"[" + _W + r"]*glögg(?![" + _W + r"])|"                                                             # glögg, jólaglögg
    r"pop[- ]?up\s+eldhús[" + _W + r"]*"
    r")", re.I)
THORRI_RE = re.compile(r"(?<![" + _W + r"])þorrablót", re.I)
BALL_RE = re.compile(r"ball|dansleik|tónleik", re.I)  # líka inni í samsettum orðum (Þorrablótsball)


def is_food_event(title):
    """Satt ef titillinn snýst um mat eða drykk (þá er viðburðinum sleppt). Þorrablót er aðeins sleppt ef ekki er skýrt að það sé ball/tónleikar."""
    t = title or ""
    if FOOD_RE.search(t):
        return True
    return bool(THORRI_RE.search(t)) and not BALL_RE.search(t)


def matur_prof():
    """Sjálfprófanir fyrir matarsíuna (python frettir.py --prof-matur)."""
    out = ["Fersk skata!", "Jóla-Drag Bröns Akureyri", "Skötuveisla í Hofi", "Jólahlaðborð Hótel Kea", "Vínsmökkun á Eyju",
           "Brunch með DJ", "Jólaglögg og piparkökur", "Þorrablót Akureyrar", "Kvöldverður og tónleikar", "Pop-up eldhús á Ráðhústorgi",
           "Smakkseðill North"]
    keep = ["Krissmas Spesjal", "Vitringarnir 3 – 2026", "Skilaboðaskjóðan", "Þorrablótsball með Stuðlabandinu", "Ari Eldjárn: Áramótaskop 2026",
            "Skautadiskó", "Skátamót", "Brönsugl og Bubbi", "Hlaðvarp í beinni"]
    bad = 0
    for t in out:
        if not is_food_event(t):
            bad += 1
            print("VILLA: átti að detta út: %s" % t)
    for t in keep:
        if is_food_event(t):
            bad += 1
            print("VILLA: átti að haldast inni: %s" % t)
    print("Sjálfprófanir matarsíu: %d villur af %d" % (bad, len(out) + len(keep)))
    return 1 if bad else 0


def mida_prof():
    """Sjálfprófanir fyrir miðastöðu MAK (python frettir.py --prof-mida). Engin netumferð."""
    import os, tempfile
    bad = 0
    cwd = os.getcwd()
    tmp = tempfile.mkdtemp()
    os.chdir(tmp)
    try:
        now = time.time()
        cache = {"100": {"ts": now, "d": [["9001", "2026-12-20", "20:00", "Uppselt", "SoldOut=True SaleStatus=2 SoldOut"],
                                          ["9002", "2026-12-21", "20:00", FEW_TICKETS, "SoldOut=False SaleStatus=1 FewTickets"]]},
                 "200": {"ts": now, "d": [["9101", "2026-12-22", "19:30", "Uppselt", "SoldOut=True SaleStatus=2 SoldOut"]]}}
        with open(MAK_TIX_CACHE, "w", encoding="utf-8") as fh:
            json.dump(cache, fh)
        TIX_STATUS.clear()
        TIX_STATUS[("2026-12-23", "20:00")] = [[_mid_norm("Jólatónleikar án tengils"), FEW_TICKETS]]
        ev = [
            {"source": "MAK / Hof", "title": "A", "start": "2026-12-20", "time": "20:00", "tix": "100", "tixDate": "9001", "note": "5.900 kr."},  # 1
            {"source": "MAK / Hof", "title": "B", "start": "2026-12-22", "time": "20:00", "tix": "200", "note": ""},                         # 2 ólíkur tími
            {"source": "MAK / Hof", "title": "C", "start": "2026-12-20", "time": "20:00", "tix": "100", "tixDate": "9001",
             "note": "Fáir miðar · 4.900 kr."},                                                                                                # 3 Fáir → Uppselt
            {"source": "MAK / Hof", "title": "Jólatónleikar án tengils", "start": "2026-12-23", "time": "20:00", "note": "Uppselt · 3.000 kr."},  # 4 án Tix
            {"source": "MAK / Hof", "title": "D", "start": "2026-12-21", "time": "20:00", "tix": "100", "tixDate": "9002", "note": "Uppselt"},  # 5 Uppselt → Fáir
            {"source": "MAK / Hof", "title": "E", "start": "2026-12-24", "time": "16:00", "note": "Fáir miðar"},                             # 6 engin staða lengur
            {"source": "MAK / Hof", "title": "F", "start": "2026-12-24", "time": "16:00", "note": "", "makSold": True},                      # 7 síðan segir uppselt
        ]
        mak_status(ev, date(2026, 12, 12))
        want = ["Uppselt · 5.900 kr.", "Uppselt", "Uppselt · 4.900 kr.", "Fáir miðar · 3.000 kr.", "Fáir miðar", "", "Uppselt"]
        names = ["uppselt eftir auðkenni", "ólíkur tími MAK/Tix (sami dagur)", "Fáir miðar → Uppselt (gamla hverfur)", "án Tix-tengils (nafn/tími)",
                 "Uppselt → Fáir miðar", "gömul staða hverfur", "Uppselt á síðu MAK gildir"]
        for e, w, n in zip(ev, want, names):
            if e["note"] != w:
                bad += 1
                print("VILLA %s: fékk %r, átti að vera %r" % (n, e["note"], w))
        if set_status("Uppselt · Fáir miðar · 2.000 kr.", FEW_TICKETS) != "Fáir miðar · 2.000 kr.":
            bad += 1
            print("VILLA set_status")
        if tix_date_status({"SoldOut": False, "SaleStatus": 2, "SaleStatusText": "SoldOut"}) != "Uppselt" or \
           tix_date_status({"SaleStatusText": "Sold Out Online"}) != "Uppselt" or tix_date_status({"SaleStatus": 0, "SaleStatusText": "NoStatus"}) != "":
            bad += 1
            print("VILLA tix_date_status")
    finally:
        os.chdir(cwd)
        TIX_STATUS.clear()
    print("Sjálfprófanir miðastöðu: %d villur af 9" % bad)
    return 1 if bad else 0


def collect_events():
    today = datetime.now(timezone.utc).date()
    old = _load("events.json", [])
    imgs = _load("events_img.json", {})
    det = _DET
    det.update(_load("events_detail.json", {}))
    result = []
    for name, reader, detail, wait, cap in EVENT_SOURCES:
        try:
            found = reader(today)
        except Exception as e:
            print("X  Viðburðir %s: tókst ekki að sækja (%s)" % (name, e))
            found = []
        if not found:
            print("VIÐVÖRUN Viðburðir %s: engir viðburðir fundust, held í fyrri lista" % name)
            result += [e for e in old if e.get("source") == name]
            continue
        # Sæki síðu hvers viðburðar (sýningar, tímar, mynd) – fáar í hverri keyrslu, elstu upplýsingar fyrst
        now = time.time()
        def _age(e):
            d = det.get(e["link"], {})
            return d.get("ts", 0) if d.get("v") == DETAIL_VER else 0

        todo = [] if detail is None else [e for e in found if e.get("detail", True) and now - _age(e) > DETAIL_TTL]
        todo.sort(key=lambda e: (_age(e), e["start"]))
        fetched = 0
        for e in todo[:cap]:
            try:
                if not allowed(e["link"]):
                    continue
                d = detail(fetch_page(e["link"]), e, today)
                d["ts"] = now
                d["v"] = DETAIL_VER
                det[e["link"]] = d
                fetched += 1
            except Exception as ex:
                print("   Tókst ekki að sækja %s (%s)" % (e["link"], ex))
            time.sleep(wait)
        expanded, split = [], 0
        for e in found:
            d = det.get(e["link"], {})
            fut = [s for s in d.get("showings", []) if s[0] >= today.isoformat()]
            if fut:
                split += 1
                for s in fut:
                    x = dict(e, start=s[0], end=s[0], time=s[1] or e.get("time", ""))
                    if len(s) > 2 and s[2]:
                        x["tixDate"] = s[2]
                    elif (e.get("tixDates") or {}).get(s[0]) and sum(1 for z in fut if z[0] == s[0]) == 1:
                        x["tixDate"] = e["tixDates"][s[0]]
                    x.pop("makSold", None)
                    if len(s) > 3 and s[3]:
                        x["makSold"] = True
                    expanded.append(x)
                continue
            if d.get("sold"):
                e["makSold"] = True
            if d.get("time") and not e.get("time"):
                e["time"] = d["time"]
            expanded.append(e)
        for e in expanded:
            parts = [x for x in (e.get("note") or "").split(" · ") if x]
            badges = [x for x in parts if "kr" not in x.lower() and x != "Ókeypis"]
            listprice = [x for x in parts if "kr" in x.lower()] or [x for x in parts if x == "Ókeypis"]
            price = det.get(e["link"], {}).get("price") or (listprice[0] if listprice else "")
            e["note"] = " · ".join(badges + ([price] if price else []))
            e["image"] = e.get("image") or det.get(e["link"], {}).get("image") or imgs.get(e["link"]) or None
            v = det.get(e["link"], {}).get("venue")
            if v:
                e["venue"] = v
            e["venue"] = clean_venue(e.get("venue"))
            if det.get(e["link"], {}).get("txt"):
                e["txt"] = det[e["link"]]["txt"]
        print("OK Viðburðir %s: %d viðburðir á lista, %d skiptast í sýningar, %d síður sóttar núna (%d spjöld)" % (
            name, len(found), split, fetched, len(expanded)))
        for e in expanded[:3]:
            print("   dæmi: %s – %s %s" % (e["start"], e["title"][:60], e["time"]))
        result += expanded
    result = [e for e in result if e["end"] >= today.isoformat()]
    # Matar- og drykkjarviðburðir (skata, bröns, hlaðborð, smökkun …) eru ekki birtir
    food = [e for e in result if not e.get("sport") and is_food_event(e.get("title"))]
    if food:
        result = [e for e in result if e not in food]
        print("Matarviðburðum sleppt: %d – %s" % (len(food), "; ".join(sorted({"%s (%s, %s)" % (e["title"][:50], e.get("source"), e["start"]) for e in food}))))
    # Miðastaða MAK-sýninga: beint frá Tix eftir auðkenni (menningarfelag.is vísar á Tix), annars eftir nafni/tíma
    try:
        mak_status(result, today)
    except Exception as ex:
        print("X  Miðastaða MAK: óvænt villa (%s)" % ex)
    # Uppselt / Fáir miðar frá Tix á sýningar annarra síðna (eftir degi, tíma og nafni); tengillinn helst óbreyttur
    marked = 0
    for e in result:
        if e.get("source") == "MAK / Hof":
            continue
        st = tix_match_status(e)
        if st:
            n2 = set_status(e.get("note"), st, keep_site=True)
            if n2 != (e.get("note") or ""):
                e["note"] = n2
                marked += 1
    print("Staða frá Tix (aðrar síður): %d sýningar merktar (Uppselt / Fáir miðar)" % marked)
    # Sýning Freyvangsleikhússins sem kemur líka frá Tix (Miðasala) er aðeins birt undir Freyvangsleikhúsinu
    fv = {(e["link"].split("/event/")[-1].split("/")[0], e["start"], e.get("time", "")) for e in result if e["source"] == FREYVANGUR}
    result = [e for e in result if not (e["source"] == MIDASALA and "tix.is/event/" in e["link"]
                                         and (e["link"].split("/event/")[-1].split("/")[0], e["start"], e.get("time", "")) in fv)]
    seen, uniq = set(), []
    for e in result:
        e.pop("_st", None)
        e.pop("tixDates", None)
        key = (e["source"], re.sub(r"\W+", "", e["title"].lower()), e["start"], e["end"], e.get("time", ""))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(e)
    result = uniq
    try:
        fill_event_images(result, imgs)
    except Exception as ex:
        print("X  Myndir viðburða: óvænt villa (%s)" % ex)
    try:
        result += collect_sports(old, today)
    except Exception as e:
        print("X  Íþróttir: óvænt villa (%s)" % e)
        result += [x for x in old if x.get("sport")]
    unk = set()
    for e in result:
        e["kind"] = event_kind(e)
        if not e["kind"]:
            e["kind"] = kind_default(e)  # aldrei án flokks
            unk.add(e["title"][:60])
        e.pop("txt", None)
        e.pop("detail", None)
    if unk:
        print("Viðburðir flokkaðir sjálfgefið (ekkert skýrt í titli eða lýsingu): %d – %s" % (len(unk), "; ".join(sorted(unk)[:40])))
    result.sort(key=lambda e: (e["start"], e.get("time") or ""))
    with open("events.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    with open("events_img.json", "w", encoding="utf-8") as f:
        json.dump(dict(list(imgs.items())[-1500:]), f, ensure_ascii=False)
    with open("events_detail.json", "w", encoding="utf-8") as f:
        json.dump(dict(list(det.items())[-1500:]), f, ensure_ascii=False)
    return result


FOTBOLTI_HOME = "https://fotbolti.net/"
FOTBOLTI_NAME = "Fótbolti.net"
# Þór/KA og KA/Þór fyrst (annars teldust bæði orðin sér), svo KA og Þór.
# Þór sem eiginnafn (Hlynur Þór, Þór Llorens, Þórsson) er ekki talið lið.
_TEAM_COMBO = re.compile(r"Þór ?/ ?KA|KA ?/ ?Þór")
_TEAM_KA = re.compile(r"(?<![\w/])KA(?![\w/])|(?<![\w/])KA-(?=[a-záðéíóúýþæö])")
# Þór eitt og sér, eða orð sem eru örugglega um félagið (Þórsarar, Þórsvöllur …). Þórsmörk, Þórsgata, Þórshöfn o.fl. teljast EKKI með.
_TEAM_THOR = re.compile(
    r"(?<![\w/])Þór(?:s(?:ar(?:ar|ana|a|i|inn)?|liðið|liðinu|liði|vell(?:i|inum|ir|ina)?|heimil\w*|stúlk\w*|kon\w*|menn\w*|íþrótt\w*|félag\w*)?)?(?![\w/])")
_NAME_BEFORE = re.compile(r"[A-ZÁÐÉÍÓÚÝÞÆÖ][a-záðéíóúýþæö]+ $")
_NAME_AFTER = re.compile(r"^ (?!Ak\b|Akureyri)[A-ZÁÐÉÍÓÚÝÞÆÖ][a-záðéíóúýþæö]")
# Einstakt „Þór“ telst félagið aðeins ef textinn hefur skýrt Akureyrarmerki, eða setningin fjallar um leik
# (annars getur það verið mannsnafn, t.d. „Þór þekkir vel til hjá félaginu“)
_AK_SIGNAL = re.compile(r"Akureyri|(?<![\w/])KA(?![\w/])|Þórsar|Þór Ak|Þór ?/ ?KA|KA ?/ ?Þór|Þórsvöll|Þórsheimil|KA-heimil|Boginn|Höllin")
# Orðstofnar (öll beygingarform: sigur/sigri/sigraði, deild/deildarinnar, umferð/lokaumferð …)
_GAME_WORDS = re.compile(
    r"(?<!\w)(?:vann|unnu|vinn|tapa|tapað|töpuð|tap\b|sigr|sigur|jafntefl|leik|mörk|mark(?!viss|mið|að)|stig|gegn|mæt|"
    r"tekur á móti|tók á móti|heimsæk|heimsótt|deild|\w*umferð|úrslit|bikar|tryggði sér|féll|fall)\w*")


def _thor_is_team(text, m):
    """Fjallar setningin sem „Þór“ stendur í um leik?"""
    s = max(text.rfind(". ", 0, m.start()), text.rfind("\n", 0, m.start()), text.rfind("? ", 0, m.start()), text.rfind("! ", 0, m.start()))
    e_candidates = [i for i in (text.find(". ", m.end()), text.find("\n", m.end())) if i != -1]
    e = min(e_candidates) if e_candidates else len(text)
    return bool(_GAME_WORDS.search(text[s + 1:e]))


def team_mentions(text, ctx=""):
    """Telur hversu oft Þór, KA eða Þór/KA er nefnt sem lið (ekki mannsnafn).
    ctx = öll greinin (þegar ein málsgrein er metin), svo Akureyrarmerki annars staðar í greininni gildi líka."""
    strong = bool(_AK_SIGNAL.search(text) or (ctx and _AK_SIGNAL.search(ctx)))
    n = len(_TEAM_COMBO.findall(text))
    text = _TEAM_COMBO.sub(" ", text)
    n += len(_TEAM_KA.findall(text))
    for m in _TEAM_THOR.finditer(text):
        word = m.group(0)
        if word == "Þór":  # eintalan getur verið eiginnafn
            if _NAME_BEFORE.search(text[max(0, m.start() - 25):m.start()]):
                continue
            if _NAME_AFTER.match(text[m.end():m.end() + 20]):
                continue
            if not strong and not _thor_is_team(text, m):
                continue
        elif _NAME_BEFORE.search(text[max(0, m.start() - 25):m.start()]) and re.search(r"[a-záðéíóúýþæö]s $", text[max(0, m.start() - 25):m.start()]):
            continue  # „Ragnars Þórs“: eignarfall mannsnafns, ekki félagið
        n += 1
    return n


_OTHER_CLUBS = re.compile(
    r"Breiðablik|Víking|Valur|Vals|FH\b|KR\b|Stjörn|Fram\b|ÍBV|ÍA\b|Skagamenn|Afturelding|Vestri|Fylki|HK\b|"
    r"Keflavík|Grindavík|Þrótt|Selfoss|Tindastól|Haukar|Hauka|Grótt|Njarðvík|Leikn|ÍR\b|Fjölni|Höttur|Hattar|"
    r"Aftureldingu|Víði|Völsung|Kormák|Magna|Húsavík|Ægi|Þrótti|Eyjam|Eyjak|Skagam|Garðbæ|Blik|Valsm|Fylkism|Keflvík|Grindvík|Njarðvík")


def _lead_order(lead):
    """Hvort kemur fyrst í inngangi: Akureyrarliðið eða annað lið? (til að sía viðtöl við andstæðinga)"""
    other = _OTHER_CLUBS.search(lead)
    if not other:
        return "ak"
    words = lead.split(" ")
    pos = 0
    for w in words:
        pos += len(w) + 1
        if ak_count(lead[:pos]):
            return "ak" if pos - len(w) - 1 <= other.start() else "other"
    return "other"


def judge_article(title, lead, paras, gated):
    """Strangt mat: fjallar greinin um Þór, KA eða Þór/KA (eða Akureyri)? Skilar (já/nei, ástæða).
    Viðtöl bera oft nafn viðmælanda í fyrirsögn, svo liðið er oft aðeins nefnt í inngangi."""
    ctx = " ".join([title, lead] + list(paras or []))  # öll greinin, fyrir Akureyrarmerki
    if ak_count(title, ctx):
        return True, "í fyrirsögn"
    l = ak_count(lead, ctx)
    b = ak_count(" ".join(paras), ctx)
    if gated or not paras:  # áskriftargrein: aðeins útdrátturinn sést
        return (True, "í útdrætti (áskriftargrein)") if l else (False, "ekki í fyrirsögn né útdrætti")
    first = ak_count(" ".join(paras[:2]), ctx)
    n = l + b
    if n == 0:
        return False, "Þór/KA/KA/Akureyri ekki nefnt"
    others = len(_OTHER_CLUBS.findall(lead + " " + " ".join(paras)))
    if others > 2 * n:  # samantekt um margar viðureignir, ekki grein um liðið
        return False, "samantekt um mörg lið (%d nefningar á móti %d)" % (others, n)
    opponent = l >= 1 and _lead_order(lead) == "other"  # inngangur snýst um annað lið (t.d. viðtal við andstæðing)
    if l >= 1 and n >= 2 and len(paras) <= 8:
        if opponent:
            return False, "inngangur fjallar um annað lið en Þór/KA/KA (andstæðingur)"
        return True, "í inngangi stuttrar greinar/viðtals (%d nefningar)" % n
    if (l or first) and n >= 3 and not opponent:
        return True, "í upphafi og %d sinnum í texta" % n
    if n >= 6 and not opponent:
        return True, "%d sinnum í texta" % n
    return False, "nefnt %d sinnum, ekki aðalefni" % n


def _astro_unwrap(x):
    if isinstance(x, list) and len(x) == 2 and isinstance(x[0], int):
        return _astro_unwrap(x[1])
    if isinstance(x, list):
        return [_astro_unwrap(v) for v in x]
    if isinstance(x, dict):
        return {k: _astro_unwrap(v) for k, v in x.items()}
    return x


def fotbolti_article(url):
    """Les grein á fotbolti.net (gögnin eru felld inn í HTML síðunnar)."""
    req = urllib.request.Request(url, headers=UA)
    with OPENER.open(req, timeout=20) as r:
        raw = r.read(2000000).decode("utf-8", "ignore")
    m = re.search(r'props="([^"]*pageData[^"]*)"', raw)
    if not m:
        return None
    data = _astro_unwrap(json.loads(html.unescape(m.group(1))))
    a = (data.get("pageData") or {}).get("article")
    if not a:
        return None
    raw = [b.get("text") or "" for b in (a.get("body") or []) if isinstance(b, dict)]
    if not raw and a.get("bodyHtml"):
        raw = re.findall(r"<p[^>]*>(.*?)</p>", a["bodyHtml"], re.S)
    # ein „málsgrein“ hjá þeim getur innihaldið margar (aðskildar með línuskilum)
    paras = [clean(x) for r in raw for x in re.split(r"[\r\n]+", r)]
    paras = [p for p in paras if p]
    img = (a.get("heroImage") or {}).get("src") or ""
    if img.startswith("/"):
        img = "https://fotbolti.net" + img
    return {
        "title": clean(a.get("title") or ""),
        "lead": clean(a.get("lead") or a.get("seoDescription") or ""),
        "paras": paras,
        "gated": bool(a.get("gated") or a.get("isPremium")),
        "date": parse_date(a.get("publishedAt")),
        "image": img or None,
    }


FOTBOLTI_SEARCHES = ["Akureyri", "Þór", "KA", "Þór/KA"]
FOTBOLTI_DAYS = 10  # eldri greinar eru ekki teknar með


def _fotbolti_links(page):
    out = []
    for m in re.finditer(r'href="((?:https://(?:www\.)?fotbolti\.net)?/news/(\d\d)-(\d\d)-(\d{4})/[^"#?]+)"', page):
        u = m.group(1)
        if u.startswith("/"):
            u = "https://fotbolti.net" + u
        u = u.replace("://www.", "://")
        try:
            d = date(int(m.group(4)), int(m.group(3)), int(m.group(2)))
        except ValueError:
            continue
        if (datetime.now().date() - d).days > FOTBOLTI_DAYS:
            continue
        if u not in out:
            out.append(u)
    return out


FOTBOLTI_SKIP = re.compile(r"/bjarni-joh-\d", re.I)


def collect_fotbolti(checked, known, by_link, budget=120):
    """Finnur greinar á fotbolti.net (forsíða og leit að Akureyri, Þór, KA og Þór/KA), les hverja nýja
    grein og heldur aðeins þeim sem fjalla um liðin. Ákvörðun er geymd svo grein sé lesin einu sinni."""
    if not allowed(FOTBOLTI_HOME):
        print("X  Fótbolti.net: robots.txt leyfir ekki")
        return 0
    pages = [FOTBOLTI_HOME] + ["https://fotbolti.net/leita?search=" + urllib.parse.quote(q, safe="") for q in FOTBOLTI_SEARCHES]

    def get(u):
        try:
            req = urllib.request.Request(u, headers=UA)
            with OPENER.open(req, timeout=20) as r:
                return r.read(3000000).decode("utf-8", "ignore")
        except Exception as e:
            print("X  Fótbolti.net: tókst ekki að sækja %s (%s)" % (u, e))
            return ""

    links = []
    got = pmap(get, [u for u in pages if allowed(u)], workers=5)
    for page in got:
        for u in _fotbolti_links(page):
            if u not in links:
                links.append(u)
    key = lambda u: "fotbolti3:" + u
    # Viðtalsröðin „Bjarni Jóh N“ (2027-01-01, Hermann): ekki Akureyrarfrétt – KA aðeins nefnt sem fyrra starf. Slóðir með „/bjarni-joh-<tala>“
    # eru aldrei teknar með (líka næstu hlutar). Aðrar fréttir um Bjarna fara í gegnum síuna eins og venjulega.
    links = [u for u in links if not FOTBOLTI_SKIP.search(u)]
    todo = [u for u in links if key(u) not in checked and allowed(u)][:budget]
    print("OK Fótbolti.net: %d greinar fundnar (forsíða og leit), %d nýjar til yfirlestrar" % (len(links), len(todo)))

    def read(u):
        try:
            return fotbolti_article(u)
        except Exception as e:
            print("   X  gat ekki lesið %s (%s)" % (u, e))
            return "villa"

    arts = pmap(read, todo, workers=5)
    added = 0
    for u, art in zip(todo, arts):
        if art == "villa":
            continue
        if not art:
            print("   X  ólesanleg grein: %s" % u)
            continue
        ok, why = judge_article(art["title"], art["lead"], art["paras"], art["gated"])
        checked[key(u)] = bool(ok)
        print("   %s  %s  [%s]" % ("TEKIN  " if ok else "hafnað ", art["title"][:70], why))
        if not ok and by_link.pop(u, None) is not None:
            print("      (tekin af síðunni)")
        if ok and u not in by_link:
            by_link[u] = {
                "title": art["title"], "link": u, "summary": short(art["lead"]),
                "date": art["date"].isoformat() if art["date"] else None,
                "image": art["image"] or known.get(u) or og_image(u),
                "source": FOTBOLTI_NAME, "category": "Íþróttir",
            }
            added += 1
    print("   Fótbolti.net: %d greinar lesnar núna, %d teknar með" % (len(todo), added))
    return added


_AK_RE = re.compile(
    r"(?<!\w)(?:akureyr|eyjafjörð|eyjafjarð|eyjafirð|hlíðarfj|vaðlaheið|dalvík|hrísey|grímsey|grenivík|hörgársveit|"
    r"fjallabyggð|siglufj|ólafsfj|kjarnaskóg|norðurorka|norðurland(?!a))\w*", re.I)  # Norðurland(i/s), ekki Norðurlanda-
_OTHER_PLACES = re.compile(
    r"(?<!\w)(?:reykjav|kópavog|hafnarfj|garðab|keflavík|reykjanes|selfoss|ísafj|egilsst|vestmannaey|"
    r"borgarnes|akranes|grindavík|suðurnes|mosfellsb|seltjarnarn|höfuðborgarsv|húsavík|reyðarfj|neskaupst|"
    r"sauðárkr|blönduós|patreksfj|bolungarv|hveragerð|árborg|þórsmörk|þórshöfn|þórsgat|þingvell|hornafj|stykkishólm|"
    r"ólafsvík|grundarfj|búðardal|hólmavík|vopnafj|seyðisfj|eskifj|fáskrúðsfj|djúpavog|mýrdal|hvolsv|flúðir|laugarvatn|"
    r"þorlákshöfn|sandgerð|reykjanesb|borgarfj|skagafj|mývatn|kirkjubæjark|vík í)\w*", re.I)


def ak_count(text, ctx=""):
    """Staðarheiti á Akureyri/Eyjafirði, auk Þór, KA og Þór/KA sem lið."""
    return len(_AK_RE.findall(text)) + team_mentions(text, ctx)


def _next_article_paras(page):
    """RÚV (Next.js) setur meginmálið ekki í <p> á síðunni heldur í __NEXT_DATA__:
    props.pageProps.data.article → subtitle (inngangur) + body[].text_block.html. Tengdar greinar (internal_embed_block) sleppa."""
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    if not m:
        return []
    try:
        art = json.loads(m.group(1))["props"]["pageProps"]["data"]["article"]
    except (ValueError, KeyError, TypeError):
        return []
    if not isinstance(art, dict):
        return []
    out = [clean(art.get("subtitle") or "")]
    for b in art.get("body") or []:
        tb = b.get("text_block") if isinstance(b, dict) else None
        if isinstance(tb, dict):
            out += [clean(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", tb.get("html") or "", re.S | re.I)]
    return out


def paras_from_page(page):
    """Málsgreinar (>40 stafir) úr síðu; ef nær engar finnast í <p> er reynt __NEXT_DATA__ (RÚV)."""
    raw = page
    page = re.sub(r"<(nav|aside|footer|header|script|style|noscript)\b.*?</\1>", " ", page, flags=re.S | re.I)
    paras = [p for p in (clean(p) for p in re.findall(r"<p[^>]*>(.*?)</p>", page, re.S | re.I)) if len(p) > 40]
    if len(paras) < 2:
        paras = [p for p in _next_article_paras(raw) if len(p) > 40] or paras
    return paras


def read_article_paras(url):
    """Sækir síðu og skilar málsgreinum (>40 stafir). None = tókst ekki, [] = enginn texti."""
    try:
        req = urllib.request.Request(url, headers=DEEP_UA)
        with OPENER.open(req, timeout=15) as r:
            page = r.read(2000000).decode("utf-8", "ignore")  # RÚV: textinn er aftarlega í __NEXT_DATA__
    except Exception as e:
        _diag_read(url, False, e)
        return None
    _diag_read(url, True)
    return paras_from_page(page)


def norm_link(l):
    """Slóð til samanburðar: án bila og skástriks aftast (RÚV vísar /slóð/ → /slóð)."""
    return (l or "").strip().rstrip("/")


def load_link_list(name):
    """alltaf.json / aldrei.json: listi af slóðum (eða {"slodir": [...]}). Vantar skrá = tómur listi."""
    try:
        with open(name, encoding="utf-8") as f:
            d = json.load(f)
    except FileNotFoundError:
        return set()
    except Exception as e:
        print("X  %s: ógild skrá (%s) – hunsuð" % (name, e))
        return set()
    if isinstance(d, dict):
        d = d.get("slodir") or []
    return {norm_link(x) for x in d if isinstance(x, str) and x.strip().startswith("http")}


def page_item(url):
    """Frétt búin til af síðunni sjálfri (fyrir alltaf.json þegar hún er ekki lengur í veitu)."""
    try:
        req = urllib.request.Request(url, headers=DEEP_UA)
        with OPENER.open(req, timeout=15) as r:
            page = r.read(2000000).decode("utf-8", "ignore")
    except Exception:
        return None

    def meta(prop):
        for pat in (r'<meta[^>]+(?:property|name)=["\']%s["\'][^>]+content=["\']([^"\']*)' % prop,
                    r'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']%s["\']' % prop):
            m = re.search(pat, page, re.I)
            if m:
                return html.unescape(m.group(1)).strip()
        return ""
    title = re.sub(r"\s+[-|–]\s+(RÚV\.is|mbl\.is|Vísir|Akureyri\.net)\s*$", "", meta("og:title"))
    if not title:
        return None
    when = meta("article:published_time")
    if not when:
        m = re.search(r'"(?:first_published_at|datePublished|published_at)"\s*:\s*"([^"]+)"', page)
        when = m.group(1) if m else ""
    try:
        d = datetime.fromisoformat(when.replace("Z", "+00:00")) if when else None
    except ValueError:
        d = None
    host = urlparse(url).netloc.replace("www.", "")
    feed = next((f for f in FEEDS if urlparse(f["url"]).netloc.replace("www.", "") == host), None)
    return {"title": clean(title), "link": url.strip(), "summary": short(meta("og:description") or meta("description")),
            "date": d.isoformat() if d else None, "image": meta("og:image") or None,
            "source": feed["name"] if feed else host, "category": feed["cat"] if feed else "Fréttamiðlar"}


STALE_DAYS = 3  # viðvörun ef staðbundinn miðill hefur ekki birt frétt lengur en þetta


def _national_diag(by_link):
    """Staða hvers landsmiðils í þessari keyrslu: veitur, robots.txt, lestur greina og nýjasta frétt á síðunni."""
    out = []
    for name in dict.fromkeys(f["name"] for f in FEEDS if not f["local"]):
        urls = [f["url"] for f in FEEDS if f["name"] == name]
        hosts = list(dict.fromkeys(urlparse(u).netloc for u in urls))
        dates = [o["date"][:10] for o in by_link.values() if o.get("source") == name and o.get("date")]
        out.append({"midill": name, "veitur": {u: DIAG["veitur"].get(u, "ekki sótt") for u in urls},
                    "robots": {h: DIAG["robots"].get(h, "ekki athugað") for h in hosts},
                    "lestur": {h: DIAG["lestur"][h] for h in DIAG["lestur"] if any(h.endswith(x.replace("www.", "")) for x in hosts)},
                    "nyjast_a_sidunni": max(dates) if dates else None})
    return out


def write_source_status(by_link, fetch_status):
    """Nýjasta frétt hvers staðbundins miðils; viðvörun í logga og stöðuskrá midlar.json."""
    today = datetime.now(timezone.utc).date()
    rows, warned = [], 0
    for name in dict.fromkeys(f["name"] for f in FEEDS if f["local"]):
        dates = [o["date"][:10] for o in by_link.values() if o.get("source") == name and o.get("date")]
        newest = max(dates) if dates else None
        days = (today - date.fromisoformat(newest)).days if newest else None
        err = fetch_status.get(name)
        stale = err is not None or days is None or days > STALE_DAYS
        rows.append({"midill": name, "straumur_virkar": err is None, "villa": err, "nyjast": newest, "dagar": days, "vidvorun": stale})
        if stale:
            warned += 1
            why = ("STRAUMUR BILAÐUR (%s)" % err) if err else "straumurinn virkar – miðillinn birtir líklega sjaldan"
            print("VIÐVÖRUN %s: engin ný frétt í %s daga (síðast %s) – %s" % (name, days if days is not None else "?", newest or "aldrei", why))
    with open("midlar.json", "w", encoding="utf-8") as f:
        json.dump({"uppfaert": datetime.now(timezone.utc).isoformat(timespec="seconds"), "dagar_vidvorun": STALE_DAYS,
                   "midlar": rows, "landsmidlar": _national_diag(by_link)}, f, ensure_ascii=False, indent=1)
    print("Staða miðla: %d staðbundnir, %d með viðvörun (sjá midlar.json)" % (len(rows), warned))


def judge_regional(title, paras, summary=""):
    """Fjallar frétt landsmiðils um Akureyri og nágrenni? Ekki nóg að það sé nefnt.
    summary = útdráttur úr RSS (gildir eins og inngangur). Skilar (já/nei, ástæða)."""
    sh = "­"  # ósýnileg bandstrik (Vísir: „Akur­eyri“) – annars þekkjast orðin ekki
    title, summary = (title or "").replace(sh, ""), (summary or "").replace(sh, "")
    paras = [p.replace(sh, "") for p in paras] if paras else paras
    ctx = " ".join([title, summary] + list(paras or []))  # öll greinin, fyrir Akureyrarmerki
    if ak_count(title, ctx):
        return True, "í fyrirsögn"
    s_hit = ak_count(summary, ctx)
    if not paras:
        return (True, "í útdrætti (greinin ólesanleg)") if s_hit else (False, "ólesanleg og ekki í fyrirsögn")
    lead = ak_count(" ".join([summary] + paras[:2]), ctx)
    body = ak_count(" ".join(paras), ctx)
    others = len(_OTHER_PLACES.findall(" ".join(paras)))
    hit_par = sum(1 for p in paras if ak_count(p, ctx))
    share = hit_par / len(paras)
    if (s_hit or ak_count(paras[0], ctx) >= 1) and others == 0 and len(paras) <= 5:
        return True, "stutt frétt sem gerist á Akureyri"
    if lead >= 1 and body >= 3 and share >= 0.4 and body >= others:
        return True, "%d nefningar í %d af %d málsgreinum" % (body, hit_par, len(paras))
    return False, "nefnt %d sinnum í %d af %d málsgreinum, önnur staðarheiti %d" % (body, hit_par, len(paras), others)


def pmap(fn, items, workers=6):
    """Keyrir fn á öllum hlutum samtímis (til að spara tíma við netbeiðnir)."""
    items = list(items)
    if not items:
        return []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(fn, items))


# --- Flokkar: fréttir geta verið í fleiri en einum flokki; viðburðir fá eina tegund ---
NEWS_CAT_MAP = {"Fréttamiðlar": ["Fréttir"], "Nærsveitir": ["Nærsveitir"], "Íþróttir": ["Íþróttir"]}  # annað fer í Bæinn
SPORT_NEWS = re.compile(
    r"handbolt|fótbolt|knattspyrn|körfubolt|körfuknattleik|blak\b|blaki|íshokkí|skautahlaup|íþrótt|skíðagang|skíðamót|golfmót|"
    r"íslandsmeist|bikarmeist|bikarkeppni|landsliðs|landsliðið|úrvalsdeild|olís|bónus deild|lengjudeild|besta deild|mjólkurbikar|"
    r"powerade|sundmót|sundmeist|götuhlaup|maraþon|akureyrarhlaup|crossfit|karate|júdó|þjálfari|þjálfarinn|íþróttafélag|"
    r"íþróttamaður|íþróttakona|deildarmeist|úrslitakeppni|marki\b|mörk\b|markmann", re.I)


NEWS_EXTRA = {"Dal.is": ["Nærsveitir"]}  # svæðismiðlar utan Akureyrar: bæði Fréttir og Nærsveitir


def news_cats(item):
    base = NEWS_CAT_MAP.get(item.get("category"), ["Bærinn"])[:]
    for c in NEWS_EXTRA.get(item.get("source"), []):
        if c not in base:
            base.append(c)
    if base == ["Fréttir"]:
        text = (item.get("title") or "") + " " + (item.get("summary") or "")
        if SPORT_NEWS.search(text) or team_mentions(text) > 0:
            base.append("Íþróttir")
    return base


KIND_RULES = [
    ("Uppistand", re.compile(r"uppistand|stand-?up|comedy|grínist|grínsýning|grínari|fyndn", re.I)),
    ("Fjölskylda", re.compile(r"barnasýning|barnaleik|barnatónleik|fjölskyldu|krakka|jólasvein|brúðuleik|börn|skoppa|karíus|lína langsokkur", re.I)),
    ("Fræðsla", re.compile(r"námskeið|fyrirlest|ráðstefn|vinnustofa|málþing|workshop|kennari á námskeiði", re.I)),
    ("Leiklist", re.compile(r"leikrit|leiksýning|söngleik|leikhús|leikfélag|einleik|leikstjór|leikarar|leikari|leikmynd|frumsýn|ballett|óperu|ópera|improv|dansverk|leikmuni", re.I)),
    ("Sýningar", re.compile(r"myndlistarsýning|ljósmyndasýning|málverkasýning|listsýning|opnun sýningar|sýningaropnun", re.I)),
    ("Tónlist", re.compile(r"tónleik|hljómleik|hljómsveit|kvartett|sinfón|konsert|jazz|blús|\bdj\b|trúbador|kór\b|söngkona|söngvari|söngkvartett|flytjend|efnisskrá|tónlistarfólk|tónlist|píanó|fiðl|gítar|trommu|bassa", re.I)),
]
TIX_KIND = {"tónleikar": "Tónlist", "tónlist": "Tónlist", "leikhús": "Leiklist", "leiksýning": "Leiklist", "uppistand": "Uppistand",
            "fjölskyldan": "Fjölskylda", "fyrir börn": "Fjölskylda", "námskeið": "Fræðsla", "íþróttir": "Íþróttir"}


def _kind_counts(text):
    return {kind: len(rx.findall(text or "")) for kind, rx in KIND_RULES}


def _pick(counts, strict):
    """Velur tegund aðeins ef ein er greinilega ríkjandi. Strangt (titill): ein tegund og engin önnur.
    Annars (lýsing): sú sem hefur að minnsta kosti tvöfalt fleiri orð en næsta tegund."""
    pos = sorted(((n, k) for k, n in counts.items() if n > 0), reverse=True)
    if not pos:
        return None
    if len(pos) == 1:
        return pos[0][1]
    if strict:
        return None
    return pos[0][1] if pos[0][0] >= 2 * pos[1][0] and pos[0][0] >= 2 else None


def event_kind(e):
    """Tegund viðburðar – aðeins ef hún er örugg (flokkur frá Tix, skýrt orð í titli, eða ríkjandi orð í lýsingu).
    Annars er skilað None og viðburðurinn sést bara undir „Allt“."""
    if e.get("source") == "Íþróttir" or e.get("sport"):
        return "Íþróttir"
    if e.get("source") == FREYVANGUR:
        return "Leiklist"
    c = (e.get("cat0") or "").strip().lower()
    for k, v in TIX_KIND.items():
        if c.startswith(k):
            return v
    k = _pick(_kind_counts(e.get("title") or ""), True)
    if k:
        return k
    return _pick(_kind_counts(e.get("txt") or ""), False)


def kind_default(e):
    """Síðasta úrræði þegar hvorki flokkur, titill né lýsing segir til: eftir stað, annars tónlist."""
    venue = (e.get("venue") or "").lower()
    if "samkomuhús" in venue:
        return "Leiklist"
    return "Tónlist"


# =====================================================================================
# „Helst í fréttum“: sama frétt hjá fleiri en einum miðli → einn klasi (helst.json)
# =====================================================================================
HELST_FILE = "helst.json"
HELST_HOURS = 36          # aðeins fréttir síðustu 36 klst. („það helsta í dag“, Hermann 2026-12-13)
HELST_POOL_DAYS = 7       # upprunaleg tilkynning (félag/stofnun, ekki fréttamiðill) má fylgja klasa þótt hún sé allt að viku gömul
HELST_HALFLIFE = 24       # röðun: stig = fjöldi heimilda × ½^(aldur nýjustu fréttar / 24 klst.)
HELST_LEAD = 200          # upphaf fréttatexta sem er borið saman
NEWS_MEDIA_CATS = {"Fréttamiðlar"}
NEWS_MEDIA_SRC = {"Fótbolti.net"}   # fréttamiðill þótt flokkurinn sé Íþróttir
_H_STOP = set("""að af og í á um við til frá með fyrir eftir sem er var voru verður verða hefur hafa hafði sé séu ekki en eða það þetta þessi þessa þessum
hann hún þeir þær þau sig sín sína sinn sitt hans hennar þeirra okkar ég við þú þið hér þar nú þá svo líka einnig mjög meira
eins ein einn eitt tveir tvö tvær þrír þrjú fjórir árið ár dag daginn í dag á morgun morgun kl klukkan desember janúar
febrúar mars apríl maí júní júlí ágúst september október nóvember sunnudag sunnudaginn mánudag þriðjudag miðvikudag
fimmtudag föstudag laugardag helgina vikunni viku verið hafi hafa mun munu geta getur skal skulu öll allir allt alla
jólatónleikar jólatónleika jólasýning jólasýningu leikur leik leiknum styrkur styrk opnar opnun nýr ný nýtt""".split())
_H_GENERIC = re.compile(r"^(?:akurey|íslan|norður|eyjafj|jólin|jóla)", re.I)  # „sérkenni“ sem eru of algeng
# (mánuður með stórum staf inni í setningu er hins vegar sérkenni, t.d. sýningin „Desember fyrir dyrum“)
_H_OUTSIDE = re.compile(r"(?<!\w)(?:norðurþing|þingeyjarsveit|tjörnes|langanes|skútustað|raufarhöfn|kópask)\w*", re.I)  # utan svæðis (auk _OTHER_PLACES)


def _h_norm(t):
    t = (t or "").replace("­", "").lower()
    t = re.sub(r"[„“”\"'’‘«»]", "", t)
    t = re.sub(r"[–—\-/]", " ", t)
    t = re.sub(r"[^\w\s,]", " ", t)
    t = re.sub(r"(?<!\d),|,(?!\d)", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _h_lead(n):
    """Upphaf fréttatexta, eða tómt ef textinn er of stuttur (t.d. bara nafn höfundar)."""
    s = _h_norm(n.get("summary"))
    return s[:HELST_LEAD] if len(s.split()) >= 10 else ""


def _h_features(n):
    """Sérkenni: sérnöfn inni í setningu, skammstafanir (KA, HA) og sjaldgæfar tölur (240, 88,3). Stofn = fyrstu 6 stafir."""
    out = set()
    for part in (n.get("title") or "", n.get("summary") or ""):
        part = part.replace("­", "")
        for sent in re.split(r"(?<=[.!?:])\s+|\s+[–—-]\s+|[„“\"«]", part):
            words = re.findall(r"[\wÁÐÉÍÓÚÝÞÆÖáðéíóúýþæö]+(?:,\d+)?", sent)
            for i, w in enumerate(words):
                if re.fullmatch(r"\d+(?:,\d+)?", w):
                    if (len(w) >= 3 and not re.fullmatch(r"20\d\d", w)) or "," in w:
                        out.add(w)
                elif w.isupper() and 2 <= len(w) <= 5:
                    out.add(w.lower())
                elif i > 0 and w[0].isupper() and len(w) >= 3:
                    st = w.lower()[:6]
                    if not _H_GENERIC.match(st):
                        out.add(st)
    return out


def _h_tokens(n):
    return [w[:5] for w in _h_norm((n.get("title") or "") + " " + (n.get("summary") or "")).split()
            if len(w) > 2 and w not in _H_STOP and not w.isdigit()]


# ---- Regla (d): vegin orðalíkindi fyrirsagnar + útdráttar með íslenskum orðstofnum (2026-12-27, Fjarkinn í Hlíðarfjalli) ----
# Stofn = fyrstu 4 stafir (lyfta/lyftu/lyftunni → „lyft“, Fjarkinn/Fjarkanum → „fjar“). Algeng staða-/svæðisorð fá lítið vægi
# og tvær fréttir parast ALDREI bara af því að þær nefna sama stað: a.m.k. 2 sameiginlegir stofnar sem eru ekki staðir.
_H_PLACE_STEMS = {"akur", "hlíð", "eyja", "norð", "ísla", "skíð", "svæð", "bæja", "bænu", "reyk", "dalv", "sigl", "ólaf",
                  "húsa", "grím", "hrís", "glerá", "miðb", "fjal", "lyst", "hofi"}
# Kveðju- og hátíðarorðalag (jólakveðjur ólíkra félaga eru EKKI sama frétt) – sama lága vægi og staðaorð, telja ekki sem „sterk“
_H_PHRASE_STEMS = {"gleð", "fars", "óska", "ykku", "nýju", "kveð", "hátí", "jóla", "þakk", "liði", "árið", "opnu", "afgr"}
HELST_D_TIERS = ((3, 0.30), (12, 0.38), (24, 0.46))   # (mest klst. á milli frétta, lágmarks-cosine)
HELST_D_MIN = 60          # regla (d) aðeins ef ≥ 60 fréttir eru í 14 daga safninu (annars er orðavægið óáreiðanlegt)
HELST_D_RARE = 3.0        # „sterkur“ stofn: IDF ≥ 3 (sjaldgæft orð, t.d. fjar(kinn), bilu(n)) – ekki staðaorð


def _h_stems(n):
    words = _h_norm((n.get("title") or "") + " " + (n.get("summary") or "")).split()
    return [w[:4] for w in words if len(w) >= 4 and w not in _H_STOP and not w.isdigit()]


def _h_num_feats(n):
    """Tölur sem einkenna frétt (líka tveggja stafa, t.d. „30 skíðamönnum“ / „um 30 manns“), ekki ártöl eða klukka."""
    t = (n.get("title") or "") + " " + (n.get("summary") or "")
    return {x for x in re.findall(r"(?<![\d.,:])(\d{2,4})(?![\d.,:])", t) if not re.fullmatch(r"20\d\d", x)}


def helst_rule_d(a, b, svec, sidf):
    """Skilar ástæðu ef fyrirsögn+útdráttur eru nógu lík miðað við tímann á milli frétta, annars None."""
    if a["source"] == b["source"] or not sidf:
        return None
    gap = abs((a["_d"] - b["_d"]).total_seconds()) / 3600
    need = next((c for h, c in HELST_D_TIERS if gap <= h), None)
    if need is None:
        return None
    va, vb = svec[id(a)], svec[id(b)]
    shared = [t for t in va if t in vb]
    strong = [t for t in shared if t not in _H_PLACE_STEMS and t not in _H_PHRASE_STEMS and sidf.get(t, 0) >= HELST_D_RARE]
    nums = a["_num"] & b["_num"]
    if len(strong) + (1 if nums else 0) < 2:
        return None
    cos = sum(va[t] * vb[t] for t in shared)
    if cos >= need:
        return "orðstofnar cosine %.2f (≤%d klst., %s%s)" % (cos, next(h for h, c in HELST_D_TIERS if gap <= h), ",".join(sorted(strong)[:6]),
                                                          (" +" + ",".join(sorted(nums))) if nums else "")
    return None


def _h_ngrams(s, k=8):
    w = s.split()
    return {" ".join(w[i:i + k]) for i in range(len(w) - k + 1)}


# ---- Meginmál frétta (þrep 2 í pörun) ----
# Skyndiminni frettir_texti.json: slóð → {"d": sótt, "tf": {orðstofn: fjöldi}, "f": [sérkenni], "ng": [kjötkássa 10 orða runa]}.
# TEXTINN SJÁLFUR ER EKKI VISTAÐUR (repo-ið er opinbert) – aðeins það sem samanburðurinn þarf. Misheppnað: {"d", "x": ástæða}.
HELST_TEXT_FILE = "frettir_texti.json"
HELST_TEXT_DAYS = 3
HELST_TEXT_CHARS = 1500
HELST_FETCH_FULL = 40     # mest svo margar nýjar síður í fullri keyrslu
HELST_FETCH_FAST = 10     # … og í hröðu keyrslunni (--frettir)
HELST_CAND_HOURS = 24     # kandídata-par: ólíkar heimildir innan 24 klst.
_JUNK_PARA = re.compile(r"^(?:mest lesið|í beinni|tengdar fréttir|fleiri fréttir|lesa meira|lestu meira|nýjast|deila|auglýsing|athugasemdir)\b", re.I)
_host_last = {}


def article_text(page):
    """Meginmál: <article> með mestum texta (annars allar <p> síðunnar); valmyndir, „mest lesið“ og auglýsingar sleppt. Fyrstu ~1500 stafir."""
    best = []
    for a in re.findall(r"<article\b[^>]*>(.*?)</article>", page, re.S | re.I):
        ps = paras_from_page(a)
        if sum(map(len, ps)) > sum(map(len, best)):
            best = ps
    if sum(map(len, best)) < 300:
        best = paras_from_page(page)
    out = []
    for p in best:
        if _JUNK_PARA.match(p):
            continue
        if len(p) > 200 and not re.search(r"[.!?…]", p):
            continue  # valmynd / listi af tenglum (enginn setningarendir)
        out.append(p)
    return " ".join(out)[:HELST_TEXT_CHARS]


def _h_text_tokens(text):
    return [w[:5] for w in _h_norm(text).split() if len(w) > 2 and w not in _H_STOP and not w.isdigit()]


def _h_text_features(text):
    """Sérkenni meginmáls: sömu og úr fyrirsögn/inngangi + úrslit/stöður (42-34) og raðtölur með nafnorði (15. umferð, 2. sæti)."""
    f = _h_features({"title": "", "summary": text})
    for a, b in re.findall(r"(?<![\d:])(?<!\d[,.])(\d{1,3})\s?[-–]\s?(\d{1,3})(?!\d|[,.:]\d)", text):
        f.add("%s-%s" % (a, b))
    for a, b in re.findall(r"(?<!\d)(\d{1,2})\.\s+(umferð|sæti|sætið|sætinu|deild|leikhluta)", text, re.I):
        f.add("%s.%s" % (a, b.lower()[:4]))
    return f


def text_signature(text):
    import hashlib
    tf = {}
    for t in _h_text_tokens(text):
        tf[t] = tf.get(t, 0) + 1
    words = _h_norm(text).split()
    ng = sorted({hashlib.md5(" ".join(words[i:i + 10]).encode()).hexdigest()[:8] for i in range(len(words) - 9)})
    return {"tf": tf, "f": sorted(_h_text_features(text)), "ng": ng}


def load_text_cache(now=None):
    now = now or datetime.now(timezone.utc)
    try:
        with open(HELST_TEXT_FILE, encoding="utf-8") as f:
            d = json.load(f)
    except Exception:
        return {}
    keep = {}
    for u, e in d.items():
        try:
            if (now - datetime.fromisoformat(e["d"])).total_seconds() <= HELST_TEXT_DAYS * 86400:
                keep[u] = e
        except Exception:
            pass
    return keep


def save_text_cache(cache):
    new = json.dumps(cache, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    try:
        with open(HELST_TEXT_FILE, encoding="utf-8") as f:
            if f.read() == new:
                return
    except Exception:
        pass
    with open(HELST_TEXT_FILE, "w", encoding="utf-8") as f:
        f.write(new)


def fetch_article_signature(url):
    """Sækir frétt (robots.txt + Crawl-delay virt) → undirskrift meginmáls. Villur: {"x": …}; None = netvilla, reynt aftur síðar."""
    if not allowed(url):
        return {"x": "robots"}
    host = urlparse(url).netloc
    rp = _robots.get("%s://%s" % (urlparse(url).scheme, host))
    try:
        gap = max(1.0, float(rp.crawl_delay("AkureyriFrettir") or 1)) if rp else 1.0
    except Exception:
        gap = 1.0
    wait = _host_last.get(host, 0) + gap - time.time()
    if wait > 0:
        time.sleep(wait)
    _host_last[host] = time.time()
    try:
        page = fetch_page(url)
    except urllib.error.HTTPError as e:
        return {"x": "http %d" % e.code}
    except Exception:
        return None
    text = article_text(page)
    if len(text) < 200:
        return {"x": "enginn texti (læst eða tóm síða)"}
    return text_signature(text)


def _article_id(link):
    """Fast númer fréttar í slóð (RÚV: …-hlidarfjalli-496994/, Vísir: /g/20262982598d/…). Sama númer hjá sama miðli = sama frétt, þótt fyrirsögn
    (og þar með slóðin) hafi breyst. None ef ekkert slíkt númer."""
    link = (link or "").strip()
    m = re.search(r"visir\.is/g/(\w{8,})/", link)  # Vísir: /g/20262982598d/<slóð> – númerið helst þótt fyrirsögn breytist
    if m:
        return "visir:" + m.group(1)
    m = re.search(r"-(\d{5,})/?(?:[?#].*)?$", link)
    return m.group(1) if m else None


def same_source_dupes(items, hours=24):
    """Sama frétt tvisvar frá SAMA miðli innan 24 klst. (inngangur ≥ 0,85 líkur eða önnur fyrirsögnin byrjar á hinni):
    aðeins nýjasta útgáfan er geymd (jafn tími → lengri fyrirsögn, þ.e. leiðrétta útgáfan). Skilar (geymdar, [(hent, geymd)])."""
    import difflib

    def dt(x):
        try:
            d = datetime.fromisoformat((x.get("date") or "").replace("Z", "+00:00"))
            return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    order = sorted(items, key=lambda x: (x.get("date") or "", len(x.get("title") or "")), reverse=True)
    kept, gone, by_src = [], [], {}
    for x in order:
        dx, tx, lx = dt(x), _h_norm(x.get("title")), _h_lead(x)
        hit = None
        for y in by_src.get(x.get("source"), []):
            ida = _article_id(x.get("link"))
            if ida and ida == _article_id(y.get("link")):
                hit = y  # sama fréttanúmer í slóð (RÚV) → sama frétt
                break
            dy = dt(y)
            if dx is None or dy is None or abs((dy - dx).total_seconds()) > hours * 3600:
                continue
            ty, ly = _h_norm(y.get("title")), _h_lead(y)
            short, long_ = sorted((tx, ty), key=len)
            # sami inngangur dugar aðeins ef fyrirsagnirnar eiga a.m.k. eitt orð sameiginlegt – miðlar setja stundum
            # rangan inngang á frétt (Kaffið 9.12.: „atNorth og Drift EA í samstarf“ með inngangi jólatónleikafréttar)
            tw = lambda t: {w[:5] for w in t.split() if len(w) > 2 and w not in _H_STOP}
            if (len(short.split()) >= 3 and long_.startswith(short)) or \
                    (lx and ly and tw(tx) & tw(ty) and difflib.SequenceMatcher(None, lx, ly).ratio() >= 0.85):
                hit = y
                break
        if hit is not None:
            gone.append((x, hit))
            if not hit.get("image") and x.get("image"):
                hit["image"] = x["image"]
            continue
        kept.append(x)
        by_src.setdefault(x.get("source"), []).append(x)
    keep_ids = {id(x) for x in kept}
    return [x for x in items if id(x) in keep_ids], gone


def _h_body_same(a, b, sa, sb, idf):
    """Þrep 2: meginmál beggja borið saman. Skilar ástæðu eða None.
    (a) TF-IDF cosine ≥ 0,35; (b) ≥ 5 sameiginleg sérkenni og cosine ≥ 0,20; (c) sameiginleg 10 orða runa."""
    import math

    def v(s):
        w = {t: c * idf.get(t, idf.get("", 1.0)) for t, c in s["tf"].items()}
        n = math.sqrt(sum(x * x for x in w.values())) or 1
        return {t: x / n for t, x in w.items()}
    va, vb = v(sa), v(sb)
    cos = sum(x * vb.get(t, 0) for t, x in va.items())
    shared = set(sa["f"]) & set(sb["f"])
    if cos >= 0.35:
        return "meginmál-cosine %.2f" % cos
    if len(shared) >= 5 and cos >= 0.20:
        return "meginmál: %d sérkenni, cosine %.2f" % (len(shared), cos)
    if set(sa["ng"]) & set(sb["ng"]):
        return "sameiginleg runa (meginmál)"
    return None


def helst_same(a, b, vec):
    """Sama frétt? (a) upphaf fréttatexta næstum eins eða 8 orða runa sameiginleg; (b) ≥ 2 sameiginleg sérkenni OG cosine ≥ 0,45;
    (c) nákvæmlega sama fyrirsögn (≥ 4 orð). Algeng orð tengja aldrei ein og sér. Skilar ástæðu (texta) eða None."""
    import difflib
    if a["source"] == b["source"]:
        return None
    la, lb = a["_lead"], b["_lead"]
    if la and lb:
        r = difflib.SequenceMatcher(None, la, lb).ratio()
        if r >= 0.75:
            return "inngangur %.2f" % r
        # sameiginleg 8 orða runa dugar aðeins ef fréttirnar deila líka sérkenni – annars getur þetta verið staðlað orðalag
        # (t.d. „og þriggja ára áætlun fyrir árin 2028–2030“ í fjárhagsáætlunum ólíkra sveitarfélaga)
        if (a["_ng"] & b["_ng"]) and (a["_feat"] & b["_feat"]):
            return "sameiginleg runa (inngangur)"
    ta, tb = _h_norm(a["title"]), _h_norm(b["title"])
    if ta == tb and len(ta.split()) >= 4:
        return "sama fyrirsögn"
    shared = a["_feat"] & b["_feat"]
    if len(shared) >= 2:
        va, vb = vec[id(a)], vec[id(b)]
        dot = sum(w * vb.get(t, 0) for t, w in va.items())
        # ≥ 4 sameiginleg sérnöfn (ekki bara tölur) er mjög sterkt merki: þá dugar lægra orðavigra-hlutfall
        names = [f for f in shared if not re.fullmatch(r"[\d,]+", f)]
        if dot >= 0.45 or (len(names) >= 4 and dot >= 0.30):
            return "sérkenni %d, cosine %.2f" % (len(shared), dot)
    return None


def _h_is_media(n):
    return n.get("category") in NEWS_MEDIA_CATS or n.get("source") in NEWS_MEDIA_SRC


def _h_pick_title(items):
    """Ein af raunverulegu fyrirsögnunum: án „á morgun“/„í dag“ ef til er, helst frá fréttamiðli, lengsta undir ~90 stöfum."""
    timeless = [n for n in items if not re.search(r"\bá morgun\b|\bí dag\b", n["title"], re.I)] or items
    media = [n for n in timeless if _h_is_media(n)] or timeless
    ok = [n for n in media if len(n["title"]) <= 90] or media
    return max(ok, key=lambda n: len(n["title"]))


def helst_clusters(news, now=None, hours=HELST_HOURS, pool_days=HELST_POOL_DAYS, area=True, texts=None, fetch=None, fetch_limit=0, stats=None):
    """Klasar frétta frá ÓLÍKUM heimildum um sama atburð (union-find). Skilar lista fyrir helst.json.
    Þrep 1: fyrirsögn + inngangur (helst_same). Þrep 2: kandídata-pör (ólíkar heimildir innan 24 klst., ≥ 2 sameiginleg sérkenni)
    sem ná ekki þrepi 1 eru borin saman á meginmáli (texts = skyndiminni slóð → undirskrift; fetch(slóð) sækir mest fetch_limit nýjar)."""
    import math
    now = now or datetime.now(timezone.utc)
    pool = []
    for n in news:
        try:
            d = datetime.fromisoformat((n.get("date") or "").replace("Z", "+00:00"))
        except ValueError:
            continue
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        age = (now - d).total_seconds()
        if _h_is_media(n):
            if hours is not None and age > hours * 3600:
                continue  # fréttir miðla: aðeins síðustu 36 klst.
        elif pool_days is not None and age > pool_days * 86400:
            continue  # upprunaleg tilkynning: allt að viku gömul
        x = dict(n)
        x["_d"], x["_lead"], x["_feat"] = d, _h_lead(n), _h_features(n)
        x["_ng"] = _h_ngrams(x["_lead"])
        x["_num"] = _h_num_feats(n)
        pool.append(x)
    # TF-IDF yfir fréttir tímabilsins (algeng orð fá lágt vægi)
    df = {}
    toks = {}
    for x in pool:
        toks[id(x)] = _h_tokens(x)
        for t in set(toks[id(x)]):
            df[t] = df.get(t, 0) + 1
    N = max(len(pool), 1)
    vec = {}
    for x in pool:
        tf = {}
        for t in toks[id(x)]:
            tf[t] = tf.get(t, 0) + 1
        v = {t: c * math.log((N + 1) / (df[t] + 0.5)) for t, c in tf.items()}
        norm = math.sqrt(sum(w * w for w in v.values())) or 1
        vec[id(x)] = {t: w / norm for t, w in v.items()}
    # Regla (d): stofna-vigrar. Vægi orða (IDF) er reiknað úr ÖLLUM fréttum síðustu 14 daga (stöðugra en bara 36 klst.);
    # staðaorð fá 1/5 vægi. Í litlu safni (< HELST_D_MIN fréttir) er IDF óáreiðanlegt og reglan ekki notuð.
    bg = []
    for n in news:
        try:
            d = datetime.fromisoformat((n.get("date") or "").replace("Z", "+00:00"))
            d = d if d.tzinfo else d.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        if timedelta(0) <= now - d <= timedelta(days=14) or (now - d) < timedelta(0):
            bg.append(n)
    sdf, stoks = {}, {}
    for n in bg:
        for t in set(_h_stems(n)):
            sdf[t] = sdf.get(t, 0) + 1
    NB = max(len(bg), 1)
    sidf = {t: math.log((NB + 1) / (c + 0.5)) for t, c in sdf.items()} if NB >= HELST_D_MIN else {}
    for x in pool:
        stoks[id(x)] = _h_stems(x)
    svec = {}
    for x in pool:
        tf = {}
        for t in stoks[id(x)]:
            tf[t] = tf.get(t, 0) + 1
        v = {t: (1 + math.log(c)) * sidf.get(t, 0.0) * (0.2 if t in _H_PLACE_STEMS or t in _H_PHRASE_STEMS else 1.0) for t, c in tf.items()}
        norm = math.sqrt(sum(w * w for w in v.values())) or 1
        svec[id(x)] = {t: w / norm for t, w in v.items()}
    parent = list(range(len(pool)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    edges, cands = [], []
    for i in range(len(pool)):
        for j in range(i + 1, len(pool)):
            r = helst_same(pool[i], pool[j], vec) or helst_rule_d(pool[i], pool[j], svec, sidf)
            if r:
                parent[find(i)] = find(j)
                edges.append((i, j, r))
            elif pool[i]["source"] != pool[j]["source"] and \
                    abs((pool[i]["_d"] - pool[j]["_d"]).total_seconds()) <= HELST_CAND_HOURS * 3600 and \
                    len(pool[i]["_feat"] & pool[j]["_feat"]) >= 2:
                cands.append((i, j))
    # Þrep 2: meginmál (aðeins fyrir kandídata-pör sem eru ekki þegar í sama klasa)
    fetched = 0
    if texts is not None:
        cands = [(i, j) for i, j in cands if find(i) != find(j)]
        need = []
        for i, j in sorted(cands, key=lambda p: max(pool[p[0]]["_d"], pool[p[1]]["_d"]), reverse=True):
            for k in (i, j):
                l = pool[k]["link"]
                if l not in texts and l not in need:
                    need.append(l)
        if fetch:
            for l in need[:fetch_limit]:
                sig = fetch(l)
                fetched += 1
                if sig is not None:
                    sig["d"] = now.isoformat()
                    texts[l] = sig
        sig = {k: texts.get(x["link"]) for k, x in enumerate(pool)}
        sig = {k: v for k, v in sig.items() if v and "tf" in v}
        if sig:
            df = {}
            for k, x in enumerate(pool):
                for t in (set(sig[k]["tf"]) if k in sig else set(toks[id(x)])):
                    df[t] = df.get(t, 0) + 1
            idf = {t: math.log((N + 1) / (c + 0.5)) for t, c in df.items()}
            idf[""] = math.log((N + 1) / 0.5)
            for i, j in cands:
                if find(i) == find(j) or i not in sig or j not in sig:
                    continue
                r = _h_body_same(pool[i], pool[j], sig[i], sig[j], idf)
                if r:
                    parent[find(i)] = find(j)
                    edges.append((i, j, r))
    if stats is not None:
        stats.update({"kandidatar": len(cands), "sott": fetched})
    groups, why = {}, {}
    for i, x in enumerate(pool):
        groups.setdefault(find(i), []).append(x)
    for i, j, r in edges:
        why.setdefault(find(i), []).append("%s ↔ %s: %s" % (pool[i]["source"], pool[j]["source"], r))
    out = []
    for root, items in groups.items():
        recent = [x for x in items if hours is None or (now - x["_d"]).total_seconds() <= hours * 3600]
        if len({x["source"] for x in recent}) < 2:
            continue  # a.m.k. tvær heimildir hafa fjallað um málið síðustu 36 klst.
        newest = max(x["_d"] for x in items)
        if area:
            txt = " ".join((x["title"] or "") + " " + (x.get("summary") or "") for x in items)
            local = _AK_RE.search(txt) or _AK_SIGNAL.search(txt) or any(not _h_is_media(x) for x in items)
            if not local and any(_OTHER_PLACES.search(x["title"] or "") or _H_OUTSIDE.search(x["title"] or "") for x in items):
                continue  # fjallar eingöngu um annað svæði (t.d. Norðurþing)
        # ein frétt á heimild (sú elsta, þ.e. fyrsta birting hennar)
        per = {}
        for x in sorted(items, key=lambda x: x["_d"]):
            per.setdefault(x["source"], x)
        items = list(per.values())
        orig = [x for x in items if not _h_is_media(x)]
        rest = [x for x in items if _h_is_media(x)]
        ordered = sorted(orig, key=lambda x: x["_d"]) + sorted(rest, key=lambda x: x["_d"])
        t = _h_pick_title(items)
        img = next((x.get("image") for x in ordered if x.get("image")), "")
        out.append({"id": __import__("hashlib").md5("|".join(sorted(x["link"] for x in items)).encode()).hexdigest()[:10],
                    "title": t["title"], "summary": (t.get("summary") or next((x.get("summary") for x in ordered if _h_lead(x)), "")),
                    "image": img, "first": min(x["_d"] for x in items).isoformat(), "last": newest.isoformat(),
                    "score": round(len(items) * 0.5 ** (max(0.0, (now - newest).total_seconds()) / 3600 / HELST_HALFLIFE), 3),
                    "sources": [{"source": x["source"], "title": x["title"], "link": x["link"], "date": x["date"]} for x in ordered],
                    "_why": why.get(root, [])})
    out.sort(key=lambda c: (c["score"], len(c["sources"]), c["last"]), reverse=True)  # mikilvægast fyrst: fleiri heimildir og nýrra
    # stigin breytast með tímanum: aðeins notuð til að raða (og í logginn), ekki vistuð – annars breyttist helst.json í hverri keyrslu
    for c in out:
        c["_score"] = c.pop("score")
    return out


def write_helst(news, fast=False):
    texts = load_text_cache()
    st = {}
    try:
        cl = helst_clusters(news, texts=texts, fetch=fetch_article_signature,
                            fetch_limit=HELST_FETCH_FAST if fast else HELST_FETCH_FULL, stats=st)
    except Exception as e:
        print("X  Helst: villa (%s) – helst.json óbreytt" % e)
        return
    try:
        save_text_cache(texts)
    except Exception as e:
        print("X  %s: tókst ekki að vista (%s)" % (HELST_TEXT_FILE, e))
    print("Helst: %d klasar · %d kandídata-pör · %d síður sóttar (meginmál, %d í skyndiminni)" % (
        len(cl), st.get("kandidatar", 0), st.get("sott", 0), len(texts)))
    for c in cl:
        print("   • %s  [%s]  stig %.2f" % (c["title"][:80], ", ".join(s["source"] for s in c["sources"]), c["_score"]))
        for w in c["_why"]:
            print("       – %s" % w)
    new = json.dumps([{k: v for k, v in c.items() if not k.startswith("_")} for c in cl], ensure_ascii=False, indent=1)
    try:
        with open(HELST_FILE, encoding="utf-8") as f:
            if f.read() == new:
                return
    except Exception:
        pass
    with open(HELST_FILE, "w", encoding="utf-8") as f:
        f.write(new)


def ishokki_prof():
    """Sjálfprófanir: íshokkíúrslit úr fréttum (python frettir.py --prof-ishokki). Engin netumferð."""
    def ev(title, g, d="2026-12-12"):
        return {"title": title, "sport": "Íshokkí", "gender": g, "start": d, "end": d, "teams": ["SA"]}

    def nw(title, summary, d="2026-12-12T19:30:00+00:00", src="Akureyri.net"):
        return {"source": src, "title": title, "summary": summary, "date": d}
    NEWS = [
        nw("SA í yfirburðastöðu eftir fimm marka sigur", "Kvennalið Skautafélags Akureyrar vann öruggan sigur á liði Skautafélags Reykjavíkur í Toppdeildinni í íshokkí í dag. Lokatölur urðu 6-1."),
        nw("Fimm marka tap SA – SR-ingar á toppnum", "Seinni viðureign tvíhöfðans í íshokkí í gær fór ekki eins vel og sú fyrri. Tölurnar urðu þær sömu, en SA Víkingar voru á öfugum enda, töpuðu 1-6 fyrir SR-ingum.", "2026-12-13T11:00:00+00:00"),
        nw("Tveir stórleikir og óvæntur glaðningur í Skautahöllinni – SA tekur á móti SR", "Það verður sannkölluð íshokkíveisla í Skautahöllinni á Akureyri á morgun, laugardaginn 12. desember, þegar bæði kvenna- og karlalið Skautafélags Akureyrar taka á móti SR kl. 16:45 og 19:30.", "2026-12-11T14:19:00+00:00", "Vikudagur"),
    ]
    E = [ev("SA – SR", "Konur"), ev("SA – SR", "Karlar"), ev("SR – SA", "Karlar", "2026-12-05"), ev("SA – SR", "Konur", "2026-12-19")]
    ihi_results_from_news(E, NEWS, date(2026, 12, 14))
    bad = 0
    for e, want in zip(E, ["6–1", "1–6", None, None]):
        if e.get("res") != want:
            bad += 1
            print("VILLA: %s %s %s: fékk %r, átti að vera %r" % (e["start"], e["title"], e["gender"], e.get("res"), want))
    # útileikur: SR – SA, SA vann 4-2 → 2–4
    E2 = [ev("SR – SA", "Karlar", "2026-11-21")]
    ihi_results_from_news(E2, [nw("SA Víkingar sóttu sigur suður", "SA vann SR 4-2 í Laugardalnum í Toppdeild karla í íshokkí.", "2026-11-21T21:00:00+00:00")], date(2026, 12, 14))
    if E2[0].get("res") != "2–4":
        bad += 1
        print("VILLA: útileikur SR – SA átti að fá 2–4, fékk %r" % E2[0].get("res"))
    # tvær fréttir sem stangast á → engin úrslit
    E3 = [ev("SA – SR", "Konur")]
    ihi_results_from_news(E3, NEWS[:1] + [nw("SA-konur unnu SR", "Kvennalið SA vann SR 5-1 í íshokkí.", src="Kaffið")], date(2026, 12, 14))
    if E3[0].get("res"):
        bad += 1
        print("VILLA: fréttir stangast á – engin úrslit áttu að koma, fékk %r" % E3[0].get("res"))
    # ishokki.is: markatala í miðjum leik er EKKI úrslit fyrr en 2,5 klst. eftir upphaf (nema „Leik lokið“)
    def row(score, extra=""):
        return ("<div class='row'><div class='location'>Skautahöllin á Akureyri</div><div class='time'>2. jan 2027 kl.16:45</div>"
                "<p>U20</p><p>SA</p><div class='results'><h4><span>%s</span><span>-</span><span>%s</span></h4>%s</div></div>" % (score[0], score[1], extra))
    for now_, extra, want, txt in [(datetime(2027, 1, 2, 17, 30), "", "", "í miðjum leik (45 mín.)"),
                                  (datetime(2027, 1, 2, 19, 14), "", "", "2 klst. 29 mín. eftir upphaf"),
                                  (datetime(2027, 1, 2, 19, 15), "", "2", "2,5 klst. eftir upphaf"),
                                  (datetime(2027, 1, 2, 18, 40), "<p>Leik lokið</p>", "2", "síðan segir „Leik lokið“"),
                                  (datetime(2027, 1, 2, 16, 0), "", "", "fyrir leik")]:
        g = ishokki_parse(row(("2", "5"), extra), "Karlar", "Toppdeild karla", "x", now=now_)
        got = g[0]["rh"] if g else None
        if got != want:
            bad += 1
            print("VILLA: ishokki.is %s: fékk rh=%r, átti að vera %r" % (txt, got, want))
    # U20 (2027-01-02): útileikur gegn U20-landsliðinu, SA vann 10-2 → 2–10
    E4 = [ev("U20 – SA", "Karlar", "2027-01-02")]
    ihi_results_from_news(E4, [nw("SA Víkingar unnu stórsigur", "SA Víkingar unnu U20-landsliðið 10-2 í Toppdeild karla í íshokkí í kvöld.", "2027-01-02T21:00:00+00:00")], date(2027, 1, 4))
    if E4[0].get("res") != "2–10":
        bad += 1
        print("VILLA: U20 – SA átti að fá 2–10 úr frétt, fékk %r" % E4[0].get("res"))
    # handvirk úrslit: sett ef opinber vantar; opinber gilda ef þau eru til
    man = {("Íshokkí", "Karlar", "2027-01-02", "U20", "SA"): ("2", "10")}
    F1 = [{"sport": "Íshokkí", "gender": "Karlar", "date": "2027-01-02", "home": "U20", "away": "SA", "rh": "", "ra": ""}]
    F2 = [{"sport": "Íshokkí", "gender": "Karlar", "date": "2027-01-02", "home": "U20", "away": "SA", "rh": "3", "ra": "10"}]
    E5 = [ev("U20 – SA", "Karlar", "2027-01-02")]
    apply_handvirk(F1, E5, man)
    apply_handvirk(F2, [], man)
    if (F1[0]["rh"], F1[0]["ra"]) != ("2", "10") or E5[0].get("res") != "2–10" or (F2[0]["rh"], F2[0]["ra"]) != ("3", "10"):
        bad += 1
        print("VILLA: handvirk úrslit: %r %r %r" % (F1[0], E5[0].get("res"), F2[0]))
    print("Sjálfprófanir íshokkíúrslita: %d villur af 13" % bad)
    return 1 if bad else 0


def helst_prof():
    """Sjálfprófanir fyrir „Helst í fréttum“ (python frettir.py --prof-helst). Engin netumferð."""
    def n(src, title, summary, cat="Fréttamiðlar", date="2026-12-12T12:00:00+00:00"):
        return {"source": src, "title": title, "summary": summary, "category": cat, "date": date, "link": "https://x/%s/%s" % (src, abs(hash(title))), "image": ""}
    SA = "Íþróttir"
    D = [
        n("Kaffið", "Jólasýning Listskautadeildar Skautafélags Akureyrar", "Listskautadeild Skautafélags Akureyrar heldur sína árlegu jólasýningu næstkomandi sunnudag, 13. desember klukkan 17.00, undir yfirskriftinni Desember fyrir…"),
        n("Vikudagur", "Jólasýning Listskautadeildar á morgun sunnudaginn 13 des.", "Listskautadeild Skautafélags Akureyrar heldur sína árlegu jólasýningu á morgun sunnudag, 13. desember klukkan 17.00, undir yfirskriftinni Desember fyrir dyrum. Þar stíga iðkendur deildarinnar á svellið og sýna afrakstur æfinga ann"),
        n("Skautafélag Akureyrar", "Jólasýning Listskautadeildar á sunnudaginn", "Listskautadeild Skautafélags Akureyrar heldur sína árlegu jólasýningu næstkomandi sunnudag, 13. desember, klukkan 17.00, undir yfirskriftinni Desember fyrir dyrum. Þar stíga iðkendur deildarinnar á svellið og bjóða upp á glæsilega", SA, "2026-12-09T15:55:00+00:00"),
        n("Akureyri.net", "Listskautasýning: „Desember fyrir dyrum“", "Árleg jólasýning listskautadeildar Skautafélags Akureyrar verður í Skautahöllinni á Akureyri í dag kl. 17. Yfirskrift sýningarinnar er Desember fyrir dyrum. Iðkendur listskatadeildar á öllum aldri stíga á svellið og „bjóða upp á g"),
        n("KA", "Þjálfarateymi kvennaliðs KA klárt - Alli og Anton stýra", "Það eru spennandi tímar framundan hjá nýstofnuðu kvennaliði KA í knattspyrnu en þeir Aðalbjörn Hannesson (Alli) og Anton Orri Sigurbjörnsson munu þjálfa liðið ásamt Nicklas Rulle, markmannsþjálfara, og Gunnlaugi Bjarnar Baldurssyn", SA),
        n("Fótbolti.net", "Svona er þjálfarateymi kvennaliðs KA", "KA hefur kynnt þjálfarateymi nýstofnaðs meistaraflokks kvenna í knattspyrnu fyrir komandi tímabil, en þeir Aðalbjörn Hannesson og Anton Orri Sigurbjörnsson munu stýra liðinu í sameiningu.", SA),
        n("Kaffið", "Þjálfarateymi kvennaliðs KA klárt", "Það eru spennandi tímar framundan hjá nýstofnuðu kvennaliði KA í knattspyrnu en þeir Aðalbjörn Hannesson (Alli) og Anton Orri Sigurbjörnsson munu þjálfa liðið…"),
        n("Akureyri.net", "Aðalbjörn og Anton Orri aðalþjálfarar KA", "Aðalbjörn Hannesson og Anton Orri Sigurbjörnsson hafa verið ráðnir aðalþjálfarar nýstofnaðs kvennaliðs KA í knattspyrnu, Nicklas Rulle, verður markmannsþjálfari og Gunnlaugur Bjarnar Baldursson. Þetta er tilkynnt á vef KA. Þar seg"),
        n("Vísir", "Krefjast svara um framtíð Kristnesspítala", "Stjórn samtakanna Björgum Kristnesspítala segir þögn stjórnvalda um framtíð endurhæfingardeildar á Kristnesspítala óásættanlega. Þau segja áralanga uppbyggingu sérhæfðrar endurhæfingarþjónustu fyrir norðan í hættu. Mygla greindist"),
        n("Kaffið", "„Þögn stjórnvalda um framtíð Kristnesspítala er óásættanleg“", "Yfirlýsing frá stjórn samtakanna Björgum Kristnesspítala Þögn stjórnvalda um framtíð Kristnesspítala er óásættanleg Nú þegar búið er að hætta starfsemi í…"),
        n("Vikudagur", "Þögn stjórnvalda um framtíð Kristnesspítala er óásættanleg", "Nú þegar búið er að hætta starfsemi í Kristnesspítala sem nálgast hundrað ára starfsafmæli sitt, blasir við sú alvarlega staða að áratuga uppbygging sérhæfðrar endurhæfingarþjónustu á Norðurlandi er í hættu og nánast að engu orðin"),
        n("Akureyri.net", "Hildigunnur sviðsstjóri hjá Rauða krossinum", "Hildigunnur Svavarsdóttir, fyrrverandi forstjóri Sjúkrahússins á Akureyri, hefur verið ráðin sviðsstjóri aðgerðasviðs hjá Rauða krossinum á Íslandi og mun hefja störf 1. mars næstkomandi. Starfið var auglýst í lok október og bárus"),
        n("Vikudagur", "Hildigunnur Svavarsdóttir ráðin sviðsstjóri aðgerðasviðs hjá Rauða krossinum", "Hildigunnur Svavarsdóttir hefur verið ráðin sviðsstjóri aðgerðasviðs hjá Rauða krossinum á Íslandi og mun hefja störf 1. mars næstkomandi. Starfið var auglýst í lok október og bárust 52 umsóknir."),
        n("Kaffið", "Hildigunnur ráðin sviðsstjóri hjá Rauða krossinum", "Hildigunnur Svavarsdóttir hefur verið ráðin sviðsstjóri aðgerðasviðs hjá Rauða krossinum á Íslandi og mun hefja störf 1. mars næstkomandi. Starfið var auglýst…"),
        n("Kaffið", "Rafmagnsleysi í Þorpinu og á hluta af Eyrinni", "Víðtæk bilun er í dreifikerfi rafveitu á Akureyri. Bilunin er aðveitustöðinni í Kollugerði, með þeim afleiðingum að rafmagnslaust er í öllu Þorpinu og á hluta…"),
        n("Norðurorka", "Rafmagnsleysi í Þorpinu og á hluta af Eyrinni", "Víðtæk bilun er í dreifikerfi rafveitu á Akureyri. Bilunin er aðveitustöðinni í Kollugerði, með þeim afleiðingum að rafmagnslaust er í öllu Þorpinu og á hluta af Eyrinni. Unnið er að greiningu á biluninni og viðgerð í framhaldinu.", "Bærinn"),
        n("Akureyri.net", "Jólatónleikar Kórs Glerárkirkju í dag", "Jólatónleikar Kórs Glerárkirkju verða í dag, sunnudaginn 13. desember kl. 14.30 í kirkjunni. Einsöngvari er Margrét Árnadóttir og á fiðlu leikur Marika Alavere. „Fjölbreytt dagskrá, kórinn syngur t.d. verk eftir Vivaldi og César F"),
        n("Kaffið", "Jólatónleikar í Möðruvallakirkju", "\"Þann 22. desember kl. 19:00 heldur Bjöllubandið hátíðlega jólatónleika í Möðruvallakirkju í Hörgársveit. Boðið verður uppá léttar veitingar og kakó að lokinni…"),
        n("Akureyri.net", "Árlegir Jólasöngvar í Akureyrarkirkju", "Akureyrarkirkja býður til árlegra Jólasöngva í dag, 13. desember, þriðja sunnudag í aðventu. Tónleikarnir hefjast klukkan 17 og koma þar fram Kór Akureyrarkirkju og Eldri barnakór kirkjunnar. Aðgangur er ókeypis. Á efnisskránni ve"),
        n("Kaffið", "Áfram hækkanir í Norðurþingi", "Hóf hjá öðrum – hækkanir í Norðurþingi Það er óskiljanlegt að meirihluti sveitarstjórnar Norðurþings hafi ákveðið að hækka fasteignagjöld um 4,2% (að…"),
        n("Akureyri.net", "Áfram hækkanir í Norðurþingi", "Ágúst Sigurður Óskarsson"),
    ]
    now = datetime(2026, 12, 13, 12, tzinfo=timezone.utc)
    allc = helst_clusters(D, now=now, hours=None, pool_days=None, area=False)
    shown = helst_clusters(D, now=now, hours=None, pool_days=None, area=True)
    def grp(t, cl):
        return next((c for c in cl if any(s["title"] == t for s in c["sources"])), None)
    bad = 0
    want = [("Jólasýning Listskautadeildar á sunnudaginn", 4), ("Svona er þjálfarateymi kvennaliðs KA", 4),
            ("Krefjast svara um framtíð Kristnesspítala", 3), ("Hildigunnur sviðsstjóri hjá Rauða krossinum", 3),
            ("Rafmagnsleysi í Þorpinu og á hluta af Eyrinni", 2), ("Áfram hækkanir í Norðurþingi", 2)]
    for t, k in want:
        c = grp(t, allc)
        if not c or len(c["sources"]) != k:
            bad += 1
            print("VILLA: „%s“ átti að vera í klasa með %d heimildum, fékk %s" % (t, k, [s["source"] for s in c["sources"]] if c else None))
    # staðlað orðalag í fjárhagsáætlunum tveggja sveitarfélaga má ekki para
    D.append(n("Svalbarðsstrandarhreppur", "Álagningarhlutfall fasteignaskatts á íbúðarhúsnæði lækkar í 0,34%",
               "Sveitarstjórn Svalbarðsstrandarhrepps samþykkti samhljóða fjárhagsáætlun ársins 2027 og þriggja ára áætlun fyrir árin 2028–2030.", "Nærsveitir"))
    D.append(n("Trölli.is", "Fjárhagsáætlun Fjallabyggðar samþykkt með fjórum atkvæðum gegn þremur",
               "Bæjarstjórn Fjallabyggðar samþykkti fjárhagsáætlun sveitarfélagsins fyrir árið 2027, ásamt fjárfestingaáætlun og þriggja ára áætlun fyrir árin 2028–2030, með fj"))
    allc = helst_clusters(D, now=now, hours=None, pool_days=None, area=False)
    for t in ("Jólatónleikar Kórs Glerárkirkju í dag", "Jólatónleikar í Möðruvallakirkju", "Árlegir Jólasöngvar í Akureyrarkirkju",
              "Fjárhagsáætlun Fjallabyggðar samþykkt með fjórum atkvæðum gegn þremur"):
        if grp(t, allc):
            bad += 1
            print("VILLA: „%s“ átti ekki að parast: %s" % (t, [s["title"] for s in grp(t, allc)["sources"]]))
    if grp("Áfram hækkanir í Norðurþingi", shown):
        bad += 1
        print("VILLA: Norðurþing átti ekki að birtast í Helst (utan svæðis)")
    c = grp("Jólasýning Listskautadeildar á sunnudaginn", shown)
    if not c or c["sources"][0]["source"] != "Skautafélag Akureyrar":
        bad += 1
        print("VILLA: upprunaleg heimild (Skautafélag Akureyrar) átti að vera fyrst")
    c = grp("Rafmagnsleysi í Þorpinu og á hluta af Eyrinni", shown)
    if not c or c["sources"][0]["source"] != "Norðurorka":
        bad += 1
        print("VILLA: Norðurorka átti að vera fyrst")
    # ---- Þrep 2: meginmál. Prófgögn = undirskriftir raunverulegra frétta 13.12. (helst_prof_texti.json, enginn texti, ekkert net) ----
    import os
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "helst_prof_texti.json"), encoding="utf-8") as f:
            fx = json.load(f)
    except Exception as e:
        print("VILLA: helst_prof_texti.json vantar (%s)" % e)
        return 1

    def m(key, src, title, summary, date, cat="Fréttamiðlar"):
        x = n(src, title, summary, cat, date)
        x["link"] = "prof:" + key
        return x
    T = [
        m("visir_ka", "Vísir", "KA með stórsigur á Val og lyfti sér upp í annað sæti",
          "Þremur leikjum er lokið í 15. umferð Olís deild karla sem heldur áfram göngu sinni í dag. KA vann öflugan sigur á Val, ÍBV vann HK og Víkingur hafði betur gegn Þór.", "2026-12-13T18:49:16+00:00"),
        m("ruv_ka", "RÚV", "KA tók Val í karphúsið",
          "KA lék á als oddi þegar Valur kom í heimsókn í úrvalsdeild karla í handbolta í dag. Gott gengi Víkings hélt áfram og ÍBV sótti sigur í Kórinn.", "2026-12-13T18:57:13+00:00"),
        m("visir_armann", "Vísir", "Ármann með stórsigur á Þór Akureyri í VÍS bikarkeppni kvenna",
          "Ármann sótti síðasta farseðilinn inn í 8-liða úrslit VÍS bikarkeppni kvenna með 45 stiga sigri á Þór Akureyri í höllinni á Akureyri í dag.", "2026-12-13T20:42:00+00:00"),
        m("aknet_alli", "Akureyri.net", "Aðalbjörn og Anton Orri aðalþjálfarar KA",
          "Aðalbjörn Hannesson og Anton Orri Sigurbjörnsson hafa verið ráðnir aðalþjálfarar nýstofnaðs kvennaliðs KA í knattspyrnu, Nicklas Rulle, verður markmannsþjálfari og Gunnlaugur Bjarnar Baldursson.", "2026-12-13T10:00:00+00:00"),
        m("aknet_gler", "Akureyri.net", "Jólatónleikar Kórs Glerárkirkju í dag",
          "Jólatónleikar Kórs Glerárkirkju verða í dag, sunnudaginn 13. desember kl. 14.30 í kirkjunni. Einsöngvari er Margrét Árnadóttir og á fiðlu leikur Marika Alavere.", "2026-12-13T06:00:00+00:00"),
        m("kaffid_modru", "Kaffið", "Jólatónleikar í Möðruvallakirkju",
          "Þann 22. desember kl. 19:00 heldur Bjöllubandið hátíðlega jólatónleika í Möðruvallakirkju í Hörgársveit. Boðið verður uppá léttar veitingar og kakó að lokinni…", "2026-12-12T20:35:35+00:00"),
    ]
    now2 = datetime(2026, 12, 13, 21, tzinfo=timezone.utc)
    cl0 = helst_clusters(T, now=now2, hours=None, pool_days=None, area=False)  # án meginmáls: KA–Val nær EKKI saman (dæmið)
    cl2 = helst_clusters(T, now=now2, hours=None, pool_days=None, area=False, texts={"prof:" + k: v for k, v in fx.items()})
    if grp("KA tók Val í karphúsið", cl0):
        print("ATH: KA–Val parast nú þegar án meginmáls (prófið reynir þá ekki á þrep 2)")
    c = grp("KA tók Val í karphúsið", cl2)
    if not c or sorted(s["source"] for s in c["sources"]) != ["RÚV", "Vísir"] or \
            "prof:visir_ka" not in [s["link"] for s in c["sources"]]:
        bad += 1
        print("VILLA: KA–Val (Vísir + RÚV) átti að vera klasi, fékk %s" % ([s["title"] for s in c["sources"]] if c else None))
    for t in ("Ármann með stórsigur á Þór Akureyri í VÍS bikarkeppni kvenna", "Aðalbjörn og Anton Orri aðalþjálfarar KA",
              "Jólatónleikar Kórs Glerárkirkju í dag", "Jólatónleikar í Möðruvallakirkju"):
        if grp(t, cl2):
            bad += 1
            print("VILLA: „%s“ átti ekki að parast: %s" % (t, [s["title"] for s in grp(t, cl2)["sources"]]))
    # ---- Sama frétt tvisvar frá sama miðli ----
    V1 = n("Vísir", "KA með stórsigur á Val", "Þremur leikjum er lokið í 14. umferð Olís deild karla sem heldur áfram göngu sinni í dag. KA vann öflugan sigur á Val, ÍBV vann HK og Víkingur hafði betur gegn Þór.", date="2026-12-13T18:49:16+00:00")
    V2 = n("Vísir", "KA með stórsigur á Val og lyfti sér upp í annað sæti", "Þremur leikjum er lokið í 15. umferð Olís deild karla sem heldur áfram göngu sinni í dag. KA vann öflugan sigur á Val, ÍBV vann HK og Víkingur hafði betur gegn Þór.", date="2026-12-13T18:49:16+00:00")
    V3 = n("Vísir", "Ármann með stórsigur á Þór Akureyri í VÍS bikarkeppni kvenna", "Ármann sótti síðasta farseðilinn inn í 8-liða úrslit VÍS bikarkeppni kvenna.", date="2026-12-13T20:42:00+00:00")
    K1 = n("Kaffið", "atNorth og Drift EA í samstarf", "Jólatónleikarnir Hátíðartónar verða haldnir í Akureyrarkirkju 19. desember næstkomandi. Þar býður söngkonan Jónína Björt Gunnarsdóttir gestum að staldra við í…", date="2026-12-09T10:14:27+00:00")
    K2 = n("Kaffið", "Jónína Björt gefur út nýtt lag og boðar til jólatónleika", "Jólatónleikarnir Hátíðartónar verða haldnir í Akureyrarkirkju 19. desember næstkomandi. Þar býður söngkonan Jónína Björt Gunnarsdóttir gestum að staldra við í…", date="2026-12-09T19:27:21+00:00")
    if same_source_dupes([K1, K2])[1]:
        bad += 1
        print("VILLA: Kaffið atNorth / Jónína Björt (sami rangi inngangur, ólík fyrirsögn) mátti ekki sameina")
    kept, gone = same_source_dupes([V3, V1, V2])
    if [x["title"] for x in kept] != [V3["title"], V2["title"]] or len(gone) != 1:
        bad += 1
        print("VILLA: Vísisfréttirnar tvær áttu að verða ein (sú nýjasta/leiðrétta), fékk %s" % [x["title"] for x in kept])
    # ---- Fjarkinn í Hlíðarfjalli 27.12.2026 (raunverulegar fréttir): EINN klasi RÚV + Akureyri.net + Vísir; eldri Hlíðarfjallsfréttir utan,
    #      Hlíðar-klasinn (Akureyri.net + Vikudagur) óbreyttur; RÚV sama númer (496994) tvisvar → ein frétt ----
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "helst_prof_frettir.json"), encoding="utf-8") as f:
            LY = json.load(f)  # allar fréttir 13.–27.12.2026 (fyrirsögn, útdráttur, slóð) – orðavægi reglu (d) þarf raunverulegt safn
    except Exception as e:
        print("VILLA: helst_prof_frettir.json vantar (%s)" % e)
        return 1
    for x in LY:
        x.setdefault("image", "")
    ly_kept, ly_gone = same_source_dupes([dict(x) for x in LY])
    if "Bjarga skíðamönnum úr bilaðri lyftu í Hlíðarfjalli" not in [g[0]["title"] for g in ly_gone] or \
            "Bjarga 30 skíðamönnum úr bilaðri lyftu í Hlíðarfjalli" not in [x["title"] for x in ly_kept]:
        bad += 1
        print("VILLA: RÚV 496994 tvisvar átti að verða ein frétt, hent: %s" % [g[0]["title"] for g in ly_gone])
    if any(g[0]["source"] != g[1]["source"] for g in ly_gone) or len(ly_kept) + len(ly_gone) != len(LY):
        bad += 1
        print("VILLA: aðeins tvítekning hjá SAMA miðli mátti detta út: %s" % [(g[0]["source"], g[0]["title"], g[1]["source"]) for g in ly_gone])
    now3 = datetime(2026, 12, 27, 12, 49, tzinfo=timezone.utc)
    cl3 = helst_clusters(ly_kept, now=now3)
    c = grp("Neyðartæming stendur yfir í Hlíðarfjalli", cl3)
    if not c or sorted({s["source"] for s in c["sources"]}) != ["Akureyri.net", "RÚV", "Vísir"] or len(c["sources"]) != 3:
        bad += 1
        print("VILLA: lyftufréttin átti að verða EINN klasi RÚV + Akureyri.net + Vísir, fékk %s" % ([(s["source"], s["title"]) for s in c["sources"]] if c else None))
    elif cl3[0] is not c:
        bad += 1
        print("VILLA: lyftuklasinn átti að vera efst í Helst, efst var „%s“" % cl3[0]["title"])
    for t in ("Skíðabrekkurnar eru opnar fjóra tíma í dag", "Lokað í Hlíðarfjalli og snjóflóð féll á veg um Ólafsfjarðarmúla", "Hlíðarfjall ræsir lyfturnar"):
        for hh in (None, HELST_HOURS):
            cx = grp(t, helst_clusters(ly_kept, now=now3, hours=hh, pool_days=None if hh is None else HELST_POOL_DAYS))
            if cx and any("Fjark" in s["title"] or "Neyðar" in s["title"] or "Bjarga" in s["title"] for s in cx["sources"]):
                bad += 1
                print("VILLA: „%s“ mátti ekki lenda í lyftuklasanum" % t)
                break
    c = grp("Níu herbergi tekin í notkun á ný á Hlíð", cl3)
    if not c or sorted(s["source"] for s in c["sources"]) != ["Akureyri.net", "Vikudagur"]:
        bad += 1
        print("VILLA: Hlíðar-klasinn (Akureyri.net + Vikudagur) átti að haldast óbreyttur, fékk %s" % ([s["source"] for s in c["sources"]] if c else None))
    print("Sjálfprófanir Helst: %d villur af 27" % bad)
    return 1 if bad else 0


def fm_norm(x):
    """Sama stöðlun og á vefnum (flug.html fmNorm): lágstafir, án kommna/broddstafa, aðeins a-z0-9."""
    import unicodedata
    x = str(x or "").lower().replace("ð", "d").replace("þ", "th").replace("æ", "ae").replace("ø", "o").replace("ł", "l")
    x = "".join(c for c in unicodedata.normalize("NFD", x) if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]", "", x)


def check_flugmyndir(today):
    """Flugmyndir (2027-01-01): hver áfangastaður í flugflipanum á að eiga mynd í flugmyndir.json. Ef ekki: „VANTAR FLUGMYND: <staður>“
    í loggið og í samantekt keyrslunnar á GitHub (vefurinn sýnir varamyndina á meðan). Sama pörun og á vefnum (rithættir, fyrsta orð, skíðaferð)."""
    import os
    fm = _load("flugmyndir.json", None)
    if not fm or not fm.get("stadir"):
        print("VIÐVÖRUN Flugmyndir: flugmyndir.json vantar eða er tóm")
        return []
    S = {k: v for k, v in fm["stadir"].items() if not k.startswith("_")}
    names = {k: {fm_norm(n) for n in [v.get("nafn")] + list(v.get("rithaettir") or [])} for k, v in S.items()}
    t0 = today.isoformat()
    items = (_load("flug.json", []) or []) + (_load("flug_nytt.json", []) or []) + ((_load("ferdir.json", {}) or {}).get("trips") or [])
    missing = []
    for f in items:
        if not isinstance(f, dict):
            continue
        end = f.get("until") if f.get("kind") == "weekly" else (f.get("last") or f.get("start"))
        if not end or str(end) < t0:
            continue
        label = f.get("short") or f.get("to") or ""
        extra = fm_norm((f.get("note") or "") + " " + (f.get("link") or ""))
        if "madonna" in S and re.search(r"madonna|campiglio", extra):
            continue
        full, first = fm_norm(label), fm_norm(re.split(r"[\s,(\-–]+", label)[0] if label else "")
        if not any(full in n or first in n for n in names.values()) and label not in missing:
            missing.append(label)
    for m in missing:
        print("VANTAR FLUGMYND: %s" % m)
    if missing and os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("### VANTAR FLUGMYND\n\n" + "\n".join("- %s (varamyndin sést á meðan)" % m for m in missing) + "\n\n")
    return missing


def run_forbirting(fast):
    """SEO (2026-12-29): raunverulegt efni í HTML síðnanna átta + sitemap.xml (forbirting.py, Chrome headless).
    Full keyrsla: allar síður. Hröð keyrsla: aðeins síður sem eru ekki forbirtar enn (t.d. nýupphlaðnar af Hermanni)."""
    try:
        import os
        import forbirting
        only = None
        if fast:
            only = [p for p in forbirting.PAGES if os.path.exists(p + ".html") and "<!--forbirt-->" not in open(p + ".html", encoding="utf-8").read()]
            if not only:
                return
        forbirting.run(".", None, only)
    except Exception as e:
        print("X  Forbirting: óvænt villa (%s) – síðum ekki breytt" % e)


def main():
    # --frettir: hröð keyrsla (á ~10 mín. fresti) – aðeins fréttir; viðburðir, töflur, ferðir o.fl. eru sótt í fullri keyrslu (á klst. fresti)
    fast = "--frettir" in sys.argv
    t_start = time.time()
    print("Keyrsla: %s" % ("HRÖÐ (bara fréttir)" if fast else "FULL"))
    try:  # fyrri fréttir eru geymdar svo landsmiðlafréttir um Akureyri hverfi ekki
        with open("news.json", encoding="utf-8") as f:
            old = json.load(f)
    except Exception:
        old = []
    n_old = len(old)
    old = [o for o in old if o.get("source") not in REMOVED_SOURCES]
    if len(old) < n_old:
        print("Fréttir miðla sem voru teknir út fjarlægðar: %d (%s)" % (n_old - len(old), ", ".join(sorted(REMOVED_SOURCES))))
    for o in old:
        o.setdefault("category", CAT_BY_SOURCE.get(o.get("source"), "Fréttamiðlar"))
    known = {o["link"]: o.get("image") for o in old}
    by_link = {o["link"]: o for o in old}
    new_count = 0
    try:
        with open("athugad.json", encoding="utf-8") as f:
            checked = json.load(f)
    except Exception:
        checked = {}
    budget0 = budget = DEEP_BUDGET_FAST if fast else DEEP_BUDGET
    unreadable = 0

    nonlocal_sources = {f["name"] for f in FEEDS if not f["local"]}
    # v3 (2026-12-05): RÚV-texti lesinn úr __NEXT_DATA__, útdráttur úr RSS gildir, Norðurland telst með.
    # Fyrri niðurstöður (v2) eru ekki notaðar, svo fréttir sem enn eru í veitunum eru metnar upp á nýtt.
    V = "v3:"
    always, never = load_link_list("alltaf.json"), load_link_list("aldrei.json")
    fetch_status = {}  # miðill -> villa (None = tókst)

    BROWSER_UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
                  "Accept": "application/rss+xml, application/xml, text/xml, */*;q=0.8",
                  "Accept-Language": "is,en;q=0.8"}

    def get_feed(feed):
        # Fyrst venjulega; ef það bregst reynum við aftur með vafra-haus og öðrum slóðum (sumar síður loka á vélmenni)
        url = feed["url"]
        # robots.txt gildir líka um veiturnar (2026-12-18, Hermann): mbl.is svarar robots.txt með 403 til GitHub → telst bann,
        # veitan er ekki sótt. Ef vefurinn opnar aftur kemur hún sjálfkrafa inn.
        if not allowed(url):
            DIAG["veitur"][url] = "robots.txt bannar – ekki sótt"
            return None, "robots.txt bannar aðgang [%s]" % url
        tries = [(url, UA), (url, BROWSER_UA)]
        err = None
        for n, (u, h) in enumerate(tries):
            try:
                req = urllib.request.Request(u, headers=h)
                with OPENER.open(req, timeout=15) as r:
                    items = parse_feed(ET.fromstring(r.read()))
                DIAG["veitur"][url] = "ok, %d fréttir%s" % (len(items), " (aðeins með vafra-haus)" if n else "")
                return items, None
            except Exception as e:
                err = "%s [%s]" % (e, u)
                time.sleep(1)
        DIAG["veitur"][url] = "villa: %s" % str(err)[:200]
        return None, err

    results = pmap(get_feed, FEEDS, workers=8)
    print("Tími: veitur sóttar á %.0f sek." % (time.time() - t_start))

    # Staðbundnir miðlar koma allir inn; landsmiðlar fara í biðröð til yfirlesturs.
    cands = {}
    for feed, (items, err) in zip(FEEDS, results):
        if feed["local"] or feed["name"] not in fetch_status:
            fetch_status[feed["name"]] = err if items is None else None
        if items is None:
            print("X  %s: tókst ekki að sækja (%s)" % (feed["name"], err))
            continue
        kept = []
        for i in items:
            if not (i["link"] and i["title"]):
                continue
            if feed["local"]:
                kept.append(i)
            elif i["link"] not in cands:
                cands[i["link"]] = (i, feed)
        print("OK %s: %d fréttir sóttar%s" % (feed["name"], len(items), "" if feed["local"] else " (bíða yfirlesturs)"))
        for i in kept:
            i["image"] = i["image"] or known.get(i["link"])
            i["source"] = feed["name"]
            i["category"] = feed["cat"]
            i["date"] = i["date"].isoformat() if i["date"] else None
            if i["link"] not in by_link:
                new_count += 1
            by_link[i["link"]] = i

    # Hvað þarf að lesa: fyrst eldri landsmiðlafréttir á síðunni, svo nýjar (með staðarheiti í fyrirsögn/útdrætti fyrst).
    old_nl = [l for l, o in by_link.items() if o.get("source") in nonlocal_sources and V + l not in checked]
    order = sorted(cands.values(), key=lambda c: 0 if about_akureyri(c[0]) else 1)
    todo = []
    for l in old_nl + [c[0]["link"] for c in order if c[0]["link"] not in by_link and V + c[0]["link"] not in checked]:
        if l not in todo:
            todo.append(l)
    for l in todo:
        if not allowed(l):
            _diag_read(l, "robots")
    todo = [l for l in todo if allowed(l)][:budget]
    budget -= len(todo)
    t_read = time.time()
    pre = dict(zip(todo, pmap(read_article_paras, todo, workers=6)))
    print("Tími: %d fréttir lesnar á %.0f sek." % (len(todo), time.time() - t_read))

    # Útdráttur úr RSS fyrir hverja frétt (gildir eins og inngangur þegar greinin er metin)
    summaries = {l: (o.get("summary") or "") for l, o in by_link.items()}
    summaries.update({l: (c[0].get("summary") or "") for l, c in cands.items()})

    def judge_link(link, title):
        if norm_link(link) in never:
            return False
        if norm_link(link) in always:
            return True
        key = V + link
        if key in checked:
            return checked[key]
        paras = pre.get(link)
        if paras is None:  # ekki sótt (tókst ekki eða enginn tími) – reynt aftur næst
            return None
        ok, why = judge_regional(title, paras, summaries.get(link, ""))
        checked[key] = bool(ok)
        print("   %s  %s  [%s]" % ("TEKIN  " if ok else "hafnað ", title[:70], why))
        return bool(ok)

    purged = 0
    for l, o in list(by_link.items()):
        if o.get("source") in nonlocal_sources and judge_link(l, o.get("title", "")) is False:
            del by_link[l]
            purged += 1
    if purged:
        print("Strangari sía: %d eldri fréttir landsmiðla teknar af síðunni" % purged)

    accepted = {}
    for i, feed in order:
        if i["link"] in by_link:
            continue
        if judge_link(i["link"], i["title"]):
            i["image"] = i["image"] or known.get(i["link"])
            i["source"] = feed["name"]
            i["category"] = feed["cat"]
            i["date"] = i["date"].isoformat() if i["date"] else None
            by_link[i["link"]] = i
            new_count += 1
            accepted[feed["name"]] = accepted.get(feed["name"], 0) + 1
    print("Landsmiðlar: %s teknir með í þessari keyrslu" % (accepted or "engin ný frétt"))

    # aldrei.json: slóðir sem eiga aldrei að vera inni (allir miðlar)
    for l in [l for l in by_link if norm_link(l) in never]:
        del by_link[l]
        print("   aldrei.json: tekin út %s" % l)
    # alltaf.json: slóðir sem eiga alltaf að vera inni; ef fréttin er ekki lengur í veitu er hún sótt af síðunni
    have = {norm_link(l) for l in by_link}
    for l in always:
        if l in have or not allowed(l):
            continue
        it = page_item(l)
        if it:
            by_link[it["link"]] = it
            new_count += 1
            print("   alltaf.json: sett inn „%s“ (%s)" % (it["title"][:60], it["source"]))
        else:
            print("X  alltaf.json: gat ekki sótt %s" % l)

    # Viðvörun: staðbundinn miðill án nýrrar fréttar í meira en 3 daga (sést í logga og í midlar.json)
    try:
        write_source_status(by_link, fetch_status)
    except Exception as e:
        print("X  midlar.json: tókst ekki (%s)" % e)

    # Myndir sem vantar eru sóttar samtímis
    noimg = [l for l, o in by_link.items() if not o.get("image")]
    for l, im in zip(noimg, pmap(og_image, noimg, workers=6)):
        by_link[l]["image"] = im
    print("Tími: fréttir tilbúnar á %.0f sek." % (time.time() - t_start))

    try:
        new_count += collect_fotbolti(checked, known, by_link)
    except Exception as e:
        print("X  Fótbolti.net: óvænt villa (%s)" % e)

    with open("athugad.json", "w", encoding="utf-8") as f:
        json.dump(dict(list(checked.items())[-4000:]), f, ensure_ascii=False)
    print("Yfirlestur: %d síður lesnar núna, %d niðurstöður í minni." % (budget0 - budget, len(checked)))

    merged, per_source = [], {}
    age_cut = (date.today() - timedelta(days=MAX_AGE_DAYS)).isoformat()
    dup_seen, dup_removed = {}, 0

    def _norm_link(l):
        l = re.sub(r"^https?://(www\.)?", "", (l or "").strip().lower())
        return re.sub(r"[?#].*$", "", l).rstrip("/")

    def _norm_title(t):
        return re.sub(r"[\W_]+", " ", (t or "").lower()).strip()

    for i in sorted(by_link.values(), key=lambda i: i["date"] or "", reverse=True):
        if i["date"] and i["date"][:10] < age_cut:
            continue
        # Sama frétt tvisvar (t.d. slóðinni breytt eftir að fyrirsögn var lagfærð): geymum nýjustu útgáfuna
        k1, k2 = ("l", _norm_link(i["link"])), ("t", i["source"], _norm_title(i["title"]))
        prev = dup_seen.get(k1) or dup_seen.get(k2)
        if prev is not None:
            if not prev.get("image") and i.get("image"):
                prev["image"] = i["image"]
            dup_removed += 1
            continue
        dup_seen[k1] = dup_seen[k2] = i
        if i["source"] in REMOVED_SOURCES:
            continue
        if i["source"] in nonlocal_sources and not_akureyri(i):
            continue  # gömul frétt sem átti aldrei heima hér
        per_source[i["source"]] = per_source.get(i["source"], 0) + 1
        if per_source[i["source"]] <= MAX_BY_SOURCE.get(i["source"], 30):
            merged.append(i)
    if dup_removed:
        print("Tvítekningar: %d fréttir sama miðils með sömu fyrirsögn/slóð fjarlægðar" % dup_removed)
    # Sama frétt tvisvar frá sama miðli með ólíkri fyrirsögn (t.d. leiðrétt útgáfa): aðeins nýjasta útgáfan
    merged, gone = same_source_dupes(merged)
    for x, y in gone:
        print("Sama frétt tvisvar (%s): „%s“ sameinuð í „%s“ (%s)" % (x["source"], x["title"], y["title"], y["link"]))
    for i in merged:
        i["cats"] = news_cats(i)
    new_json = json.dumps(merged, ensure_ascii=False, indent=2)
    try:
        with open("news.json", encoding="utf-8") as f:
            changed = f.read() != new_json
    except Exception:
        changed = True
    if changed:
        with open("news.json", "w", encoding="utf-8") as f:
            f.write(new_json)
    print("news.json: %s" % ("BREYTT" if changed else "óbreytt (engar nýjar fréttir)"))
    write_helst(merged, fast)  # „Helst í fréttum“ (líka í hröðu keyrslunni)

    if fast:
        # Vefsíðan fær nýju fréttirnar; annað efni kemur úr vistuðum skrám (engar nýjar fyrirspurnir).
        # LOGOS fyllist annars aðeins þegar leikir eru sóttir – án þessa myndi logos.json tapa merkjum liðanna.
        LOGOS.update(_load("logos.json", {}) or {})
        today = datetime.now().date()
        try:
            offers = load_offers(today)
        except Exception:
            offers = []
        try:
            flights = load_flights(today)
        except Exception:
            flights = []
        write_html(merged, _load("events.json", []), offers, _load("standings.json", []), flights, _load("weather.json", None))
        print("Tími alls: %.0f sek." % (time.time() - t_start))
        run_forbirting(fast=True)
        print("Búið (hröð keyrsla). %d fréttir í news.json (%d nýjar)." % (len(merged), new_count))
        return

    def timed(name, fn):
        t0 = time.time()
        try:
            return fn(), None
        except Exception as e:
            return None, e
        finally:
            print("Tími: %s tók %.0f sek." % (name, time.time() - t0))

    # Viðburðir og töflur eru óháð hvort öðru og keyra samtímis
    with ThreadPoolExecutor(max_workers=2) as ex:
        f_ev = ex.submit(timed, "viðburðir", collect_events)
        f_st = ex.submit(timed, "töflur", lambda: collect_standings(datetime.now().date()))
        events, err = f_ev.result()
        if err is not None:
            print("X  Viðburðir: óvænt villa (%s)" % err)
            events = _load("events.json", [])
        stand, err = f_st.result()
        if err is not None:
            print("X  Töflur: óvænt villa (%s)" % err)
            stand = _load("standings.json", [])
    try:  # körfuboltatöflur: sama deildarheiti og leikirnir (úr gögnum KKÍ)
        if fix_kki_names(stand):
            with open("standings.json", "w", encoding="utf-8") as f:
                json.dump(stand, f, ensure_ascii=False, indent=1)
    except Exception as e:
        print("X  KKÍ deildaheiti: %s" % e)
    try:
        offers = load_offers(datetime.now().date())
    except Exception as e:
        print("X  Tilboð: villa (%s)" % e)
        offers = []
    try:
        # Áætlunarflug (easyJet) uppfært sjálfvirkt í flug.json, mest á 3 klst. fresti (aaetlun.py). Ný leið er aldrei birt sjálfkrafa.
        import aaetlun
        aaetlun.run(datetime.now().date())
    except Exception as e:
        print("X  Áætlun: óvænt villa (%s) – flug.json óbreytt" % e)
    try:
        flights = load_flights(datetime.now().date())
    except Exception as e:
        print("X  Flug: villa (%s)" % e)
        flights = []
    try:
        collect_ferdir(datetime.now().date())
    except Exception as e:
        print("X  Ferðir: óvænt villa (%s)" % e)
    try:
        check_flugmyndir(datetime.now().date())
    except Exception as e:
        print("X  Flugmyndir: óvænt villa (%s)" % e)
    write_html(merged, events, offers, stand, flights, load_weather())
    run_forbirting(fast=False)
    print("Tími alls: %.0f sek." % (time.time() - t_start))
    print("Búið. %d fréttir í news.json (%d nýjar). Opnaðu index.html til að sjá þær." % (len(merged), new_count))


if __name__ == "__main__":
    if "--prof-mida" in sys.argv:
        sys.exit(mida_prof())
    if "--prof-matur" in sys.argv:
        sys.exit(matur_prof())
    if "--prof-ishokki" in sys.argv:
        sys.exit(ishokki_prof())
    if "--prof-helst" in sys.argv:
        sys.exit(helst_prof())
    main()
