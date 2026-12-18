#!/usr/bin/env python3
"""Fasteignir: eignir til sölu á Akureyri (póstnúmer 600–607) úr söluskrám þriggja fasteignasala.

Keyrt tvisvar á dag í GitHub Actions („Uppfæra fasteignir“, .github/workflows/fasteignir.yml).

Heimildir: söluskrár fasteignasalanna sjálfra, og fasteignavefur Vísis fyrir allar aðrar sölur (bætt við 2026-12-10, sjá „Vísir“ neðar):
  Byggð          https://www.byggd.is/soluskra
  Kasa           https://www.kasafasteignir.is/soluskra
  FS fasteignir  https://www.fsfasteignir.is/soluskra
Eignaver (eignaver.is) og Hvammur (vefurinn kaupa.is) bættust við 2026-12-07. Allir keyra á sama kerfi (WebEd Pro). Forsíða söluskrárinnar sýnir aðeins nýjustu eignirnar (30 / 120), svo listinn er
sóttur með leitarformi söluskrárinnar (póstnúmer 600–607; eitt POST → ein niðurstöðusíða). Byggð sýnir mest 100 í einni leit:
ef leitin finnur fleiri er henni skipt eftir póstnúmerum.

Virðir robots.txt, skýrt User-Agent, ein beiðni í einu og bil á milli beiðna (SLEEP sek.).
Eignasíður (/soluskra/eign/<nr>) eru aðeins sóttar fyrir NÝJAR eignir, til að finna forsíðumyndina (slóðin ein er vistuð,
myndin sjálf er aldrei sótt eða afrituð; vefurinn sýnir hana beint af vef söluaðilans).

Öryggi: ef sókn frá einum vef bilar eða skilar færri en helmingi eigna miðað við síðast, haldast fyrri eignir þess vefs og villa
fer í loggið. Ef allir vefir bila er fasteignir.json ekki skrifuð.

Skrár (rót repo-sins): fasteignir.json (vefurinn les hana), fasteignir_stada.json (innri staða: eignir hvers vefs, myndaslóðir).
Prófun án nets: python3 fasteignir.py --prof
"""
import html, json, os, re, sys, time
import http.cookiejar, urllib.error, urllib.parse, urllib.request, urllib.robotparser

UA = "Mozilla/5.0 (compatible; HjartaAkureyrar-fasteignir/1.0; +https://hermannhelgi4.github.io/akureyri-frettir/)"
SLEEP = 3.0                      # sekúndur á milli beiðna á sama vef
POSTNR = range(600, 608)         # 600–607
F_DATA, F_STADA = "fasteignir.json", "fasteignir_stada.json"
MYNDIR = True                    # False = engar myndaslóðir sóttar (vefurinn hefur líka sína eigin stillingu)
MYND_STAERD = {"byggd": "870x534", "kasa": "560x420", "fs": "560x420", "eignaver": "560x420", "kaupa": "560x420"}  # stærðir sem vefirnir nota sjálfir

SITES = {
    "byggd": {"nafn": "Byggð", "host": "https://www.byggd.is", "snid": "byggd"},
    "kasa": {"nafn": "Kasa", "host": "https://www.kasafasteignir.is", "snid": "card"},
    "fs": {"nafn": "FS fasteignir", "host": "https://www.fsfasteignir.is", "snid": "card"},
    "eignaver": {"nafn": "Eignaver", "host": "https://www.eignaver.is", "snid": "openhouse"},
    "kaupa": {"nafn": "Hvammur", "host": "https://www.kaupa.is", "snid": "card"},  # fasteignasalan Hvammur, vefurinn heitir kaupa.is
}
HERB_SITES = {"byggd", "eignaver"}  # sölur sem merkja herbergjafjöldann skýrt (Kasa/FS/Hvammur sýna þrjár tölur með táknum)

TEGUNDIR = {  # tegund á söluvef → tegund á okkar vef
    "fjölbýli": "Fjölbýli", "fjölbýlishús": "Fjölbýli", "íbúð": "Fjölbýli", "nýbygging": "Fjölbýli",
    "einbýli": "Einbýli", "einbýlishús": "Einbýli",
    "raðhús": "Raðhús", "parhús": "Parhús",
    "hæð": "Hæð", "sérhæð": "Hæð", "tvíbýli": "Hæð", "hæðir": "Hæð",
    "sumarhús": "Sumarhús", "sumarbústaður": "Sumarhús",
    "atvinnuhús": "Atvinnuhúsnæði", "atvinn.": "Atvinnuhúsnæði", "atvinn": "Atvinnuhúsnæði", "atvinnuhúsnæði": "Atvinnuhúsnæði", "lager - iðnaðarhúsnæði": "Atvinnuhúsnæði",
    "verslunarhúsnæði": "Atvinnuhúsnæði", "skrifstofuhúsnæði": "Atvinnuhúsnæði", "hesthús": "Atvinnuhúsnæði",
    "lóð": "Lóð", "lóðir": "Lóð", "jörð": "Lóð", "jörð/lóð": "Lóð", "raðhús/parhús": "Raðhús",  # síðustu tvö: tegundir Vísis
}


def log(*a):
    print(*a, flush=True)


# =====================================================================================
# Net: robots.txt, ein beiðni í einu, bil á milli
# =====================================================================================
class Net:
    def __init__(self):
        self.robots, self.last = {}, {}
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.n = 0

    def allowed(self, url):
        p = urllib.parse.urlparse(url)
        base = p.scheme + "://" + p.netloc
        if base not in self.robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                txt = self._open(base + "/robots.txt").read().decode("utf-8", "replace")
                rp.parse(txt.splitlines())
            except urllib.error.HTTPError as e:
                rp.parse([] if e.code in (404, 410) else ["User-agent: *", "Disallow: /"])
            except Exception:
                rp = None
            self.robots[base] = rp
        rp = self.robots[base]
        return rp is not None and rp.can_fetch(UA, url)

    def _wait(self, url):
        host = urllib.parse.urlparse(url).netloc
        rp = self.robots.get(urllib.parse.urlparse(url).scheme + "://" + host)
        delay = max(SLEEP, float((rp and rp.crawl_delay(UA)) or 0))
        w = self.last.get(host, 0) + delay - time.time()
        if w > 0:
            time.sleep(w)
        self.last[host] = time.time()

    def _open(self, url, data=None):
        self._wait(url)
        self.n += 1
        req = urllib.request.Request(url, data=data, headers={"User-Agent": UA})
        if "visir.is" in url:
            # Vísir setur nýja vafraköku við hverja leit; eftir ~40 leitir verður hausinn of stór (HTTP 400). Engar kökur þar.
            return urllib.request.urlopen(req, timeout=40)
        return self.op.open(req, timeout=40)

    def get(self, url, data=None):
        """Skilar (texti, lokaslóð) eða (None, villa)."""
        if not self.allowed(url):
            base = urllib.parse.urlparse(url)
            return None, ("náði ekki í robots.txt (netvilla)" if self.robots.get(base.scheme + "://" + base.netloc) is None else "bannað í robots.txt")
        try:
            r = self._open(url, urllib.parse.urlencode(data, doseq=True).encode() if data else None)
            return r.read().decode(r.headers.get_content_charset() or "utf-8", "replace"), r.geturl()
        except urllib.error.HTTPError as e:
            return None, "HTTP %s" % e.code
        except Exception as e:
            return None, str(e)[:120]


