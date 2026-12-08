#!/usr/bin/env python3
"""Störf: laus störf á Akureyri (póstnúmer 600–607) af Alfreð (alfred.is).

Keyrt tvisvar á dag í GitHub Actions („Uppfæra störf“, .github/workflows/storf.yml).

robots.txt hjá alfred.is BANNAR síun í slóð (zips=, cat=, tags=, jobtypes=) og /api/. Það er aldrei notað.
Leyfða leiðin:
  1) https://alfred.is/sitemap-jobs.xml  – listi yfir öll auglýst störf (slóð + lastmod)
  2) https://alfred.is/starf/<slóð>       – síða starfsins; gögnin eru í __NEXT_DATA__ (heimilisfang með póstnúmeri).
     Hver síða hefur líka ~12 „svipuð störf“ með sömu gögnum; þau eru skráð líka, svo færri síður þarf að sækja.
Síða er aðeins sótt fyrir störf sem við vitum ekki enn hvar eru (ný störf, eða lastmod breyttist).
Störf sem hverfa af listanum, eru útrunnin eða umsóknarfrestur liðinn detta út.

Öryggi: ef listinn næst ekki, eða er innan við helmingur af síðasta lista, er ekkert uppfært.
Skrár (rót repo-sins): storf.json (vefurinn les hana), storf_stada.json (innri staða: hvar hvert starf er).
Prófun án nets: python3 storf.py --prof
"""
import html, json, os, re, sys, time
import urllib.error, urllib.parse, urllib.request, urllib.robotparser
from datetime import datetime, timezone

UA = "Mozilla/5.0 (compatible; Akureyrarbladid-storf/1.0; +https://hermannhelgi4.github.io/akureyri-frettir/)"
HOST = "https://alfred.is"
SITEMAP = HOST + "/sitemap-jobs.xml"
SLEEP = 3.0                 # sekúndur á milli beiðna
MAX_PAGES = 420             # mest þetta margar starfssíður í einni keyrslu (~21 mín.); afgangurinn í næstu keyrslu
POSTNR = range(600, 608)
F_DATA, F_STADA = "storf.json", "storf_stada.json"


def log(*a):
    print(*a, flush=True)


class Net:
    def __init__(self):
        self.rp, self.last, self.n = None, 0, 0

    def allowed(self, url):
        if self.rp is None:
            rp = urllib.robotparser.RobotFileParser()
            try:
                rp.parse(self._open(HOST + "/robots.txt").read().decode("utf-8", "replace").splitlines())
            except Exception:
                return False
            self.rp = rp
        return self.rp.can_fetch(UA, url)

    def _open(self, url):
        w = self.last + max(SLEEP, float((self.rp and self.rp.crawl_delay(UA)) or 0)) - time.time()
        if w > 0:
            time.sleep(w)
        self.last = time.time()
        self.n += 1
        return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=40)

    def get(self, url):
        if not self.allowed(url):
            return None, "bannað í robots.txt" if self.rp else "náði ekki í robots.txt"
        try:
            r = self._open(url)
            return r.read().decode(r.headers.get_content_charset() or "utf-8", "replace"), None
        except urllib.error.HTTPError as e:
            return None, "HTTP %s" % e.code
        except Exception as e:
            return None, str(e)[:120]


def sitemap(xml):
    """{slóð: lastmod} fyrir öll störf."""
    out = {}
    for m in re.finditer(r"<url>(.*?)</url>", xml, re.S):
        loc = re.search(r"<loc>\s*https://alfred\.is/starf/([^<\s]+)\s*</loc>", m.group(1))
        lm = re.search(r"<lastmod>\s*([^<\s]+)\s*</lastmod>", m.group(1))
        if loc:
            out[html.unescape(loc.group(1))] = lm.group(1) if lm else ""
    return out


