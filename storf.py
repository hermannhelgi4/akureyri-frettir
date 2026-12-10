#!/usr/bin/env python3
"""Störf: laus störf á Akureyri og í nágrenni (póstnúmer 600–607 og 610 Grenivík).

Heimildir (bætt við 2026-12-10, allar leyfðar í robots.txt; island.is og api.50skills.com hafa ekkert robots.txt):
  Alfreð          alfred.is (sjá neðar)
  Starfatorg      https://island.is/starfatorg – öll störf ríkisins; listinn er í __NEXT_DATA__ síðunnar (ein beiðni), hvert starf með póstnúmeri
  Akureyrarbær    https://api.50skills.com/public/akureyri/jobs/ – sama opna gagnaslóð og síðan akureyri.is/atvinna-og-mannaudur/storf-i-bodi notar
  Vinnumálastofnun  island.is/s/vinnumalastofnun/laus-storf – listinn kemur úr gagnaþjónustu island.is (getGenericListItems, svæði Norðurland eystra);
                  aðeins störf sem nefna Akureyri eða nágrannasveit
Sama starf á fleiri stöðum (sami vinnuveitandi + sama starfsheiti) birtist einu sinni með öllum auglýsingunum (reiturinn "aug").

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

UA = "Mozilla/5.0 (compatible; HjartaAkureyrar-storf/1.0; +https://hermannhelgi4.github.io/akureyri-frettir/)"
HOST = "https://alfred.is"
SITEMAP = HOST + "/sitemap-jobs.xml"
SLEEP = 3.0                 # sekúndur á milli beiðna
MAX_PAGES = 420             # mest þetta margar starfssíður í einni keyrslu (~21 mín.); afgangurinn í næstu keyrslu
POSTNR = set(range(600, 608)) | {610}  # 610 = Grenivík
F_DATA, F_STADA = "storf.json", "storf_stada.json"


def log(*a):
    print(*a, flush=True)


class Net:
    """robots.txt fyrir hvern vef (404 = engar takmarkanir), ein beiðni í einu, SLEEP sek. á milli beiðna á sama vef."""
    def __init__(self):
        self.robots, self.last, self.n = {}, {}, 0

    def allowed(self, url):
        p = urllib.parse.urlparse(url)
        base = p.scheme + "://" + p.netloc
        if base not in self.robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                rp.parse(self._open(base + "/robots.txt").read().decode("utf-8", "replace").splitlines())
            except urllib.error.HTTPError as e:
                rp.parse([] if e.code in (404, 410) else ["User-agent: *", "Disallow: /"])
            except Exception:
                rp = None
            self.robots[base] = rp
        rp = self.robots[base]
        return rp is not None and rp.can_fetch(UA, url)

    def _open(self, url, data=None, headers=None):
        host = urllib.parse.urlparse(url).netloc
        rp = self.robots.get(urllib.parse.urlparse(url).scheme + "://" + host)
        w = self.last.get(host, 0) + max(SLEEP, float((rp and rp.crawl_delay(UA)) or 0)) - time.time()
        if w > 0:
            time.sleep(w)
        self.last[host] = time.time()
        self.n += 1
        h = {"User-Agent": UA}
        h.update(headers or {})
        return urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=40)

    def get(self, url, data=None, headers=None):
        if not self.allowed(url):
            return None, "bannað í robots.txt" if self.robots.get(urllib.parse.urlparse(url).scheme + "://" + urllib.parse.urlparse(url).netloc) else "náði ekki í robots.txt"
        try:
            r = self._open(url, data, headers)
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


# =====================================================================================
# Aðrar heimildir
# =====================================================================================
HEIMILDIR = {
    "alfred": {"nafn": "Alfreð", "url": "https://alfred.is", "kerfi": "alfred.is"},
    "starfatorg": {"nafn": "Starfatorg", "url": "https://island.is/starfatorg", "kerfi": "Ísland.is"},
    "akureyri": {"nafn": "Akureyrarbær", "url": "https://www.akureyri.is/atvinna-og-mannaudur/storf-i-bodi", "kerfi": "50skills"},
    "vmst": {"nafn": "Vinnumálastofnun", "url": "https://island.is/s/vinnumalastofnun/laus-storf", "kerfi": "Ísland.is"},
}
BAER = {600: "Akureyri", 601: "Akureyri", 602: "Akureyri", 603: "Akureyri", 604: "Akureyri", 605: "Akureyri", 606: "Akureyri", 607: "Akureyri", 610: "Grenivík"}
NAGRENNI_RE = re.compile(r"akureyr|eyjafjarðarsveit|hrafnagil|hörgársveit|lónsbakk|svalbarðs|grenivík", re.I)
SAFN_RE = re.compile(r"^\s*(viltu vera á skrá|almenn umsókn|tímabundin afleysingastörf\s*$)", re.I)  # almennar umsóknir, ekki auglýst starf
TEG_50 = {"full_time": "Fullt starf", "part_time": "Hlutastarf", "temporary": "Tímabundið starf", "summer": "Sumarstarf"}


def iso_dmy(s):
    m = re.match(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", s or "")
    return "%s-%02d-%02d" % (m.group(3), int(m.group(2)), int(m.group(1))) if m else None


def fetch_starfatorg(net):
    page, err = net.get("https://island.is/starfatorg")
    if page is None:
        return None, err
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    vac = None
    def find(o):
        nonlocal vac
        if vac is not None:
            return
        if isinstance(o, dict):
            v = o.get("vacancies")
            if isinstance(v, list) and v and isinstance(v[0], dict) and "institutionName" in v[0]:
                vac = v
                return
            for x in o.values():
                find(x)
        elif isinstance(o, list):
            for x in o:
                find(x)
    try:
        find(json.loads(m.group(1)))
    except Exception:
        pass
    if not vac:
        return None, "fann ekki starfalistann á síðunni"
    out = []
    for v in vac:
        pcs = [l.get("postalCode") for l in (v.get("locations") or []) if isinstance(l, dict)]
        pc = next((int(p) for p in pcs if str(p).isdigit() and int(p) in POSTNR), None)
        if not pc or SAFN_RE.search(v.get("title") or ""):
            continue
        adr = (v.get("address") or "").strip()
        out.append({"t": (v.get("title") or "").strip(), "f": (v.get("institutionName") or "").strip(),
                    "logo": v["logoUrl"] if str(v.get("logoUrl") or "").startswith("https://") else "",
                    "a": ("%s, %d %s" % (adr, pc, BAER[pc])) if adr else "%d %s" % (pc, BAER[pc]), "teg": [],
                    "birt": iso_dmy(v.get("applicationDeadlineFrom")), "frestur": iso_dmy(v.get("applicationDeadlineTo")),
                    "url": "https://island.is/starfatorg/" + v["id"], "h": "starfatorg"})
    return out, None


def fetch_akureyri(net):
    txt, err = net.get("https://api.50skills.com/public/akureyri/jobs/")
    if txt is None:
        return None, err
    try:
        jobs = json.loads(txt)
    except Exception:
        return None, "ógilt svar"
    out = []
    for j in jobs if isinstance(jobs, list) else []:
        L = [x for x in (j.get("languages") or []) if x.get("language") == "is"] or (j.get("languages") or [{}])
        t = (L[0].get("title") or "").strip()
        if not t or SAFN_RE.search(t) or not str(j.get("url") or "").startswith("https://"):
            continue
        out.append({"t": t, "f": "Akureyrarbær", "logo": "", "a": "Akureyri", "teg": [TEG_50[j["status"]]] if j.get("status") in TEG_50 else [],
                    "birt": None, "frestur": (j.get("deadline") or "")[:10] or None, "url": j["url"], "h": "akureyri"})
    return out, None


VMST_LIST = "2JaZ1n1FDssBF7MskxfPDq"  # „Laus störf“-listinn á síðu Vinnumálastofnunar á island.is
VMST_Q = ("query($input: GetGenericListItemsInput!){getGenericListItems(input:$input){total items{title slug date "
          "cardIntro{__typename ... on Html{document}} content{__typename ... on Html{document}}}}}")


def fetch_vmst(net):
    out, page = [], 1
    while page <= 5:
        body = json.dumps({"query": VMST_Q, "variables": {"input": {"genericListId": VMST_LIST, "lang": "is", "page": page, "size": 100,
                           "tags": ["nordurland-eystra"], "tagGroups": {"svaedi": ["nordurland-eystra"]}}}}).encode()
        txt, err = net.get("https://island.is/api/graphql", body, {"Content-Type": "application/json"})
        if txt is None:
            return None, err
        try:
            g = json.loads(txt)["data"]["getGenericListItems"]
        except Exception:
            return None, "ógilt svar"
        for it in g.get("items") or []:
            full = it.get("title", "") + " " + " ".join(re.findall(r'"value":\s*"([^"]*)"', json.dumps(it, ensure_ascii=False)))
            if not NAGRENNI_RE.search(full) or SAFN_RE.search(it.get("title") or ""):
                continue
            t = it.get("title", "").strip()
            fy = ""
            if " - " in t:  # „Skipstjóri í hvalaskoðun - Norðursigling hf.“
                t, fy = [x.strip() for x in t.rsplit(" - ", 1)]
            out.append({"t": t, "f": fy, "logo": "", "a": "Akureyri" if re.search(r"akureyr", full, re.I) else "", "teg": [],
                        "birt": None, "frestur": None, "url": "https://island.is/s/vinnumalastofnun/laus-storf/" + it["slug"], "h": "vmst"})
        if page * 100 >= (g.get("total") or 0):
            break
        page += 1
    return out, None


def fyrir_lykil(s):
    s = (s or "").lower()
    s = re.sub(r"\b(ehf|hf|ohf|sf|slf)\.?", "", s)
    s = {"akureyri": "akureyrarbær", "akureyrarbær": "akureyrarbær"}.get(s.strip(), s)
    return re.sub(r"[^0-9a-záðéíóúýþæö]", "", s)


def titil_lykill(t):
    return re.sub(r"[^0-9a-záðéíóúýþæö]", "", (t or "").lower())


def sameina(rows):
    """Eitt starf á vinnuveitanda + starfsheiti (líka nær eins starfsheiti hjá sama vinnuveitanda). Alfreð fyrst."""
    import difflib
    out = []
    for r in rows:
        k = (fyrir_lykil(r["f"]), titil_lykill(r["t"]))
        hit = None
        for o in out:
            if o["_k"][0] != k[0] or not k[0]:
                continue
            if o["_k"][1] == k[1] or difflib.SequenceMatcher(None, o["_k"][1], k[1]).ratio() >= 0.9:
                hit = o
                break
        if hit:
            if not any(a["h"] == r["h"] for a in hit["aug"]):
                hit["aug"].append({"h": r["h"], "url": r["url"]})
            for f in ("frestur", "birt", "logo", "a"):
                if not hit.get(f) and r.get(f):
                    hit[f] = r[f]
            if not hit.get("teg") and r.get("teg"):
                hit["teg"] = r["teg"]
            continue
        x = dict(r)
        x["_k"] = k
        x["aug"] = [{"h": r["h"], "url": r["url"]}]
        out.append(x)
    # merki: sama vinnuveitanda-merki á öll störf hans (t.d. Akureyrarbær – merkið kemur af Alfreð)
    logos = {}
    for x in out:
        if x.get("logo"):
            logos.setdefault(x["_k"][0], x["logo"])
    for x in out:
        if not x.get("logo") and logos.get(x["_k"][0]):
            x["logo"] = logos[x["_k"][0]]
    for x in out:
        x.pop("_k", None)
        x.pop("h", None)
        if fyrir_lykil(x["f"]) == "akureyrarbær":
            x["f"] = "Akureyrarbær"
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


def run_alfred(net, stada):
    """Alfreð: skilar (listi af störfum á svæðinu, villa)."""
    known = stada.setdefault("storf", {})   # slóð → {"lm": lastmod, "ak": bool, "r": færsla ef á svæðinu}
    xml, err = net.get(SITEMAP)
    if xml is None:
        return None, "listi Alfreðs náðist ekki (%s)" % err
    sm = sitemap(xml)
    if len(sm) < 20 or (stada.get("fjoldi") and len(sm) < stada["fjoldi"] / 2):
        return None, "listinn hefur aðeins %d störf (síðast %s)" % (len(sm), stada.get("fjoldi"))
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
            known[s] = {"lm": sm[s], "ak": False}
        for slug, ak, r in found:
            if slug in sm and (slug == s or slug not in known or known[slug].get("lm") != sm[slug]):
                known[slug] = {"lm": sm[slug], "ak": ak}
                if ak:
                    known[slug]["r"] = r
    if sott and villur > sott / 2:
        return None, "%d af %d starfssíðum brugðust" % (villur, sott)
    stada["fjoldi"] = len(sm)
    out = []
    for s, v in known.items():
        if v.get("ak") and v.get("r"):
            r = dict(v["r"])
            if r.pop("utrunnid", False) or r.pop("almenn", False):
                continue
            r.pop("fjarvinna", None)
            r["url"] = HOST + "/starf/" + r.pop("slug")
            r["h"] = "alfred"
            out.append(r)
    return out, None


def run(net):
    stada = load(F_STADA, {}) or {}
    sidast = stada.setdefault("sidast", {})   # síðasti góði listi hverrar heimildar (ef heimild bilar)
    today = datetime.now(timezone.utc).date().isoformat()
    rows, villur, fjoldi = [], [], {}
    for h, fn in (("alfred", lambda: run_alfred(net, stada)), ("starfatorg", lambda: fetch_starfatorg(net)),
                  ("akureyri", lambda: fetch_akureyri(net)), ("vmst", lambda: fetch_vmst(net))):
        log("== %s" % HEIMILDIR[h]["nafn"])
        try:
            res, err = fn()
        except Exception as e:
            res, err = None, "óvænt villa: %s" % str(e)[:120]
        old = sidast.get(h) or []
        if res is None:
            villur.append("%s: %s" % (HEIMILDIR[h]["nafn"], err))
            log("  X VILLA: %s – held %d störfum frá síðustu keyrslu" % (err, len(old)))
            res = old
        else:
            sidast[h] = res
        fjoldi[h] = len(res)
        log("  %d störf á svæðinu" % len(res))
        rows += res
    if all(not sidast.get(h) for h in HEIMILDIR) and villur:
        log("X  Engin heimild skilaði störfum – storf.json óbreytt")
        return 1
    rows = [r for r in rows if not r.get("frestur") or r["frestur"] >= today]
    storf = sameina(rows)
    # birt: þegar starfið sást fyrst, ef heimildin gefur ekki birtingardag
    fyrsta = "sed" not in stada  # fyrsta keyrsla: störf sem voru þegar til teljast ekki ný
    sed = stada.setdefault("sed", {})
    live = set()
    for r in storf:
        k = r["aug"][0]["url"]
        live.add(k)
        sed.setdefault(k, "" if fyrsta else today)
        if not r.get("birt"):
            r["birt"] = sed[k] or None
    for k in list(sed):
        if k not in live:
            del sed[k]
    storf.sort(key=lambda r: (r["birt"] or "", r["url"]), reverse=True)
    save(F_DATA, {"heimildir": HEIMILDIR, "storf": storf})
    save(F_STADA, stada)
    fleiri = sum(1 for r in storf if len(r["aug"]) > 1)
    log("\nStörf á svæðinu: %d (%s) · auglýst á fleiri en einum stað: %d · beiðnir: %d"
        % (len(storf), ", ".join("%s %d" % (HEIMILDIR[h]["nafn"], n) for h, n in fjoldi.items()), fleiri, net.n))
    for v in villur:
        log("VILLA " + v)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("# Störf\n\n" + "".join("- %s: %d\n" % (HEIMILDIR[h]["nafn"], n) for h, n in fjoldi.items())
                    + "- Eftir sameiningu: %d\n" % len(storf) + "".join("\n**VILLA:** %s\n" % v for v in villur))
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