# =====================================================================================
# Lestur
# =====================================================================================
def txt(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def kr(s):
    """„62.900.000Kr.“ → 62900000; „Tilboð“ → None."""
    d = re.sub(r"[^\d]", "", (s or "").split(",")[0])
    return int(d) if d and int(d) >= 1000 else None


# Leiga (2026-12-18): sala getur birt söluíbúð í leiguleit (Byggð: Hamratún 4, íb. 201, „65.900.000Kr.“). Verð í milljónum = sala, ekki leiga.
LEIGA_HAMARK = 1000000


def er_leiga(leiga, verd_txt):
    v = kr(verd_txt)
    return bool(leiga) and not (v and v >= LEIGA_HAMARK)


# Garðhús (2026-12-18): Fastak (Vísir 216) selur „Juliana“-garðhús sem Sumarhús (0–26 m²) – ekki fasteignir á Akureyri
GARDHUS_RE = re.compile(r"\bjulian[ae]\b", re.I)


def er_gardhus(titill, aid, tegund, fermetrar):
    return bool(GARDHUS_RE.search(titill or "")) or (aid == 216 and tegund == "Sumarhús" and (fermetrar or 0) <= 30)


def m2(s):
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*m", s or "")
    return round(float(m.group(1).replace(",", ".")), 1) if m else None


def form_info(page):
    """stage_module_id og innri auðkenni póstnúmera 600–607 úr leitarformi söluskrárinnar."""
    i = page.find('action="/soluskra/leitarnidurstodur"')
    form = page[i:page.find("</form>", i)] if i >= 0 else ""
    mid = re.search(r'name="stage_module_id"\s+value="(\d+)"', form)
    zips = {}
    for m in re.finditer(r'<input[^>]*name="zip\[\]"[^>]*>', form):
        val = re.search(r'value="(\d+)"', m.group(0))
        dt = re.search(r'data-type="([^"]*)"', m.group(0))
        label = form[m.end():m.end() + 250].split("<input", 1)[0]  # merkimiðinn á eftir reitnum (Byggð)
        pn = re.search(r"\b(60[0-7])\b", (dt.group(1) if dt else "") + " " + txt(label))
        if val and pn and int(pn.group(1)) not in zips:
            zips[int(pn.group(1))] = val.group(1)
    return (mid.group(1) if mid else None), zips


def form_htypes(page):
    i = page.find('action="/soluskra/leitarnidurstodur"')
    form = page[i:page.find("</form>", i)] if i >= 0 else ""
    return sorted(set(re.findall(r'name="htype\[\]"[^>]*value="(\d+)"', form)), key=int)


def heildarfjoldi(page):
    m = re.search(r"(\d+)\s*(?:<[^>]+>\s*)*eignir\s+fundust|(\d+)\s*(?:<[^>]+>\s*)*eignir", page)
    return int(m.group(1) or m.group(2)) if m else None


def parse_cards(page, site):
    """Spjöld á niðurstöðusíðu → listi af hráum færslum."""
    out = []
    if SITES[site]["snid"] == "byggd":
        for b in page.split('class="top-properties__block"')[1:]:
            idm = re.search(r'href="/soluskra/eign/(\d+)"', b)
            if not idm:
                continue
            g = lambda c: (re.search(r'class="top-properties__%s"[^>]*>(.*?)</(?:span|div)>' % c, b, re.S) or [None, ""])[1]
            herb = re.search(r"(\d+)", txt(g("rooms")))
            img = re.search(r'src="(/thumb\.php\?file=[^"]+)"', b)
            out.append({"id": int(idm.group(1)), "titill": txt(g("street")), "bær": txt(g("town")), "teg": txt(g("type")),
                        "herb": int(herb.group(1)) if herb else None, "m2": m2(txt(g("size"))), "verd_txt": txt(g("price")),
                        "texti": txt(g("text"))[:300], "listamynd": img.group(1) if img else None})
    elif SITES[site]["snid"] == "openhouse":
        for b in page.split('class="open-house__block"')[1:]:
            idm = re.search(r'href="/soluskra/eign/(\d+)"', b)
            if not idm:
                continue
            street = txt((re.search(r'class="open-house__street"[^>]*>(.*?)</div>', b, re.S) or [None, ""])[1])
            desc = {txt(m.group(1)).lower(): txt(m.group(2)) for m in re.finditer(r'open-house__first">(.*?)</span>\s*<span class="open-house__second">(.*?)</span>', b, re.S)}
            price = txt((re.search(r'class="open-house__price"[^>]*>(.*?)</div>', b, re.S) or [None, ""])[1])
            herb = re.search(r"(\d+)", desc.get("herbergi", ""))
            img = re.search(r'src="(/thumb\.php\?file=[^"]+)"', b)
            parts = street.rsplit(",", 1)
            out.append({"id": int(idm.group(1)), "titill": parts[0].strip(), "bær": parts[1].strip() if len(parts) > 1 else "",
                        "teg": desc.get("tegund", ""), "herb": int(herb.group(1)) if herb and int(herb.group(1)) > 0 else None,
                        "m2": m2(desc.get("stærð", "").lower()), "verd_txt": price, "texti": "", "listamynd": img.group(1) if img else None})
    else:
        for b in page.split('<article class="object-card"')[1:]:
            idm = re.search(r'href="/soluskra/eign/(\d+)"', b)
            if not idm:
                continue
            title = re.search(r'class="object-card__title"[^>]*>(.*?)</a>', b, re.S)
            sub = re.search(r'class="object-card__subtitle"[^>]*>(.*?)</span>', b, re.S)
            price = re.search(r'class="object-card__price"[^>]*>(.*?)</div>', b, re.S)
            props = {m.group(1): txt(m.group(2)) for m in re.finditer(r'icon-([a-z\-]+)"></i>\s*<div class="object-card__propertie-value">(.*?)</div>', b, re.S)}
            st = txt(sub.group(1)) if sub else ""
            img = re.search(r'src="(/thumb\.php\?file=[^"]+)"', b)
            out.append({"id": int(idm.group(1)), "titill": txt(title.group(1)) if title else "", "bær": st.split(",")[-1].strip(),
                        "teg": st.split(",")[0].strip() if "," in st else "", "herb": None, "m2": m2(props.get("expand", "")),
                        "verd_txt": txt(price.group(1)) if price else "", "texti": "", "listamynd": img.group(1) if img else None})
    return out


LEIGA_RE = re.compile(r"\s*[-–]?\s*\b(?:til\s+leigu|leiga|leigu)\b.*$", re.I)


def address(titill):
    """„Skútagil 3 - 101“, „Lautarmói 3 305“, „Hulduholt 2B 105“, „Keilusíða 9 - i 0“ → (gata, númer, stafur, íbúð, birting)."""
    t = LEIGA_RE.sub("", titill).strip()
    t = re.sub(r"\s+0$", "", t).strip(" -–")
    rg = re.match(r"^(.*?[^\d\s])\s*(\d+[-–]\d+)$", t)  # „Lækjarmói 6-8“ = húsnúmer á bilinu, ekki íbúð
    if rg:
        return rg.group(1).strip(" ,"), rg.group(2).replace("–", "-"), "", "", "%s %s" % (rg.group(1).strip(" ,"), rg.group(2))
    m = re.match(r"^(.*?[^\d\s])\s*(\d+)\s*([a-zA-Z])?\b\s*(?:[-–]\s*)?(.*)$", t)
    if not m:
        return t, "", "", "", t
    gata, nr, staf, rest = m.group(1).strip(" ,"), m.group(2), (m.group(3) or "").lower(), m.group(4).strip(" -–,")
    ib = ""
    if re.fullmatch(r"[a-zA-Z]", rest) and not staf:
        staf, rest = rest.lower(), ""
    if re.fullmatch(r"(?:íb\.?\s*|íbúð\s*)?\d{1,4}", rest, re.I):
        ib = re.sub(r"\D", "", rest)
    elif rest:
        ib = rest  # t.d. „efri hæð“ – birt eins og það er
    birt = "%s %s%s" % (gata, nr, staf)
    if ib:
        birt += (", íb. " + ib) if re.fullmatch(r"\d+(?:\s*(?:og|&|,|-)\s*\d+)*", ib) else (", " + ib)
    return gata, nr, staf, ib, birt


def norm(s):
    return re.sub(r"[\s\-–.,/]", "", (s or "").lower())


def teg(s):
    return TEGUNDIR.get((s or "").strip().lower(), (s or "").strip() or "Annað")


def build(site, raw, leiga_ids):
    """Hrá færsla → okkar færsla (eða None ef utan 600–607)."""
    pn = re.search(r"\b(\d{3})\b", raw["bær"] or "")
    if not pn or int(pn.group(1)) not in POSTNR:
        return None
    gata, nr, staf, ib, birt = address(raw["titill"])
    leiga = er_leiga(raw["id"] in leiga_ids or bool(re.search(r"\b(til\s+leigu|leiga)\b", raw["titill"], re.I)), raw["verd_txt"])
    verd = None if leiga else kr(raw["verd_txt"])
    return {"site": site, "id": raw["id"], "url": SITES[site]["host"] + "/soluskra/eign/%d" % raw["id"],
            "a": birt, "gata": gata, "nr": nr, "staf": staf, "ib": ib, "pn": int(pn.group(1)), "teg": teg(raw["teg"]),
            "m2": raw["m2"], "herb": raw["herb"] if site in HERB_SITES else None, "verd": verd,
            "verd_txt": raw["verd_txt"] if leiga else None, "leiga": leiga, "listamynd": raw.get("listamynd")}


# =====================================================================================
# Sókn á einn vef
# =====================================================================================
def leit(net, site, mid, zip_ids, rent=False, htypes=None):
    host = SITES[site]["host"]
    data = {"stage_module_id": mid, "stage": "1", "request": "1", "B1": "1", "rent": "true" if rent else "false",
            "zip[]": zip_ids, "htype[]": htypes or [], "price_from": "0", "price_to": "", "size_from": "0", "size_to": "", "rooms_from": "0", "rooms_to": "", "street": ""}
    page, info = net.get(host + "/soluskra/leitarnidurstodur", data)
    if page is None:
        return None, "leit: " + info
    cards = parse_cards(page, site)
    total = heildarfjoldi(page)
    return (cards, total), None


def fetch_site(net, site):
    host = SITES[site]["host"]
    front, info = net.get(host + "/soluskra")
    if front is None:
        return None, "söluskrá: " + info
    mid, zips = form_info(front)
    htypes = form_htypes(front)
    if not mid or not zips:
        return None, "leitarform fannst ekki (stage_module_id=%s, póstnúmer=%s)" % (mid, sorted(zips))
    found, total_all, expected = {}, 0, None
    queue = [(sorted(zips.values(), key=int), None)]
    while queue:
        z, ht = queue.pop(0)
        res, err = leit(net, site, mid, z, htypes=ht)
        if err:
            return None, err
        cards, total = res
        if expected is None:
            expected = total  # fyrsta leitin (öll póstnúmer) segir hve margar eignir eru alls
        if total and len(cards) < total:
            # of margar í einni leit (leitin sýnir mest 100) → skipta eftir póstnúmerum, svo eftir tegundum
            if len(z) > 1:
                queue += [(z[:len(z) // 2], ht), (z[len(z) // 2:], ht)]
                continue
            ht = ht or htypes
            if ht and len(ht) > 1:
                queue += [(z, ht[:len(ht) // 2]), (z, ht[len(ht) // 2:])]
                continue
            return None, "leit sýnir %d af %d eignum (póstnúmer %s, tegund %s) – vantar síðuskiptingu" % (len(cards), total, z, ht)
        for c in cards:
            found[c["id"]] = c
        total_all += total or len(cards)
    if expected and len(found) < expected:
        return None, "fann aðeins %d af %d eignum eftir skiptingu leitar" % (len(found), expected)
    leiga_ids = set()
    res, err = leit(net, site, mid, sorted(zips.values(), key=int), rent=True)
    if not err:
        for c in res[0]:
            leiga_ids.add(c["id"])
            found.setdefault(c["id"], c)
    else:
        log("  ! %s: leiguleit brást (%s) – held áfram án hennar" % (site, err))
    items = [x for x in (build(site, c, leiga_ids) for c in found.values()) if x]
    return {"items": items, "alls": len(found), "zips": zips}, None


def cover_image(net, site, item):
    """Forsíðumynd af eignasíðunni (og:image-skráin, sótt sem https í stærð sem vefurinn notar sjálfur)."""
    page, info = net.get(item["url"])
    f = None
    if page:
        og = re.search(r'property="og:image"\s+content="[^"]*thumb\.php\?file=([^"&]+)', page)
        f = og.group(1) if og else None
        if not f:
            m = re.search(r'thumb\.php\?file=([^"&]+)', page)
            f = m.group(1) if m else None
    if not f and item.get("listamynd"):
        m = re.search(r"file=([^&\"]+)", item["listamynd"])
        f = m.group(1) if m else None
    return (SITES[site]["host"] + "/thumb.php?file=" + f + "&size=" + MYND_STAERD[site]) if f else ""


# =====================================================================================
# Vísir (fasteignir.visir.is): allar aðrar sölur, og eignir sem beinu vefirnir sýna ekki (t.d. 604–607)
# =====================================================================================
# robots.txt Vísis leyfir leitina (/ajaxsearch/getresults, sama og leitarsíðan notar), eignasíður (/property/) og /realestate/.
# Bannað: /agency/, /service/, /admin/ o.fl. – aldrei notað.
VISIR = "https://fasteignir.visir.is"
VISIR_ZIP = "zip=" + ",".join(str(p) for p in POSTNR)
VISIR_BEINT = {127: "byggd", 146: "kasa", 341: "fs", 220: "eignaver", 87: "kaupa"}  # Vísis-auðkenni sala sem eru líka lesnar beint
VISIR_NOFN = {216: "Fastak", 213: "Borg", 50: "TORG", 10: "Lind", 372: "Nordik", 378: "Lifum Heima", 274: "Helgafell",
              301: "DIXON", 312: "Croisette", 380: "Aldir", 94: "Fasteignamiðstöðin", 38: "Fasteignamarkaðurinn"}  # stutt nöfn
VISIR_VEFIR = {216: "https://fastak.is", 213: "https://fastborg.is", 50: "https://fstorg.is"}  # vefir sem Vísir gefur upp
VISIR_SKANNA = 40  # ef fleiri óþekktar eignir: spyrja um hverja sölu (færri beiðnir) í stað hverrar eignasíðu


def stutt_nafn(aid, nafn):
    if aid in VISIR_NOFN:
        return VISIR_NOFN[aid]
    n = re.sub(r"\b(ehf|slf|hf)\.?$", "", (nafn or "").strip(), flags=re.I).strip(" ,.")
    n = re.sub(r"^Fasteignasalan\s+|\s+fasteignasala$", "", n, flags=re.I).strip()
    return n or ("Sala %d" % aid)


def visir_cards(page):
    """Niðurstöðusíða Vísis → {eignanúmer: hrá færsla}. Tvö útlit eru á síðunni (breitt og venjulegt); hvert eignanúmer einu sinni."""
    order = []
    for m in re.finditer(r'href="/property/(\d+)"', page):
        if m.group(1) not in order:
            order.append(m.group(1))
    pos = [page.find('href="/property/' + k) for k in order] + [len(page)]
    out = {}
    for n, k in enumerate(order):
        b = page[max(0, pos[n] - 1500) if n == 0 else pos[n]:pos[n + 1]]
        b2 = page[pos[n]:pos[n + 1]]
        a = (re.search(r'estate__item-title">\s*<span>(.*?)</span>\s*<br>\s*([^<]*)', b2, re.S)
             or re.search(r'estate__item-top">\s*<span>(.*?)</span>\s*,\s*([^<]*)<', b2, re.S))
        if not a:
            continue
        p = re.search(r'estate__price[^"]*">\s*([^<]*)<', b2)
        t = re.search(r'estate__class[^"]*">([^<]*)<', b2)
        sz = re.search(r'parameters--1">([^<]*)<', b2)
        img = re.search(r'(https://api-beta\.fasteignir\.is/pictures/%s/[0-9a-f]+-\d+x\d+\.(?:jpg|jpeg|png|webp))' % k, page)  # ljósmynd (ekki staticmap = kort)
        out[int(k)] = {"id": int(k), "titill": txt(a.group(1)), "bær": txt(a.group(2)), "teg": txt(t.group(1)) if t else "",
                       "m2": m2(txt(sz.group(1)) if sz else ""), "verd_txt": txt(p.group(1)) if p else "", "mynd": img.group(1) if img else ""}
    return out


def visir_leit(net, extra=""):
    """Allar síður einnar leitar (25 á síðu). Skilar ({nr: færsla}, villa)."""
    found, page = {}, 1
    while page <= 60:
        html_, info = net.get(VISIR + "/ajaxsearch/getresults?stype=sale&%s%s&itemcount=100&viewmode=list&page=%d" % (VISIR_ZIP, extra, page))
        if html_ is None:
            return None, info
        c = visir_cards(html_)
        new = {k: v for k, v in c.items() if k not in found}
        found.update(new)
        pages = [int(x) for x in re.findall(r'rel="(\d+)"', html_)] or [1]
        if not new or page >= max(pages):
            break
        page += 1
    return found, None


def visir_solur(net, stada):
    """{auðkenni sölu: fullt nafn} af /realestate/ (geymt í stöðu)."""
    page, info = net.get(VISIR + "/realestate/")
    if page:
        d = {int(a): txt(n) for a, n in re.findall(r'href="/realestate/view/(\d+)"[^>]*>(?:\s*<[^>]+>)*\s*([^<]{3,80})', page)}
        if d:
            stada["solur"] = {str(k): v for k, v in d.items()}
    return {int(k): v for k, v in (stada.get("solur") or {}).items()}


def fetch_visir(net, stada):
    """Eignir á Vísi í 600–607 með sölu. Skilar (hráar færslur með "ag", villa)."""
    cards, err = visir_leit(net)
    if cards is None:
        return None, "leit: " + err
    ag = {int(k): v for k, v in (stada.get("ag") or {}).items() if int(k) in cards}  # eign → sala (aðeins eignir sem eru enn til)
    ukn = [k for k in cards if k not in ag]
    if len(ukn) > VISIR_SKANNA:
        log("  %d óþekktar eignir – spyr um hverja sölu" % len(ukn))
        brest = 0
        for aid in sorted(visir_solur(net, stada)):
            r, e = visir_leit(net, "&agency=%d" % aid)
            if r is None:
                log("  ! sala %d: %s" % (aid, e))
                brest += 1
                if brest > 5:
                    return None, "of margar sölur brugðust (%s)" % e
                continue
            for k in r:
                if k in cards:
                    ag[k] = aid
    else:
        for k in ukn:
            page, info = net.get(VISIR + "/property/%d" % k)
            m = re.search(r'agents-container.*?href="/realestate/view/(\d+)"', page or "", re.S)
            if m:
                ag[k] = int(m.group(1))
    stada["ag"] = {str(k): v for k, v in ag.items()}
    out = []
    for k, c in cards.items():
        if k in ag:
            c["ag"] = ag[k]
            out.append(c)
    return out, None


def visir_items(raw, nofn, direct):
    """Hráar Vísis-færslur → okkar færslur. Eign sem beinn vefur sömu sölu sýnir er sleppt; eign sem passar við aðra
    sölu fær nákvæmlega sama lykil svo hún sameinist (líka þótt rithátturinn sé ólíkur, t.d. „2b“ / „2“)."""
    by_house, by_title = {}, {}
    for x in direct:
        by_house.setdefault((norm(x["gata"]), x["nr"]), []).append(x)
        by_title.setdefault(norm(x["a"]), []).append(x)
    out, solur = [], {}
    for c in raw:
        pn = re.search(r"\b(\d{3})\b", c["bær"] or "")
        if not pn or int(pn.group(1)) not in POSTNR:
            continue
        aid = c["ag"]
        site = VISIR_BEINT.get(aid) or ("v%d" % aid)
        if site.startswith("v"):
            solur[site] = {"nafn": stutt_nafn(aid, nofn.get(aid)), "url": VISIR_VEFIR.get(aid) or "%s/realestate/view/%d" % (VISIR, aid), "visir": True}
        if er_gardhus(c["titill"], aid, teg(c["teg"]), c["m2"]):
            continue
        gata, nr, staf, ib, birt = address(c["titill"])
        leiga = er_leiga(bool(re.search(r"\b(til\s+leigu|leiga)\b", c["titill"], re.I)), c["verd_txt"])
        x = {"site": site, "id": c["id"], "url": "%s/property/%d" % (VISIR, c["id"]), "a": birt, "gata": gata, "nr": nr, "staf": staf, "ib": ib,
             "pn": int(pn.group(1)), "teg": teg(c["teg"]), "m2": c["m2"], "herb": None, "verd": None if leiga else kr(c["verd_txt"]),
             "verd_txt": c["verd_txt"] if leiga else None, "leiga": leiga, "mynd": c.get("mynd") or "", "visir": True}
        # sama sala, sama heiti (óháð há-/lágstöfum) = sama skráning, líka án húsnúmers og fermetra (t.d. „Ísgerðin - rekstur til sölu“)
        if any(d["site"] == site and norm(d["a"]) == norm(birt) and d["pn"] == x["pn"] for d in by_title.get(norm(birt), [])):
            continue
        matches = []
        for d in by_house.get((norm(gata), nr), []):
            if staf and d["staf"] and staf != d["staf"]:
                continue
            if norm(ib) != norm(d["ib"]) and (ib or d["ib"]):
                continue  # bil/íbúð þarf að passa: „1C-119“ er ekki sama eign og „Lækjarvellir 1“ (án bilnúmers)
            if (staf or d["staf"]) and staf != d["staf"] and not ib:
                continue
            if x["m2"] and d["m2"] and abs(x["m2"] - d["m2"]) > 1.5:
                continue
            if not x["m2"] or not d["m2"]:
                if not (ib and d["ib"]):
                    continue
            matches.append(d)
        if any(d["site"] == site for d in matches):
            continue  # sama sala sýnir eignina á eigin vef – hann gildir
        if matches:
            for f in ("a", "gata", "nr", "staf", "ib", "m2", "leiga"):
                x[f] = matches[0][f]
        out.append(x)
    return out, solur


# =====================================================================================
# Sameining
# =====================================================================================
def merge(items):
    """Ein færsla á eign. Sami lykill (gata+númer+stafur+íbúð+fermetrar) = sama eign.
    Sama gata, númer, íbúð og fermetrar en ólíkur stafur (t.d. 2B / 2) = „líklega sama eign“."""
    groups = {}
    for x in sorted(items, key=lambda x: (x["site"], x["id"])):
        k = (norm(x["gata"]), x["nr"], x["staf"], norm(x["ib"]), round(x["m2"] or 0), x["leiga"])
        groups.setdefault(k, []).append(x)
    # líklega sama: sameina hópa sem eru eins nema stafurinn (aðeins ef annar er án stafs og hjá ólíkum sölum)
    keys = list(groups)
    likleg = set()
    for k in keys:
        if k not in groups or not k[2]:
            continue
        k0 = (k[0], k[1], "", k[3], k[4], k[5])
        if k0 in groups and k[3] and k[4] and not ({x["site"] for x in groups[k]} & {x["site"] for x in groups[k0]}):
            groups[k0] += groups.pop(k)
            likleg.add(k0)
    # Sama eign þótt önnur salan lýsi hlutanum (2026-12-13, Hermann): „Austurbyggð 16“ (FS) = „Austurbyggð 16, efri hæð“ (Hvammur),
    # sömu fermetrar. Aðeins lýsing án tölu (efri hæð, jarðhæð …), ólíkar sölur, og aðeins ef EINN slíkur hluti er til af sömu stærð.
    for k in list(groups):
        if k not in groups or not k[3] or re.search(r"\d", k[3]) or not k[4]:
            continue
        k0 = (k[0], k[1], k[2], "", k[4], k[5])
        if k0 not in groups:
            continue
        sibs = [j for j in groups if j[3] and j[:3] == k[:3] and j[4:] == k[4:]]
        if len(sibs) != 1 or {x["site"] for x in groups[k]} & {x["site"] for x in groups[k0]}:
            continue
        groups[k] = groups.pop(k0) + groups[k]
    out = []
    for k, xs in groups.items():
        # sama sala má ekki birtast tvisvar í einni færslu – þá eru þetta tvær eignir (t.d. tvær íbúðir án íbúðarnúmers)
        if len({x["site"] for x in xs}) < len(xs):
            for x in xs:
                out.append(record([x], False))
            continue
        out.append(record(xs, k in likleg))
    return out


HOP_TEG = {"Atvinnuhúsnæði": ("bil", "bil"), "Lóð": ("lóð", "lóðir")}  # tegundir þar sem mörg eins bil/lóðir verða eitt spjald
HOP_MIN = 3        # svo margar skráningar (eftir sameiningu) þarf til
HOP_M2 = 0.15      # svipuð stærð: innan ±15% frá minnstu


def group_units(eignir):
    """Mörg eins bil í sama húsi (sama gata + húsnúmer + tegund, svipuð stærð) → eitt hópspjald,
    t.d. „Lækjarvellir 1 – 14 bil til sölu“ í stað 14 eins spjalda. Íbúðir eru ekki sameinaðar (hver íbúð er ólík)."""
    groups = {}
    for r in eignir:
        if r.get("leiga") or r.get("teg") not in HOP_TEG:
            continue
        g, nr, _, _, _ = address(r["a"].replace(", íb. ", " ").replace(", ", " "))
        nr_hus = re.match(r"\d+", str(nr) or "")
        if not nr_hus:
            continue
        groups.setdefault((norm(r["gata"]), nr_hus.group(0), r["teg"], r["pn"]), []).append(r)
    out, used = [], set()
    for k, rs in groups.items():
        rs = [r for r in rs if r.get("m2")]
        if len(rs) < HOP_MIN:
            continue
        lo = min(r["m2"] for r in rs)
        rs = [r for r in rs if r["m2"] <= lo * (1 + HOP_M2)]
        if len(rs) < HOP_MIN:
            continue
        verd = sorted(r["verd"] for r in rs if r.get("verd"))
        solur, seen = [], set()
        for r in sorted(rs, key=lambda r: -r["nr"]):
            for s in r["solur"]:
                if s["s"] not in seen:  # einn tengill á hverja sölu (nýjasta skráning hennar)
                    seen.add(s["s"])
                    solur.append(dict(s))
        eint, fleirt = HOP_TEG[k[2]]
        m2s = sorted(r["m2"] for r in rs)
        h = {"a": "%s %s" % (rs[0]["gata"], k[1]), "gata": rs[0]["gata"], "pn": k[3], "teg": k[2], "m2": m2s[0], "herb": None,
             "verd": verd[0] if verd else None, "nr": max(r["nr"] for r in rs), "mynd": next((r["mynd"] for r in rs if r.get("mynd")), ""),
             "solur": solur, "hopur": len(rs), "hopur_ord": fleirt}
        if m2s[-1] != m2s[0]:
            h["m2_max"] = m2s[-1]
        if len(verd) > 1 and verd[-1] != verd[0]:
            h["verd_max"] = verd[-1]
        out.append(h)
        used.update(id(r) for r in rs)
    return [r for r in eignir if id(r) not in used] + out, len(used), len(out)


PLACE_IB = re.compile(r"akureyri|eyjafj|hörgár|svalbar|grenivík|hrafnagil|kjarnaskóg", re.I)  # „íbúð“ sem er bara staðarheiti


def record(xs, likleg):
    xs = sorted(xs, key=lambda x: (bool(x.get("visir")), -x["id"]))  # vefur sölunnar fyrst (tengill og mynd), Vísir síðast
    best = next((x for x in xs if x["site"] == "byggd"), xs[0])  # Byggð hefur herbergjafjölda
    if not best.get("ib"):
        # „Austurbyggð 16, efri hæð“ segir meira en „Austurbyggð 16“ (en „Lækjargata 3, Akureyri“ ekki)
        best = next((x for x in xs if x.get("ib") and not PLACE_IB.search(x["ib"])), best)
    verd = sorted({x["verd"] for x in xs if x["verd"]})
    mynd = next((x.get("mynd") for x in xs if x.get("mynd")), "")
    r = {"a": best["a"], "gata": best["gata"], "pn": best["pn"], "teg": best["teg"], "m2": best["m2"],
         "herb": next((x["herb"] for x in xs if x["herb"]), None), "verd": verd[0] if verd else None,
         "nr": max(x["id"] for x in xs if not x.get("visir")) if any(not x.get("visir") for x in xs) else max(x["id"] for x in xs), "mynd": mynd,
         "solur": [{"s": x["site"], "id": x["id"], "url": x["url"], "verd": x["verd"]} for x in xs]}
    if len(verd) > 1:
        r["verd_oll"] = verd
    if likleg:
        r["likleg"] = True
    if xs[0]["leiga"]:
        r["leiga"] = True
        r["verd_txt"] = next((x["verd_txt"] for x in xs if x["verd_txt"]), "")
    return r


# =====================================================================================
# Aðalkeyrsla
# =====================================================================================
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
    stada.setdefault("vefir", {})
    myndir = stada.setdefault("myndir", {})
    ok_sites, rows, villur = 0, [], []
    for site in SITES:
        log("== %s" % SITES[site]["nafn"])
        res, err = fetch_site(net, site)
        old = stada["vefir"].get(site, {}).get("items", [])
        if err:
            villur.append("%s: %s" % (SITES[site]["nafn"], err))
            log("  X VILLA: %s – held %d eignum frá síðustu keyrslu" % (err, len(old)))
            rows += old
            continue
        items = res["items"]
        if old and len(items) < len(old) / 2:
            villur.append("%s: aðeins %d eignir (voru %d) – gömlu gögnin haldast" % (SITES[site]["nafn"], len(items), len(old)))
            log("  X VILLA: aðeins %d eignir en %d síðast – held gömlu gögnunum" % (len(items), len(old)))
            rows += old
            continue
        ok_sites += 1
        nyjar = 0
        for x in items:
            k = "%s:%d" % (site, x["id"])
            if MYNDIR and k not in myndir:
                myndir[k] = cover_image(net, site, x)
                nyjar += 1
            x["mynd"] = myndir.get(k, "") if MYNDIR else ""
        stada["vefir"][site] = {"items": items, "alls": res["alls"]}
        log("  %d eignir í 600–607 (af %d í leit), %d nýjar eignasíður sóttar" % (len(items), res["alls"], nyjar))
        rows += items
    # Vísir: allar aðrar sölur (og eignir beinu salanna sem þeirra eigin leit nær ekki til)
    log("== Vísir (aðrar sölur)")
    vst = stada.setdefault("visir", {})
    raw, err = fetch_visir(net, vst)
    old_raw = vst.get("raw", [])
    if err or (old_raw and len(raw) < len(old_raw) / 2) or len(raw) < 100:
        villur.append("Vísir: %s" % (err or "aðeins %d eignir (voru %d)" % (len(raw or []), len(old_raw))))
        log("  X VILLA: %s – held %d eignum frá síðustu keyrslu" % (villur[-1], len(old_raw)))
        raw = old_raw
    else:
        vst["raw"] = raw
        ok_sites += 1
    vitems, vsolur = visir_items(raw, {int(k): v for k, v in (vst.get("solur") or {}).items()}, [x for x in rows if not x.get("visir")])
    log("  %d skráningar á Vísi · %d bætast við (aðrar sölur eða ekki á vef sölunnar)" % (len(raw), len(vitems)))
    rows += vitems
    if ok_sites == 0:
        log("X  Allir vefir brugðust – fasteignir.json ekki uppfærð")
        for v in villur:
            log("   " + v)
        return 1
    # myndaslóðir eigna sem eru horfnar eru hreinsaðar
    live = {"%s:%d" % (x["site"], x["id"]) for x in rows}
    for k in list(myndir):
        if k not in live:
            del myndir[k]
    eignir = merge(rows)
    eignir, n_hop, n_spj = group_units(eignir)
    if n_spj:
        log("Hópspjöld: %d skráningar af eins bilum/lóðum urðu %d spjöld" % (n_hop, n_spj))
    # Nýjustu efst: eftir því hvenær eignin sást fyrst (Vísir og sölurnar nota ólíka númeraröð, svo númerið eitt dugar ekki).
    # Fyrsta keyrsla með Vísi: allt sem var þegar til fær 0; beinu sölurnar fyrst, svo Vísir.
    fyrsta = "sed" not in stada
    sed = stada.setdefault("sed", {})
    now = int(time.time())
    for x in rows:
        sed.setdefault("%s:%d" % (x["site"], x["id"]), 0 if fyrsta else now)
    for k in list(sed):
        if k not in live:
            del sed[k]
    def rkey(r):
        t = min(sed.get("%s:%d" % (x["s"], x["id"]), 0) for x in r["solur"])
        vonly = all("visir.is" in x["url"] for x in r["solur"])
        return (-t, vonly, -r["nr"])
    eignir.sort(key=rkey)
    for i, r in enumerate(eignir):
        r["o"] = i  # röðin sem vefurinn sýnir undir „Nýjast fyrst“
    solur = {k: {"nafn": v["nafn"], "url": v["host"] + "/soluskra"} for k, v in SITES.items()}
    solur.update(vsolur)
    solur["visir"] = {"nafn": "Vísir", "url": VISIR, "safn": True}
    data = {"solur": solur, "eignir": eignir}
    save(F_DATA, data)
    save(F_STADA, stada)
    sam = [r for r in eignir if len(r["solur"]) > 1]
    log("\nSkráningar: %d · eignir eftir sameiningu: %d · sameinaðar: %d (þar af „líklega sama“: %d) · beiðnir: %d"
        % (len(rows), len(eignir), len(sam), sum(1 for r in sam if r.get("likleg")), net.n))
    for r in sam:
        log("  %s %s (%s m²): %s%s" % (r["a"], r["pn"], r["m2"], " + ".join("%s %s" % (solur.get(s["s"], {}).get("nafn", s["s"]), s["verd"] or "Tilboð") for s in r["solur"]),
                                        "  [líklega sama eign]" if r.get("likleg") else ""))
    for v in villur:
        log("VILLA " + v)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("# Fasteignir\n\n" + "\n".join("- %s: %d eignir" % (SITES[s]["nafn"], sum(1 for x in rows if x["site"] == s and not x.get("visir"))) for s in SITES)
                    + "\n- Af Vísi (aðrar sölur o.fl.): %d" % sum(1 for x in rows if x.get("visir"))
                    + "\n- Eftir sameiningu: %d\n" % len(eignir) + "".join("\n**VILLA:** " + v + "\n" for v in villur))
    return 0


def selftest():
    bad = 0
    cases = {
        "Skútagil 3 - 101": ("Skútagil", "3", "", "101", "Skútagil 3, íb. 101"),
        "Lautarmói 3 305": ("Lautarmói", "3", "", "305", "Lautarmói 3, íb. 305"),
        "Hulduholt 2B 105": ("Hulduholt", "2", "b", "105", "Hulduholt 2b, íb. 105"),
        "Hulduholt 2 - 105": ("Hulduholt", "2", "", "105", "Hulduholt 2, íb. 105"),
        "Keilusíða 9 - i 0": ("Keilusíða", "9", "i", "", "Keilusíða 9i"),
        "Austursíða 2 - til leigu 0": ("Austursíða", "2", "", "", "Austursíða 2"),
        "Borgarsíða 37": ("Borgarsíða", "37", "", "", "Borgarsíða 37"),
        "Byggðavegur 98 - leiga 0": ("Byggðavegur", "98", "", "", "Byggðavegur 98"),
        "Gudmannshagi 1 403": ("Gudmannshagi", "1", "", "403", "Gudmannshagi 1, íb. 403"),
        "Lækjarmói 6-8": ("Lækjarmói", "6-8", "", "", "Lækjarmói 6-8"),
        "Lautarmói 3 íbúð 305": ("Lautarmói", "3", "", "305", "Lautarmói 3, íb. 305"),
    }
    for t, want in cases.items():
        got = address(t)
        if got != want:
            bad += 1
            print("VILLA address %r: %r != %r" % (t, got, want))
    if kr("62.900.000Kr.") != 62900000 or kr("Tilboð") is not None or m2("83 m<sup>2</sup>") != 83:
        bad += 1
        print("VILLA kr/m2")
    a = {"site": "kasa", "id": 5, "url": "k", "a": "Hulduholt 2b, íb. 105", "gata": "Hulduholt", "nr": "2", "staf": "b", "ib": "105", "pn": 603,
         "teg": "Fjölbýli", "m2": 131, "herb": None, "verd": 79900000, "verd_txt": None, "leiga": False}
    b = dict(a, site="byggd", id=7, staf="", a="Hulduholt 2, íb. 105", herb=4, verd=79815000)
    c = dict(a, site="fs", id=9, gata="Gudmannshagi", nr="1", staf="", ib="403", m2=90, verd=60000000)
    d = dict(c, site="kasa", id=3)
    m = merge([a, b, c, d])
    if len(m) != 2 or not any(r.get("likleg") and len(r["solur"]) == 2 and r["herb"] == 4 and r["verd_oll"] == [79815000, 79900000] for r in m) \
            or not any(not r.get("likleg") and len(r["solur"]) == 2 and r["nr"] == 9 for r in m):
        bad += 1
        print("VILLA merge", json.dumps(m, ensure_ascii=False))
    # „Austurbyggð 16“ (FS) og „Austurbyggð 16, efri hæð“ (Hvammur), 180 m² = sama eign; tvær lýstar hæðir sömu stærðar = óljóst, ekki sameinað
    e = dict(a, site="fs", id=950222, a="Austurbyggð 16", gata="Austurbyggð", nr="16", staf="", ib="", pn=600, m2=180, verd=89900000)
    f = dict(e, site="kaupa", id=945169, a="Austurbyggð 16, efri hæð", ib="efri hæð", teg="Hæð")
    m = merge([e, f])
    if len(m) != 1 or m[0]["a"] != "Austurbyggð 16, efri hæð" or len(m[0]["solur"]) != 2:
        bad += 1
        print("VILLA merge Austurbyggð", json.dumps(m, ensure_ascii=False))
    if len(merge([e, f, dict(f, site="byggd", id=11, a="Austurbyggð 16, neðri hæð", ib="neðri hæð")])) != 3:
        bad += 1
        print("VILLA merge: tvær hæðir sömu stærðar áttu ekki að sameinast við „Austurbyggð 16“")
    g = dict(e, site="byggd", id=21, a="Lækjargata 3", gata="Lækjargata", nr="3", m2=274)
    m = merge([g, dict(g, site="v94", id=22, a="Lækjargata 3, Akureyri", ib="Akureyri", visir=True)])
    if len(m) != 1 or m[0]["a"] != "Lækjargata 3":
        bad += 1
        print("VILLA merge Lækjargata 3 (Vísir „, Akureyri“)", json.dumps(m, ensure_ascii=False)[:300])
    # Vísir: bil með númeri parast ekki við eign án númers; sama sala + sama heiti = ein skráning
    base = {"pn": 604, "teg": "Atvinnuhúsnæði", "verd_txt": "17.900.000 kr.", "mynd": "", "bær": "604 Akureyri"}
    raw = [dict(base, id=1, titill="Lækjarvellir 1C-119", m2=45.2, ag=216), dict(base, id=2, titill="Lækjarvellir 1C 119", m2=45.2, ag=341),
           dict(base, id=3, titill="Lækjarvellir 1C-120", m2=45.2, ag=216), dict(base, id=4, titill="Lækjarvellir 1C-121", m2=45.2, ag=216),
           dict(base, id=5, titill="Ísgerðin - Rekstur til sölu", m2=0.0, ag=146, verd_txt="Tilboð", bær="600 Akureyri")]
    direct = [{"site": "byggd", "id": 10, "url": "b", "a": "Lækjarvellir 1", "gata": "Lækjarvellir", "nr": "1", "staf": "", "ib": "", "pn": 604,
               "teg": "Atvinnuhúsnæði", "m2": 45.0, "herb": None, "verd": 19700000, "verd_txt": None, "leiga": False, "mynd": ""},
              {"site": "kasa", "id": 11, "url": "k", "a": "Ísgerðin - rekstur til sölu", "gata": "Ísgerðin - rekstur til sölu", "nr": "", "staf": "",
               "ib": "", "pn": 600, "teg": "Atvinnuhúsnæði", "m2": 0.0, "herb": None, "verd": None, "verd_txt": None, "leiga": False, "mynd": ""}]
    vi, _ = visir_items(raw, {216: "Fasteignasala Akureyrar ehf"}, direct)
    if any(x["a"] == "Lækjarvellir 1" for x in vi) or any("sgerð" in x["a"] for x in vi):
        bad += 1
        print("VILLA visir_items", [x["a"] for x in vi])
    allt = merge(direct + vi)
    if len(allt) != 5:  # Lækjarvellir 1 (Byggð), 1c íb. 119 (Fastak + FS saman), 1c 120, 1c 121, Ísgerðin
        bad += 1
        print("VILLA merge Vísis", [(r["a"], [s["s"] for s in r["solur"]]) for r in allt])
    hop, n, k = group_units(allt)
    g = [r for r in hop if r.get("hopur")]
    if k != 1 or g[0]["hopur"] != 4 or g[0]["a"] != "Lækjarvellir 1" or len(hop) != 2 or {s["s"] for s in g[0]["solur"]} != {"byggd", "v216", "fs"}:
        bad += 1
        print("VILLA group_units", json.dumps(hop, ensure_ascii=False)[:600])
    # leiga með verð í milljónum = sala; Juliana-garðhús Fastak síuð
    for got, want, nm in ((er_leiga(True, "65.900.000Kr."), False, "leiga 65,9 m.kr."), (er_leiga(True, "250.000 kr."), True, "leiga 250 þús."),
                          (er_leiga(True, "Tilboð"), True, "leiga Tilboð"),
                          (er_gardhus("Juliana Veranda", 216, "Sumarhús", 0.0), True, "Juliana 0 m²"),
                          (er_gardhus("Leifsstaðabrúnir 13", 216, "Sumarhús", 112.6), False, "alvöru sumarhús")):
        if got != want:
            bad += 1
            print("VILLA", nm, got)
    print("Sjálfprófanir: %d villur af %d" % (bad, len(cases) + 13))
    return 1 if bad else 0


if __name__ == "__main__":
    if "--prof" in sys.argv:
        sys.exit(selftest())
    sys.exit(run(Net()))