def postnumer(job):
    pns = set()
    for a in (job.get("addresses") or []) + ([job["address"]] if isinstance(job.get("address"), dict) else []):
        pc = str((a or {}).get("postalCode") or "")
        if not pc:
            m = re.search(r"\b(\d{3})\b", (a or {}).get("formatted") or "")
            pc = m.group(1) if m else ""
        if pc.isdigit():
            pns.add(int(pc))
    return pns


def ak_address(job):
    """Fyrsta heimilisfang starfsins í 600–607 (lagað: „Norðurslóð 202123, 600 Akureyri“ → „Norðurslóð, 600 Akureyri“)."""
    for a in (job.get("addresses") or []) + ([job["address"]] if isinstance(job.get("address"), dict) else []):
        if postnumer({"addresses": [a]}) & set(POSTNR):
            f = (a.get("formatted") or "").strip()
            return re.sub(r"\s+\d{5,}(?=,|$)", "", f)  # innra auðkenni staðar sem Alfreð skeytir stundum aftan við götuna
    return ""


def record(job):
    """Starf úr __NEXT_DATA__ (aðalstarf eða „svipað starf“) → (er á Akureyri, færsla)."""
    pns = postnumer(job)
    ak = bool(pns & set(POSTNR))
    brand = job.get("brand") or {}
    r = {"slug": job.get("slug"), "t": (job.get("title") or "").strip(), "f": (brand.get("name") or "").strip(),
         "logo": brand.get("logo") if str(brand.get("logo") or "").startswith("https://") else "",
         "a": ak_address(job), "teg": [x for x in (job.get("jobTypes") or ([job["jobType"]] if job.get("jobType") else [])) if x],
         "birt": (job.get("published") or "")[:10], "frestur": (job.get("deadline") or "")[:10] or None,
         "utrunnid": bool(job.get("expired")), "almenn": bool(job.get("generalApplication")) or (job.get("title") or "").strip().lower().startswith("almenn umsókn"),
         "fjarvinna": False}
    return ak, r


def parse_page(page):
    """Starfssíða → listi af (slóð, á Akureyri, færsla) fyrir starfið sjálft og svipuð störf."""
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    if not m:
        return []
    try:
        pp = json.loads(m.group(1))["props"]["pageProps"]
    except Exception:
        return []
    jobs = []
    main = ((pp.get("initialJobData") or {}).get("job")) or None
    if main:
        jobs.append(main)
    for k in ("initialSimilar", "initialOther"):
        jobs += ((pp.get(k) or {}).get("jobs")) or []
    out = []
    for j in jobs:
        if isinstance(j, dict) and j.get("slug"):
            ak, r = record(j)
            out.append((j["slug"], ak, r))
    return out


def load(fn, default):
    try:
        with open(fn, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save(fn, data):
    tmp = fn + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, fn)


def run(net):
    stada = load(F_STADA, {}) or {}
    known = stada.setdefault("storf", {})   # slóð → {"lm": lastmod, "ak": bool, "r": færsla ef á Akureyri}
    xml, err = net.get(SITEMAP)
    if xml is None:
        log("X  VILLA: listi Alfreðs náðist ekki (%s) – ekkert uppfært" % err)
        return 1
    sm = sitemap(xml)
    if len(sm) < 20 or (stada.get("fjoldi") and len(sm) < stada["fjoldi"] / 2):
        log("X  VILLA: listinn hefur aðeins %d störf (síðast %s) – ekkert uppfært" % (len(sm), stada.get("fjoldi")))
        return 1
    # störf sem eru horfin af listanum
    for s in list(known):
        if s not in sm:
            del known[s]
    todo = [s for s, lm in sm.items() if s not in known or (lm and known[s].get("lm") != lm)]
    log("Alfreð: %d störf á listanum, %d óþekkt eða breytt" % (len(sm), len(todo)))
    sott, villur = 0, 0
    for s in todo:
        if s in known and known[s].get("lm") == sm[s]:
            continue  # fannst sem „svipað starf“ á annarri síðu í þessari keyrslu
        if sott >= MAX_PAGES:
            log("  hámarki náð (%d síður) – afgangurinn í næstu keyrslu" % MAX_PAGES)
            break
        page, e = net.get(HOST + "/starf/" + urllib.parse.quote(s))
        sott += 1
        if page is None:
            villur += 1
            if e == "HTTP 404":
                known[s] = {"lm": sm[s], "ak": False}
            continue
        found = parse_page(page)
        if not any(x[0] == s for x in found):
            known[s] = {"lm": sm[s], "ak": False}  # síðan hafði engin gögn (t.d. lokað starf)
        for slug, ak, r in found:
            if slug in sm and (slug == s or slug not in known or known[slug].get("lm") != sm[slug]):
                known[slug] = {"lm": sm[slug], "ak": ak}
                if ak:
                    known[slug]["r"] = r
    if sott and villur > sott / 2:
        log("X  VILLA: %d af %d starfssíðum brugðust – ekkert uppfært" % (villur, sott))
        return 1
    today = datetime.now(timezone.utc).date().isoformat()
    storf = [dict(v["r"]) for s, v in known.items() if v.get("ak") and v.get("r")]
    storf = [r for r in storf if not r["utrunnid"] and not r["almenn"] and (not r["frestur"] or r["frestur"] >= today)]
    for r in storf:
        r.pop("utrunnid", None)
        r.pop("almenn", None)
        r.pop("fjarvinna", None)
        r["url"] = HOST + "/starf/" + r["slug"]
    storf.sort(key=lambda r: (r["birt"] or "", r["slug"]), reverse=True)
    stada["fjoldi"] = len(sm)
    save(F_DATA, {"heimild": {"nafn": "Alfreð", "url": HOST}, "storf": storf})
    save(F_STADA, stada)
    log("Störf á Akureyri: %d · síður sóttar: %d · beiðnir alls: %d · óþekkt eftir: %d"
        % (len(storf), sott, net.n, sum(1 for s in sm if s not in known)))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("# Störf\n\n- Á lista Alfreðs: %d\n- Á Akureyri: %d\n- Síður sóttar: %d\n" % (len(sm), len(storf), sott))
    return 0


def selftest():
    bad = 0
    xml = "<urlset><url><loc>https://alfred.is/starf/a-b</loc><lastmod>2026-12-01T00:00:00Z</lastmod></url><url><loc>https://alfred.is/starf/c</loc></url></urlset>"
    if sitemap(xml) != {"a-b": "2026-12-01T00:00:00Z", "c": ""}:
        bad += 1
        print("VILLA sitemap", sitemap(xml))
    j = {"slug": "x", "title": "Kokkur", "brand": {"name": "Greifinn", "logo": "https://images.alfred.is/logo/a.png"}, "jobTypes": ["Fullt starf"],
         "published": "2026-12-01T00:00:00Z", "deadline": "2026-12-20T23:59:59Z",
         "addresses": [{"formatted": "Glerárgata 20, 600 Akureyri", "postalCode": "600"}, {"formatted": "Laugavegur 1, 101 Reykjavík", "postalCode": "101"}]}
    ak, r = record(j)
    if not ak or r["a"] != "Glerárgata 20, 600 Akureyri" or r["frestur"] != "2026-12-20" or r["f"] != "Greifinn":
        bad += 1
        print("VILLA record", ak, r)
    ak2, _ = record({"slug": "y", "title": "T", "address": {"formatted": "Bíldshöfði 6, 110 Reykjavík", "postalCode": "110"}})
    ak3, r3 = record({"slug": "z", "title": "Almenn umsókn", "addresses": [{"formatted": "Hafnarstræti 1, 603 Akureyri"}]})
    if ak2 or not ak3 or not r3["almenn"]:
        bad += 1
        print("VILLA record 2", ak2, ak3, r3)
    print("Sjálfprófanir: %d villur af 3" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    if "--prof" in sys.argv:
        sys.exit(selftest())
    sys.exit(run(Net()))
