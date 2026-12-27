#!/usr/bin/env python3
"""Matur: heldur opnunartímum í matur.json réttum án handavinnu.

Keyrt einu sinni á dag í GitHub Actions („Uppfæra mat“, .github/workflows/matur.yml), ekki í 10 mínútna fréttakeyrslunni.

Heimildir fyrir opnunartíma, í þessari röð (sú efri gildir ef þær stangast á):
  1) heimasíða staðarins (JSON-LD openingHoursSpecification eða opnunartímablokk í HTML; stillingar í "sources.vefur")
  2) Google-skráning staðarins – AÐEINS handvirkt (reiturinn "handvirkt"); keyrslan les Google aldrei.
Engar aðrar heimildir gilda fyrir opnunartíma. Visit Akureyri (listinn, síður staðanna, PDF) er aðeins notað til að finna
nýja staði og sjá hvort staður er enn til – aldrei fyrir opnunartíma. Staður án heimildar er „óstaðfestur“ (h = null).
Ekki Tripadvisor, Wolt eða Facebook. Virðir robots.txt og Crawl-delay, mest 1 beiðni á sek. á hvern vef.

Skrár (allar í rót repo-sins, við hlið news.json):
  matur.json            staðirnir (vefurinn les hana)
  matur_sersok.json     sérstakir opnunartímar á ákveðnum dögum (Hermann breytir með hendi; vefurinn les hana)
  matur_tillogur.json   tillögur sem bíða samþykkis ("svar": "já" eða "nei")
  matur_breytingar.json skrá yfir allar breytingar á opnunartímum
  matur_stada.json      innri staða (villur í röð, skoðaðar slóðir)
  matur_skyrsla.md      skýrsla hverrar keyrslu (líka í samantekt keyrslunnar á GitHub)

Prófun: MATUR_DAGS=2026-12-17 hermir dagsetningu. python3 matur.py --prof keyrir sjálfprófanir án nets.
"""
import hashlib, html, json, os, re, sys, time, unicodedata
import urllib.error, urllib.parse, urllib.request, urllib.robotparser
from datetime import date, datetime, timedelta, timezone

UA = "Mozilla/5.0 (Akureyri-frettir prototype)"  # sama og í frettir.py
VA = "https://www.visitakureyri.is"
VA_PAGE = VA + "/en/see-and-do/eat-drink/"
VA_LISTS = [VA + "/en/see-and-do/eat-drink", VA + "/en/see-and-do/eat-drink/take-away"]

F_DATA, F_SERSOK, F_TILL = "matur.json", "matur_sersok.json", "matur_tillogur.json"
F_BREYT, F_STADA, F_SKYRSLA = "matur_breytingar.json", "matur_stada.json", "matur_skyrsla.md"

LIST_EVERY_DAYS = 7         # listi Visit Akureyri borinn saman einu sinni í viku
FAIL_WARN_DAYS = 3          # „ekki tókst að lesa nokkra daga í röð“
UNVERIFIED_WARN = 0.25      # viðvörun ef fleiri en 25% staða eru óstaðfestir

# Póstnúmer Akureyrarbæjar (600, 603). Annað (Hrísey 630, Grímsey 611, Eyjafjarðarsveit 601 …) er utan bæjarins.
AK_POSTCODES = {"600", "603"}
OUTSIDE_WORDS = re.compile(r"hrísey|hrisey|grímsey|grimsey|árskógssand|arskogssand|kristnes|eyjafjarðarsv|eyjafjardarsv|forest lagoon|skógarböð|skogarbod", re.I)
# Slóðir á lista Visit Akureyri sem eru ekki staðir (greinar, undirsíður) eða eru barir án matar
VA_NOT_PLACES = {"take-away", "food-and-drinks-for-every-taste", "1-30", "olstofa-akureyrar"}
# Staðir sem Hermann vill ALDREI fá sem tillögu eða tilkynningu (2026-12-27: Flugkaffi á flugvellinum)
ALDREI = re.compile(r"flugkaffi", re.I)
ALDREI_VA = {"flugkaffi"}

DAYS_IS = ["Mán", "Þri", "Mið", "Fim", "Fös", "Lau", "Sun"]
DAYS_FULL = ["mánudagur", "þriðjudagur", "miðvikudagur", "fimmtudagur", "föstudagur", "laugardagur", "sunnudagur"]


def today():
    d = os.environ.get("MATUR_DAGS")
    return date.fromisoformat(d) if d else datetime.now(timezone.utc).date()


# =====================================================================================
# Net: robots.txt, Crawl-delay og mest 1 beiðni á sekúndu á hvern vef
# =====================================================================================
class Net:
    def __init__(self):
        self.robots, self.last, self.log = {}, {}, []

    def _robots(self, base):
        if base in self.robots:
            return self.robots[base]
        rp = urllib.robotparser.RobotFileParser()
        try:
            r = urllib.request.urlopen(urllib.request.Request(base + "/robots.txt", headers={"User-Agent": UA}), timeout=20)
            rp.parse(r.read().decode("utf-8", "replace").splitlines())
        except urllib.error.HTTPError as e:
            rp.parse([])  # engin robots.txt (404) = allt leyft
        except Exception:
            rp = None  # vefurinn svarar ekki: reynum ekki
        self.robots[base] = rp
        self.last[urllib.parse.urlparse(base).netloc] = time.time()
        return rp

    def get(self, url, binary=False):
        """Skilar (staða, efni). staða: 200 o.s.frv., 0 = netvilla, -1 = bannað í robots.txt."""
        p = urllib.parse.urlparse(url)
        base = p.scheme + "://" + p.netloc
        rp = self._robots(base)
        if rp is None:
            return 0, None
        if not rp.can_fetch(UA, url):
            return -1, None
        delay = max(1.0, float(rp.crawl_delay(UA) or 1))
        wait = self.last.get(p.netloc, 0) + delay - time.time()
        if wait > 0:
            time.sleep(wait)
        self.last[p.netloc] = time.time()
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30)
            data = r.read()
            return r.status, (data if binary else data.decode(r.headers.get_content_charset() or "utf-8", "replace"))
        except urllib.error.HTTPError as e:
            return e.code, None
        except Exception as e:
            self.log.append("%s: %s" % (url, str(e)[:120]))
            return 0, None


# =====================================================================================
# Opnunartímar: innra snið = listi 7 daga (mán..sun), hver dagur listi af (opnar, lokar) í mínútum.
# Lokar eftir miðnætti: lokar > 1440 (t.d. 01:00 = 1500). Lokatími óþekktur: None.
# Þjappað snið (matur.json): "Mán-Fös 11:30-13:30&17-21, Lau 12-22"
# =====================================================================================
def _min(s):
    if s in ("", None):
        return None
    h, _, m = s.partition(":")
    return int(h) * 60 + int(m or 0)


def parse_ivs(tp):
    if tp.strip().lower() in ("lokað", "lokad"):
        return []
    out = []
    for iv in tp.split("&"):
        o, _, c = iv.strip().partition("-")
        o, c = _min(o.strip()), _min(c.strip())
        if c is not None and c <= o:
            c += 1440
        out.append((o, c))
    return sorted(out)


def parse_compact(h):
    if not h:
        return None
    days = [[] for _ in range(7)]
    for part in h.split(","):
        m = re.match(r"^\s*([^\d]+?)\s+(.+?)\s*$", part)
        if not m:
            return None
        dp = m.group(1).strip()
        if "-" in dp:
            a, b = dp.split("-")
            i, j = DAYS_IS.index(a), DAYS_IS.index(b)
            lst, k = [], i
            while True:
                lst.append(k)
                if k == j:
                    break
                k = (k + 1) % 7
        else:
            lst = [DAYS_IS.index(dp)]
        for d in lst:
            days[d] += parse_ivs(m.group(2))
    return [sorted(x) for x in days]


def _fmt(m, close=False):
    if m is None:
        return ""
    if close and m == 1440:
        return "24"
    m %= 1440
    return "%d" % (m // 60) if m % 60 == 0 else "%d:%02d" % (m // 60, m % 60)


def ivs_text(ivs):
    return "&".join("%s-%s" % (_fmt(o), _fmt(c, True)) for o, c in ivs) if ivs else "lokað"


def compact(days):
    """Býr til þjappað snið. Samliggjandi dagar (hringinn, t.d. Sun-Fim) með sömu tíma eru sameinaðir."""
    if all(not d for d in days):
        return ""
    key = [tuple(d) for d in days]
    if len(set(key)) == 1:
        return "Mán-Sun " + ivs_text(days[0])
    start = next(i for i in range(7) if key[i] != key[i - 1])
    runs, cur = [], [start]
    for k in range(1, 7):
        i = (start + k) % 7
        if key[i] == key[cur[-1]]:
            cur.append(i)
        else:
            runs.append(cur)
            cur = [i]
    runs.append(cur)
    runs.sort(key=lambda r: 0 if 0 in r else min((d - 0) % 7 for d in r))
    first = next((n for n, r in enumerate(runs) if 0 in r), 0)
    runs = runs[first:] + runs[:first]
    out = []
    for r in runs:
        if not key[r[0]]:
            continue
        lab = DAYS_IS[r[0]] if len(r) == 1 else DAYS_IS[r[0]] + "-" + DAYS_IS[r[-1]]
        out.append(lab + " " + ivs_text(days[r[0]]))
    return ", ".join(out)


def merge(ivs):
    out = []
    for o, c in sorted(ivs, key=lambda x: (x[0], x[1] if x[1] is not None else 1e9)):
        if out and out[-1][1] is not None and o <= out[-1][1]:
            pc = out[-1][1]
            out[-1] = (out[-1][0], None if c is None else max(pc, c))
        else:
            out.append((o, c))
    return out


def trustworthy(days):
    """Trúverðugt: 7 dagar, hver dagur með tíma eða lokaður, opnun fyrir lokun, engar tölur utan 0–29 klst., einhver dagur opinn."""
    if not isinstance(days, list) or len(days) != 7:
        return False, "ekki 7 dagar"
    if all(not d for d in days):
        return False, "enginn dagur opinn"
    for d in days:
        if d is None:
            return False, "dagur hvorki með tíma né lokaður"
        for o, c in d:
            if not (0 <= o < 1440):
                return False, "opnun utan 0–24"
            if c is not None and not (o < c <= 29 * 60):
                return False, "lokun ekki á eftir opnun eða utan 0–29 klst."
    return True, ""


def week_minutes(days):
    return sum((c if c is not None else 1440) - o for d in days for o, c in d)


def open_days(days):
    return sum(1 for d in days if d)


def big_change(old, new):
    """Stór breyting: opnum dögum fækkar/fjölgar um 2+ eða vikulegur opnunartími breytist um meira en 40%."""
    if not old:
        return False
    od, nd = open_days(old), open_days(new)
    om, nm = week_minutes(old), week_minutes(new)
    if abs(od - nd) >= 2:
        return "opnir dagar %d → %d" % (od, nd)
    if om and abs(nm - om) / om > 0.40:
        return "vikulegur opnunartími %d → %d klst." % (round(om / 60), round(nm / 60))
    return False


# ---- Lesari fyrir opnunartíma í texta (enska og íslenska) ----
_B = r"(?<![a-záðéíóúýþæö])"
_E = r"(?![a-záðéíóúýþæö])"
DAY_RE = [
    r"mon(?:day)?s?|mán(?:ud(?:ag(?:a|ur|s|ar|inn|ana)?)?)?",
    r"tue(?:s(?:day)?)?s?|þri(?:ðjud(?:ag(?:a|ur|s|ar|inn|ana)?)?)?",
    r"wed(?:nesday)?s?|mið(?:vikud(?:ag(?:a|ur|s|ar|inn|ana)?)?)?",
    r"thu(?:r(?:s(?:d(?:ay)?)?)?)?s?|fim(?:mtud(?:ag(?:a|ur|s|ar|inn|ana)?)?)?",
    r"fri(?:d(?:ay)?)?s?|fös(?:tud(?:ag(?:a|ur|s|ar|inn|ana)?)?)?",
    r"sat(?:urd(?:ay)?)?s?|lau(?:gard(?:ag(?:a|ur|s|ar|inn|ana)?)?)?",
    r"sun(?:d(?:ay)?)?s?|sun(?:nud(?:ag(?:a|ur|s|ar|inn|ana)?)?)?",
]
_DAY_ALT = "|".join("(?:%s)" % d for d in DAY_RE)
GROUPS = [
    (r"daily|every\s*day|all\s+days|7\s+days\s+a\s+week|seven\s+days\s+a\s+week|alla\s+daga|alla\s+daga\s+vikunnar", range(7)),
    (r"weekdays?|virka\s+daga|virkir\s+dagar|virkum\s+dögum", range(5)),
    (r"weekends?|um\s+helgar|helgar|helgina|helgi", (5, 6)),
]
TOKEN = re.compile(
    r"(?P<time>(?<![\d.])(?<!\d:)(\d{1,2})(?:[.:](\d{2}))?\s*(?:-|–|—|until|til|to)\s*(\d{1,2})(?:[.:](\d{2}))?(?![\d:]))"
    r"|(?P<group>" + _B + "(?:" + "|".join(g for g, _ in GROUPS) + ")" + _E + ")"
    r"|(?P<drange>" + _B + "(?:" + _DAY_ALT + r")\.?" + _E + r"\s*(?:-|–|—|to|til)\s*(?:" + _DAY_ALT + r")\.?" + _E + ")"
    r"|(?P<day>" + _B + "(?:" + _DAY_ALT + r")\.?" + _E + ")"
    r"|(?P<closed>" + _B + r"(?:closed|lokað|lokad)" + _E + ")"
    r"|(?P<skip>" + _B + r"(?:bar|pub|happy\s+hour|soup|súpa|súpur|súpan|catering)" + _E + ")"
    r"|(?P<sep>[.;!?](?!\d))"
    r"|(?P<amp>&|\+|,|/|" + _B + r"(?:and|og)" + _E + ")"
    r"|(?P<num>\d+)"
    r"|(?P<word>[^\W\d_]+)",
    re.I,
)


def _day_index(word):
    w = word.lower().rstrip(".")
    for i, rx in enumerate(DAY_RE):
        if re.fullmatch(rx, w):
            return i
    return None


def _dayset(m):
    if m.group("group"):
        g = m.group("group").lower()
        for rx, ds in GROUPS:
            if re.fullmatch(rx, g):
                return set(ds)
    if m.group("drange"):
        a, b = re.split(r"\s*(?:-|–|—|to|til)\s*", m.group("drange"), maxsplit=1, flags=re.I)
        i, j = _day_index(a), _day_index(b)
        if i is None or j is None:
            return None
        out, k = set(), i
        while True:
            out.add(k)
            if k == j:
                break
            k = (k + 1) % 7
        return out
    if m.group("day"):
        i = _day_index(m.group("day"))
        return {i} if i is not None else None
    return None


FILLER = {"on", "á", "um", "every", "opið", "open", "frá", "from"}


def hours_start(text):
    """Staður í textanum þar sem fyrsti vikudagur kemur rétt á undan tíma (sleppir lýsingu á undan)."""
    toks = list(TOKEN.finditer(text))
    for n, m in enumerate(toks):
        if m.group("time"):
            nxt = [x for x in toks[n + 1:n + 6] if not (x.group("time") or x.group("amp") or (x.group("word") or "").lower() in FILLER)]
            if nxt and (nxt[0].group("group") or nxt[0].group("drange") or nxt[0].group("day")):
                return m.start()
        if m.group("group") or m.group("drange") or m.group("day"):
            for m2 in toks[n + 1:n + 6]:
                if m2.group("time"):
                    return m.start()
                if m2.group("sep") or m2.group("num"):
                    break
    return None


def parse_text(text, start=None):
    """Les opnunartíma úr frjálsum texta. Skilar (dagar, ástæða). dagar=None ef ekki tókst."""
    if not text:
        return None, "enginn texti"
    t = html.unescape(text).replace("\xa0", " ").replace("\u200b", "")
    t = re.sub(r"\([^)]*\)", " ", t)        # sviga-athugasemdir (t.d. „lunch 12-14“) eru ekki opnunartími
    t = re.sub(r"(?i)\bkl\.?\s*", "", t)
    t = re.sub(r"(\d)\s+([.:]\d\d)(?!\d)", r"\1\2", t)   # „20 :00“ → „20:00“
    t = re.sub(r"(?i)\bnoon\b", "12", t)
    t = re.sub(r"(?i)\bmidnight\b|\bmiðnætti\b", "24", t)
    if start:
        i = t.lower().find(start.lower())
        if i < 0:
            return None, "upphafsorð fannst ekki"
        t = t[i:]
    else:
        i = hours_start(t)
        if i is None:
            return None, "enginn vikudagur með tíma"
        t = t[i:]
    days = [None] * 7
    cur, cur_time, prev, prev2 = None, False, None, None
    skip, skip_used, pend_closed, orphan = False, False, False, 0
    pend_times, pend_ok = [], False   # tímar á undan vikudegi („11.30-13.30 & 17-19 on weekdays“)
    for m in TOKEN.finditer(t):
        kind = m.lastgroup
        if kind in ("group", "drange", "day"):
            ds = _dayset(m)
            if ds is None:
                continue
            if pend_times and pend_ok:
                for d in ds:
                    days[d] = (days[d] or []) + pend_times
                orphan -= len(pend_times)
                pend_times, pend_ok = [], False
                cur, cur_time = set(ds), True
                prev2, prev = prev, "day"
                continue
            if skip and skip_used:
                skip = False
            if pend_closed:
                for d in ds:
                    days[d] = days[d] or []
                pend_closed, cur, cur_time = False, None, False
            elif prev == "amp" and prev2 == "day" and cur is not None and not cur_time:
                cur |= ds
            else:
                cur, cur_time = set(ds), False
            prev2, prev = prev, "day"
            continue
        if kind == "time":
            h1, m1, h2, m2 = m.group(2), m.group(3), m.group(4), m.group(5)
            h1, h2 = int(h1), int(h2)
            if h1 > 24 or h2 > 29:
                return None, "tala utan 0–29 klst. (%s)" % m.group(0)
            o, c = h1 * 60 + int(m1 or 0), h2 * 60 + int(m2 or 0)
            if c <= o:
                c += 1440
            if skip:
                skip_used = True
            elif cur is None:
                orphan += 1
                pend_times.append((o, c))
                pend_ok = True
            else:
                for d in cur:
                    days[d] = (days[d] or []) + [(o, c)]
                cur_time = True
        elif kind == "closed":
            if prev == "day" and cur is not None and not cur_time:
                for d in cur:
                    days[d] = days[d] or []
                cur = None
            else:
                pend_closed = True
        elif kind == "skip":
            skip, skip_used = True, False
        elif kind == "sep":
            skip, cur, cur_time, pend_closed = False, None, False, False
        elif kind == "amp":
            prev2, prev = prev, "amp"
            continue
        elif kind == "word" and m.group(0).lower() in FILLER:
            continue
        if kind != "time":
            pend_ok = False
        prev2, prev = prev, kind
    if orphan:
        return None, "tími án vikudags"
    if all(d is None for d in days):
        return None, "enginn dagur fannst"
    days = [merge(d) if d else [] for d in days]   # dagar sem ekki eru nefndir = lokað
    ok, why = trustworthy(days)
    return (days, "") if ok else (None, why)


# ---- JSON-LD (schema.org) ----
LD_DAYS = {"monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3, "friday": 4, "saturday": 5, "sunday": 6,
           "mo": 0, "tu": 1, "we": 2, "th": 3, "fr": 4, "sa": 5, "su": 6}


def _ld_objs(text):
    for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', text or "", re.S | re.I):
        try:
            data = json.loads(m.group(1).strip())
        except Exception:
            continue
        stack = [data]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack += x
            elif isinstance(x, dict):
                yield x
                stack += [v for v in x.values() if isinstance(v, (list, dict))]


def parse_jsonld(text, on=None):
    on = on or today()
    for obj in _ld_objs(text):
        spec = obj.get("openingHoursSpecification")
        if spec:
            spec = spec if isinstance(spec, list) else [spec]
            days, any_ = [[] for _ in range(7)], False
            for s in spec:
                if not isinstance(s, dict):
                    continue
                vf, vt = s.get("validFrom"), s.get("validThrough")
                try:
                    if vf and date.fromisoformat(str(vf)[:10]) > on:
                        continue
                    if vt and date.fromisoformat(str(vt)[:10]) < on:
                        continue
                    if vf and vt and (date.fromisoformat(str(vt)[:10]) - date.fromisoformat(str(vf)[:10])).days < 14:
                        continue  # stakur dagur (hátíð) – ekki venjulegur opnunartími
                except ValueError:
                    continue
                dw = s.get("dayOfWeek") or []
                dw = dw if isinstance(dw, list) else [dw]
                o, c = str(s.get("opens") or "")[:5], str(s.get("closes") or "")[:5]
                if not re.fullmatch(r"\d{1,2}:\d\d", o) or not re.fullmatch(r"\d{1,2}:\d\d", c):
                    continue
                om, cm = _min(o), _min(c)
                for d in dw:
                    i = LD_DAYS.get(str(d).rstrip("/").split("/")[-1].lower())
                    if i is None:
                        continue
                    any_ = True
                    if om == cm == 0:
                        continue  # 00:00–00:00 = lokað
                    if c in ("23:59",):
                        cm = 1440
                    days[i].append((om, cm if cm > om else cm + 1440))
            if any_:
                days = [merge(d) for d in days]
                if trustworthy(days)[0]:
                    return days, "openingHoursSpecification"
        oh = obj.get("openingHours")
        if oh:
            oh = oh if isinstance(oh, list) else [oh]
            days, any_ = [[] for _ in range(7)], False
            for s in oh:
                for part in re.split(r"\s*[;,]\s*(?=[A-Za-z])", str(s)):
                    m = re.match(r"^([A-Za-z,\- ]+)\s+(\d{1,2}:\d\d)\s*-\s*(\d{1,2}:\d\d)$", part.strip())
                    if not m:
                        continue
                    ds = set()
                    for g in m.group(1).replace(" ", "").split(","):
                        a, _, b = g.partition("-")
                        i, j = LD_DAYS.get(a.lower()), LD_DAYS.get((b or a).lower())
                        if i is None or j is None:
                            continue
                        k = i
                        while True:
                            ds.add(k)
                            if k == j:
                                break
                            k = (k + 1) % 7
                    om, cm = _min(m.group(2)), _min(m.group(3))
                    for d in ds:
                        any_ = True
                        days[d].append((om, cm if cm > om else cm + 1440))
            if any_:
                days = [merge(d) for d in days]
                if trustworthy(days)[0]:
                    return days, "openingHours"
    return None, "engin JSON-LD opnunartími"


def page_text(raw):
    s = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", raw or "")
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"(?i)</(p|div|li|tr|h\d|section|dt|dd|table)>", "\n", s)
    s = re.sub(r"(?i)</t[dh]>", " ", s)
    s = html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("\u00ad", "").replace("\xa0", " ").replace("\u200b", "")
    s = re.sub(r"[ \t]+", " ", s)
    return re.sub(r"\s*\n\s*", "\n", s).strip()


def block(text, fra, til=None, maxlen=500):
    """Texti frá upphafsorði („Opnunartímar“) að lokaorði eða mest maxlen stafir."""
    low = text.lower()
    i = low.find(fra.lower())
    if i < 0:
        return None
    j = low.find(til.lower(), i + len(fra)) if til else -1
    return text[i + len(fra): j if j > 0 else i + len(fra) + maxlen]


# ---- Sérsniðnir lesarar fyrir síður sem almenni lesarinn ræður ekki við (stilling "lesari": "<nafn>") ----
def _greifinn(txt):
    # „Opnunartími í sal og TakeAway / Opið 11:30-21:00 / Fös og Lau til 22:00“
    m = re.search(r"í sal og TakeAway\s*Opið\s*(\d{1,2}:\d\d)\s*-\s*(\d{1,2}:\d\d)\s*Fös og Lau til\s*(\d{1,2}:\d\d)", txt, re.I)
    if not m:
        return None, "snið síðunnar hefur breyst"
    o, c, c2 = _min(m.group(1)), _min(m.group(2)), _min(m.group(3))
    days = [[(o, c)] for _ in range(7)]
    days[4] = days[5] = [(o, c2)]
    ok, why = trustworthy(days)
    return (days, "") if ok else (None, why)


def _terian(txt):
    # /opnunartimar: fyrst bröns-tafla, svo hádegis/kvöldverðartafla (MÁN Lokað … SUN 11:30-21:00), svo „MORGUNVERÐUR alla daga 07:00-10:00“
    parts = re.split(r"MÁN\s+Lokað", txt)
    if len(parts) < 3:
        return None, "snið síðunnar hefur breyst"
    d, why = parse_text("MÁN Lokað" + parts[2].split("Opnunartímar")[0], "MÁN")
    m = re.search(r"MORGUNVERÐUR\s*alla daga\s*(\d{1,2}:\d\d)\s*-\s*(\d{1,2}:\d\d)", txt)
    if not d or not m:
        return None, why or "morgunverður fannst ekki"
    bo, bc = _min(m.group(1)), _min(m.group(2))
    days = [merge(x + [(bo, bc)]) for x in d]
    ok, why = trustworthy(days)
    return (days, "") if ok else (None, why)


def _isbudin(txt):
    # Vetrar- og sumartímar á sömu síðu; sumartímar gilda í júní–ágúst
    seg = block(txt, "Sumar", "Glerártorg") if today().month in (6, 7, 8) else block(txt, "Vetur", "Sumar")
    return parse_text(seg) if seg else (None, "Vetur/Sumar fannst ekki")


CUSTOM = {"greifinn": _greifinn, "terian": _terian, "isbudin": _isbudin}


def read_site(net, cfg):
    """a) Heimasíða: JSON-LD fyrst, svo opnunartímablokk í HTML (stillingar: url, fra, til, lesari)."""
    code, raw = net.get(cfg["url"])
    if code != 200 or not raw:
        return None, "heimasíða svaraði %s" % ("ekki" if code == 0 else "bannað í robots.txt" if code == -1 else code), None
    if cfg.get("lesari") in CUSTOM:
        d, why = CUSTOM[cfg["lesari"]](page_text(raw))
        return d, (why if not d else "sérlesari"), raw
    if cfg.get("lesari", "jsonld") in ("jsonld", "bæði"):
        d, why = parse_jsonld(raw)
        if d:
            return d, "JSON-LD", raw
        if cfg.get("lesari") == "jsonld" and not cfg.get("fra"):
            return None, why, raw
    txt = page_text(raw)
    seg = block(txt, cfg["fra"], cfg.get("til")) if cfg.get("fra") else txt
    if seg is None:
        return None, "„%s“ fannst ekki á síðunni" % cfg["fra"], raw
    d, why = parse_text(seg, cfg.get("byrja"))
    return d, (why if not d else "texti"), raw


# =====================================================================================
# Hátíðisdagar (sama regla og á vefnum)
# =====================================================================================
def easter(y):
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    return date(y, (h + l - 7 * m + 114) // 31, (h + l - 7 * m + 114) % 31 + 1)


def holidays(y):
    E, H = easter(y), {}

    def first(mo, wd, frm=1):
        d = date(y, mo, frm)
        while d.weekday() != wd:
            d += timedelta(days=1)
        return d
    H[date(y, 1, 1)] = "nýársdagur"
    H[E - timedelta(3)], H[E - timedelta(2)], H[E], H[E + timedelta(1)] = "skírdagur", "föstudagurinn langi", "páskadagur", "annar í páskum"
    H[first(4, 3, 19)] = "sumardagurinn fyrsti"
    H[date(y, 5, 1)] = "1. maí"
    H[E + timedelta(39)], H[E + timedelta(49)], H[E + timedelta(50)] = "uppstigningardagur", "hvítasunnudagur", "annar í hvítasunnu"
    sjo = first(6, 6)
    if sjo == E + timedelta(49):
        sjo += timedelta(7)
    H[sjo] = "sjómannadagurinn"
    H[date(y, 6, 17)] = "17. júní"
    H[first(8, 0)] = "frídagur verslunarmanna"
    for d, n in ((23, "Þorláksmessa"), (24, "aðfangadagur"), (25, "jóladagur"), (26, "annar í jólum"), (30, "30. desember"), (31, "gamlársdagur")):
        H[date(y, 12, d)] = n
    return H


def big_feasts(t):
    """Jól, áramót og páskar sem hefjast innan 7 daga: (heiti, fyrsti dagur, allir dagar)."""
    out = []
    for y in (t.year, t.year + 1):
        E = easter(y)
        for name, days in (("jól", [date(y, 12, d) for d in (23, 24, 25, 26)]),
                           ("áramót", [date(y, 12, 30), date(y, 12, 31), date(y + 1, 1, 1)]),
                           ("páska", [E - timedelta(3), E - timedelta(2), E, E + timedelta(1)])):
            if 0 < (days[0] - t).days <= 7:
                out.append((name, days[0], days))
    return out


HOL_WORDS = re.compile(r"aðfangadag|jóladag|annan í jólum|annar í jólum|þorláksmess|gamlársdag|nýársdag|jól|áramót|páska|skírdag|"
                       r"christmas|new year|easter|xmas", re.I)


MONTHS_IS = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "maí": 5, "mai": 5, "jún": 6, "júl": 7, "ágú": 8, "sep": 9, "okt": 10, "nóv": 11, "des": 12, "dec": 12}


def holiday_snippets(text, t=None):
    """Línur á heimasíðu sem nefna hátíð og tíma/lokun. Línur með liðnu ártali (t.d. „Jól 2025“ árið 2026) eru hunsaðar."""
    t = t or today()
    out = []
    for ln in re.split(r"\n", text or ""):
        ln = ln.strip()
        if not (10 < len(ln) < 300 and HOL_WORDS.search(ln) and re.search(r"\d{1,2}[.:]?\d{0,2}\s*[-–]\s*\d{1,2}|lokað|closed", ln, re.I)):
            continue
        if any(int(y) < t.year for y in re.findall(r"\b(20\d\d)\b", ln)):
            continue
        out.append(ln)
    return out[:8]


def holiday_guess(line, t=None):
    """„24. til 25. desember (Aðfangadagur og jóladagur): lokað“ → {"2026-12-24": "lokað", "2026-12-25": "lokað"}. Tómt ef óljóst."""
    t = t or today()
    m = re.search(r"(\d{1,2})\.\s*(?:(?:til|og|-|–)\s*(\d{1,2})\.\s*)?(jan|feb|mar|apr|maí|mai|jún|júl|ágú|sep|okt|nóv|des|dec)\w*", line, re.I)
    if not m:
        return {}
    mo = MONTHS_IS[m.group(3).lower()[:3]]
    y = t.year + (1 if mo < t.month - 6 else 0)
    d1, d2 = int(m.group(1)), int(m.group(2) or m.group(1))
    rest = line[m.end():]
    if re.search(r"lokað|closed", rest, re.I):
        val = "lokað"
    else:
        tm = re.search(r"(\d{1,2})(?:[.:](\d\d))?\s*[-–]\s*(\d{1,2})(?:[.:](\d\d))?", rest)
        if not tm:
            return {}
        o, c = int(tm.group(1)) * 60 + int(tm.group(2) or 0), int(tm.group(3)) * 60 + int(tm.group(4) or 0)
        val = ivs_text([(o, c if c > o else c + 1440)])
    try:
        return {date(y, mo, d).isoformat(): val for d in range(d1, d2 + 1)}
    except ValueError:
        return {}


# =====================================================================================
# Skrár
# =====================================================================================
def load(fn, default):
    try:
        with open(fn, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except Exception as e:
        print("X  %s: ógild skrá (%s) – hunsuð" % (fn, e))
        return None


def save(fn, data):
    tmp = fn + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
    os.replace(tmp, fn)


def slugify(s):
    s = unicodedata.normalize("NFKD", s.lower().replace("ð", "d").replace("þ", "th").replace("æ", "ae").replace("ö", "o"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def h8(s):
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]


def targets(stadir):
    """Opnunartímaeiningar: venjulegur staður, eða hvert heimilisfang staðar sem hefur "loc" (t.d. Brauðgerðarhúsið:
    Sunnuhlíð 12 og Hafnarstræti 108 – eitt spjald og einn geiri á hjólinu, en hvort heimilisfang hefur eigin tíma og heimild).
    Heimilisföngin fá tímabundið "id" (staður:k) og "n" meðan keyrt er; strip_targets() fjarlægir þau fyrir vistun."""
    out = []
    for v in stadir:
        if isinstance(v.get("loc"), list) and v["loc"]:
            for L in v["loc"]:
                L["id"], L["n"] = "%s:%s" % (v["id"], L["k"]), "%s (%s)" % (v["n"], L.get("a") or L["k"])
                out.append(L)
        else:
            out.append(v)
    return out


def strip_targets(stadir):
    for v in stadir:
        for L in v.get("loc") or []:
            L.pop("id", None)
            L.pop("n", None)


# =====================================================================================
# Tillögur (samþykkt / hafnað)
# =====================================================================================
def guess_type(text):
    t = text.lower()
    if re.search(r"ice ?cream|ísbúð|gelato", t):
        return "is", "Ísbúð"
    if re.search(r"bakery|bakarí", t):
        return "kaffi", "Bakarí"
    if re.search(r"caf[eé]|coffee|kaffi", t):
        return "kaffi", "Kaffihús"
    if re.search(r"pizza", t):
        return "fljot", "Pítsustaður"
    if re.search(r"kebab", t):
        return "fljot", "Kebab"
    if re.search(r"burger|grill|hot ?dog|take.?away|fast", t):
        return "fljot", "Skyndibiti"
    return "mat", "Veitingastaður"


def apply_answers(data, till, sersok, changes, t):
    """Tillögur með "svar": "já" eru framkvæmdar, "nei" fara á listann yfir hafnaðar (koma ekki aftur)."""
    keep, done = [], []
    by_id = {v["id"]: v for v in data["stadir"]}
    by_unit = {u["id"]: u for u in targets(data["stadir"])}  # breyting getur átt við eitt heimilisfang staðar með "loc"
    for p in till.get("bida", []):
        ans = str(p.get("svar", "")).strip().lower()
        if ans in ("nei", "no", "n"):
            till.setdefault("hafnad", []).append(p["lykill"])
            done.append("Hafnað: " + p.get("lysing", p["lykill"]))
            continue
        if ans not in ("já", "ja", "j", "yes"):
            keep.append(p)
            continue
        kind = p.get("tegund")
        if kind == "nýr":
            v = dict(p["drog"])
            v["id"] = v.get("id") or slugify(v["n"])
            while v["id"] in by_id:
                v["id"] += "-2"
            data["stadir"].append(v)
            by_id[v["id"]] = v
            done.append("Bætt við: " + v["n"])
            changes.append({"dags": t.isoformat(), "stadur": v["id"], "gamalt": None, "nytt": v.get("h"), "upptok": "samþykkt tillaga (nýr staður)"})
        elif kind == "gæti verið lokaður" and p.get("stadur") in by_id:
            v = by_id.pop(p["stadur"])
            data["stadir"] = [x for x in data["stadir"] if x["id"] != v["id"]]
            done.append("Tekinn út: " + v["n"])
            changes.append({"dags": t.isoformat(), "stadur": v["id"], "gamalt": v.get("h"), "nytt": None, "upptok": "samþykkt tillaga (lokaður)"})
        elif kind == "breyting" and p.get("stadur") in by_unit:
            v = by_unit[p["stadur"]]
            changes.append({"dags": t.isoformat(), "stadur": v["id"], "gamalt": v.get("h"), "nytt": p["nytt"], "upptok": p.get("upptok", "") + " (samþykkt)"})
            v["h"], v["verified"], v["src"] = p["nytt"], p.get("dags", t.isoformat()), p.get("src", v.get("src"))
            done.append("Breytt: " + v["n"])
        elif kind == "hátíð" and p.get("tillaga"):
            for dk, val in p["tillaga"].items():
                sersok.setdefault(dk, {})[p["stadur"]] = val
            done.append("Hátíðartímar settir inn: " + p.get("lysing", ""))
        else:
            keep.append(p)
            continue
        till.setdefault("hafnad", []).append(p["lykill"])  # sama tillaga kemur ekki aftur
    till["bida"] = keep
    return done


# Heimildir fyrir opnunartíma: heimasíða (lesin sjálfvirkt) og Google (aðeins handvirkt, reiturinn "handvirkt").
SRC_LABEL = {"vefur": "heimasíða", "google": "Google-skráning"}


def handvirkt(v):
    """Handvirk skráning staðarins (reiturinn "handvirkt" í matur.json), ef hún er gild."""
    hv = v.get("handvirkt")
    return hv if isinstance(hv, dict) and hv.get("h") and parse_compact(hv["h"]) and hv.get("dags") else None


def decide(v, res, t, stale_days):
    """Hvaða tímar gilda fyrir staðinn í dag.
    res = (dagar, "vefur", slóð, staðfest-dags) ef heimasíðan var lesin, annars None.
    Skilar ("handvirkt", hv), ("nota", res), ("halda", ástæða) eða ("ostadfest", ástæða)."""
    hv = handvirkt(v)
    if hv and not res:
        # Aðeins heimasíða staðarins má skrifa yfir handvirka skráningu.
        if v.get("src") == "vefur" and (v.get("verified") or "") > hv["dags"]:
            return "halda", "heimasíðan staðfesti nýrri tíma en handvirku skráninguna"
        return "handvirkt", hv
    if res:
        return "nota", res
    if v.get("h") and v.get("src") not in SRC_LABEL:
        # Tímar úr heimild sem er ekki treyst (gamla PDF-ið / Visit Akureyri) eru fjarlægðir.
        return "ostadfest", "engin traust heimild"
    return "halda", "heimasíðan svaraði ekki í dag" if v.get("h") else "engin heimild"


def _hatid_prefix(lykill):
    """„hatid:bautinn:b257b702“ → „hatid:bautinn:“ (sami staður, óháð texta). Annars None."""
    m = re.match(r"(hatid:[^:]+:)", lykill or "")
    return m.group(1) if m else None


def dedupe_hatid(till):
    """Aðeins EIN hátíðartillaga á stað bíður: sú nýjasta (síðust í listanum). Áður bættist ný við í hvert sinn sem
    heimasíðan bætti við línu (t.d. 31.12., svo 1.1.) og eldri sátu eftir – sama tillagan birtist þrisvar. Ósvaraðar eldri eru felldar út."""
    bida = till.get("bida", [])
    last = {}
    for i, x in enumerate(bida):
        pre = _hatid_prefix(x.get("lykill"))
        if pre:
            last[pre] = i
    keep = [x for i, x in enumerate(bida)
            if not _hatid_prefix(x.get("lykill")) or last[_hatid_prefix(x["lykill"])] == i or str(x.get("svar", "")).strip()]
    n = len(bida) - len(keep)
    till["bida"] = keep
    return n


def propose(till, p):
    """Bætir við tillögu nema hún bíði þegar eða hafi verið afgreidd áður.
    Hátíðartillaga kemur Í STAÐ eldri ósvaraðrar tillögu sama staðar (texti heimasíðunnar breyttist)."""
    if p["lykill"] in till.get("hafnad", []) or any(x["lykill"] == p["lykill"] for x in till.get("bida", [])):
        return False
    pre = _hatid_prefix(p["lykill"])
    if pre:
        till["bida"] = [x for x in till.get("bida", []) if not (x.get("lykill", "").startswith(pre) and not str(x.get("svar", "")).strip())]
    p.setdefault("svar", "")
    till.setdefault("bida", []).append(p)
    return True


# =====================================================================================
# Aðalkeyrsla
# =====================================================================================
def run(net):
    t = today()
    data = load(F_DATA, None)
    if not data or not isinstance(data.get("stadir"), list) or not data["stadir"]:
        print("X  matur.json vantar eða er ógild – hætti án breytinga")
        return 1
    stale_days = int(data.get("ostadfest_dagar") or 120)
    sersok = load(F_SERSOK, {}) or {}
    till = load(F_TILL, None) or {"_lesa": "", "bida": [], "hafnad": []}
    breyt = load(F_BREYT, []) or []
    stada = load(F_STADA, {}) or {}
    stada.setdefault("villur", {})
    rep = {"upptok": {}, "breytingar": [], "storar": [], "ny_till": [], "lesvillur": {}, "afgreitt": []}
    changes = []

    rep["afgreitt"] = apply_answers(data, till, sersok, changes, t)
    n_dup = dedupe_hatid(till)
    if n_dup:
        print("   Eldri hátíðartillögur felldar út (ný útgáfa sama staðar): %d" % n_dup)

    # ---- Hver staður: heimasíða (sjálfvirkt) → handvirk skráning (Google o.fl.) → annars óstaðfestur ----
    news = load("news.json", []) or []
    feast_season = (t.month == 12 and t.day >= 1) or (t.month == 1 and t.day <= 6) or any(n == "páska" for n, _, _ in big_feasts(t + timedelta(14)))
    for v in targets(data["stadir"]):
        src = v.get("sources") or {}
        old = parse_compact(v.get("h"))
        res = None  # (dagar, "vefur", slóð, staðfest-dags)
        if src.get("vefur"):
            d, why, raw = read_site(net, src["vefur"])
            if d:
                res = (d, "vefur", src["vefur"]["url"], t.isoformat())
                stada["villur"].pop(v["id"], None)
            else:
                stada["villur"][v["id"]] = stada["villur"].get(v["id"], 0) + 1
                rep["lesvillur"][v["id"]] = [why]
            if raw and feast_season:
                sns = holiday_snippets(page_text(raw), t)
                guess = {}
                for sn in sns:
                    guess.update(holiday_guess(sn, t))
                # aðeins dagar sem eru ekki þegar skráðir í matur_sersok.json
                guess = {k: x for k, x in guess.items() if v["id"] not in (sersok.get(k) or {}) and k >= t.isoformat()}
                if sns and (guess or not any(isinstance(x, dict) and v["id"] in x for k, x in sersok.items() if k >= t.isoformat())):
                    if propose(till, {"lykill": "hatid:%s:%s" % (v["id"], h8("|".join(sns))), "tegund": "hátíð", "stadur": v["id"],
                                      "lysing": "%s: hátíðartímar á heimasíðu" % v["n"], "texti": sns, "slod": src["vefur"]["url"], "tillaga": guess,
                                      "hvad_gerist": "já = dagarnir í \"tillaga\" fara í matur_sersok.json og birtast á vefnum. Lagaðu \"tillaga\" fyrst ef lesturinn er rangur. nei = ekkert gerist."}):
                        rep["ny_till"].append("Hátíðartímar á heimasíðu %s" % v["n"])
        else:
            stada["villur"].pop(v["id"], None)
        act, x = decide(v, res, t, stale_days)
        if act == "handvirkt":
            hv = x
            rep["upptok"][v["id"]] = "handvirkt"
            if v.get("h") != hv["h"]:
                changes.append({"dags": t.isoformat(), "stadur": v["id"], "gamalt": v.get("h"), "nytt": hv["h"],
                                "upptok": "handvirk skráning (%s, %s)" % (hv.get("heimild") or SRC_LABEL.get(hv.get("src"), "?"), hv["dags"])})
                rep["breytingar"].append("%s: „%s“ → „%s“ (handvirk skráning)" % (v["n"], v.get("h"), hv["h"]))
                v["h"] = hv["h"]
            v["src"], v["srcUrl"], v["lesid"] = hv.get("src") or "google", hv.get("slod"), hv["dags"]
            if (v.get("verified") or "") < hv["dags"]:
                v["verified"] = hv["dags"]
            continue
        if act == "ostadfest":
            rep["upptok"][v["id"]] = None
            changes.append({"dags": t.isoformat(), "stadur": v["id"], "gamalt": v.get("h"), "nytt": None, "upptok": "fjarlægt: " + x})
            rep["breytingar"].append("%s: „%s“ fjarlægt (%s)" % (v["n"], v.get("h"), x))
            v["h"], v["verified"], v["src"], v["srcUrl"], v["lesid"] = None, None, None, None, None
            continue
        if act == "halda":
            rep["upptok"][v["id"]] = None
            continue
        new, kind, url, ver = res
        rep["upptok"][v["id"]] = kind
        lesid = t.isoformat()
        if old == new:
            if (v.get("verified") or "") < ver:
                v["verified"] = ver
            v["src"], v["srcUrl"], v["lesid"] = kind, url, lesid
            continue
        nh = compact(new)
        big = big_change(old, new) if old else False
        if big:
            if propose(till, {"lykill": "breyting:%s:%s" % (v["id"], h8(nh)), "tegund": "breyting", "stadur": v["id"],
                              "lysing": "%s: stór breyting (%s)" % (v["n"], big), "gamalt": v.get("h"), "nytt": nh,
                              "upptok": "heimasíða", "slod": url, "src": kind, "dags": ver,
                              "hvad_gerist": "já = nýju tímarnir birtast. nei = gömlu tímarnir haldast (og þessi tillaga kemur ekki aftur)."}):
                rep["ny_till"].append("Stór breyting: %s (%s)" % (v["n"], big))
            rep["storar"].append("%s: „%s“ → „%s“ (%s, %s)" % (v["n"], v.get("h"), nh, big, url))
            continue
        changes.append({"dags": t.isoformat(), "stadur": v["id"], "gamalt": v.get("h"), "nytt": nh, "upptok": "heimasíða " + (url or "")})
        rep["breytingar"].append("%s: „%s“ → „%s“" % (v["n"], v.get("h"), nh))
        v["h"], v["verified"], v["src"], v["srcUrl"], v["lesid"] = nh, ver, kind, url, lesid

    # ---- Fréttir sem nefna stað og opnunartíma/hátíð (aðeins tillaga, aldrei birt sjálfkrafa) ----
    if feast_season:
        for a in news[:400]:
            txt = (a.get("title", "") + " " + a.get("summary", ""))
            if not re.search(r"opnunart|opið|lokað|jól|áramót|páska", txt, re.I):
                continue
            for v in data["stadir"]:
                if len(v["n"]) >= 4 and re.search(r"(?<!\w)" + re.escape(v["n"]) + r"(?!\w)", txt, re.I) and HOL_WORDS.search(txt):
                    if propose(till, {"lykill": "frett:%s:%s" % (v["id"], h8(a.get("link", ""))), "tegund": "hátíð", "stadur": v["id"],
                                      "lysing": "%s nefndur í frétt um hátíð/opnunartíma" % v["n"], "texti": a.get("title", ""), "slod": a.get("link", ""), "tillaga": {},
                                      "hvad_gerist": "Ekkert sjálfvirkt. Lestu fréttina og settu tímana í matur_sersok.json ef þeir eiga við."}):
                        rep["ny_till"].append("Frétt nefnir %s" % v["n"])

    # ---- Vikulegur samanburður við lista Visit Akureyri ----
    if not stada.get("va_listi") or (t - date.fromisoformat(stada["va_listi"])).days >= LIST_EVERY_DAYS:
        compare_va_list(net, data, till, stada, rep, t)

    # ---- Vikuleg athugun: nýir eða lokaðir staðir (AÐEINS tilkynning, breytir engu) ----
    if not stada.get("vikuleg") or (t - date.fromisoformat(stada["vikuleg"])).days >= LIST_EVERY_DAYS:
        weekly_check(net, data, stada, news, rep, t)
    strip_targets(data["stadir"])

    # ---- Vista ----
    breyt.extend(changes)
    data["stadir"].sort(key=lambda v: (["mat", "fljot", "kaffi", "is"].index(v.get("t", "mat")) if v.get("t") in ("mat", "fljot", "kaffi", "is") else 9, v["n"].lower()))
    save(F_DATA, data)
    save(F_SERSOK, sersok)
    till["_lesa"] = ("Tillögur sem bíða samþykkis. Breyttu \"svar\" í \"já\" til að samþykkja eða \"nei\" til að hafna, og vistaðu (Commit changes). "
                     "Næsta keyrsla (daglega) framkvæmir það. Hafnaðar og samþykktar tillögur fara á listann \"hafnad\" og koma ekki aftur.")
    save(F_TILL, till)
    save(F_BREYT, breyt[-2000:])
    stada["keyrt"] = t.isoformat()
    save(F_STADA, stada)
    report(data, stale_days, stada, till, rep, sersok, t, net)
    return 0


def compare_va_list(net, data, till, stada, rep, t):
    slugs, ok = [], True
    for u in VA_LISTS:
        code, raw = net.get(u)
        if code != 200 or not raw:
            ok = False
            continue
        for s in re.findall(r'href="/en/see-and-do/eat-drink/([a-z0-9\-]+)"', raw):
            if s not in slugs:
                slugs.append(s)
    if not ok or len(slugs) < 20:
        rep["va_listi_villa"] = "Listi Visit Akureyri náðist ekki (%d slóðir) – samanburði sleppt" % len(slugs)
        return
    stada["va_listi"] = t.isoformat()
    ours = {(v.get("sources") or {}).get("va"): v for v in data["stadir"] if (v.get("sources") or {}).get("va")}
    seen = stada.setdefault("va_skodad", {})
    for s in slugs:
        if s in ours or s in VA_NOT_PLACES or s in ALDREI_VA or ALDREI.search(s) or "va:" + s in seen:
            continue
        code, raw = net.get(VA_PAGE + s)
        if code != 200 or not raw:
            continue
        txt = page_text(raw)
        m = re.search(r'<div class="accommodation__left.*?(?=<div class="social__toolbox)', raw, re.S)
        body = page_text(m.group(0)) if m else txt
        pc = re.search(r"IS-(\d{3})", body)
        name = html.unescape(re.sub(r"<[^>]+>", "", (re.search(r"<h1[^>]*>(.*?)</h1>", raw, re.S) or [None, s])[1])).strip()
        if ALDREI.search(name):
            seen["va:" + s] = "aldrei (Hermann)"
            continue
        if (pc and pc.group(1) not in AK_POSTCODES) or OUTSIDE_WORDS.search(name + " " + body[:400]):
            seen["va:" + s] = "utan Akureyrarbæjar"
            continue
        if any(slugify(name)[:6] == slugify(v["n"])[:6] for v in data["stadir"]):
            seen["va:" + s] = "líklega sami og staður sem er þegar inni"
            continue
        lines = [ln for ln in body.split("\n") if len(ln) > 40 and not re.search(r"@|phone|e-mail|website|facebook", ln, re.I)]
        desc = re.split(r"(?<=[.!?])\s", lines[0])[0] if lines else ""
        ph = re.search(r"Phone:\s*(?:\(\+354\)\s*)?([\d ]{7,9})", body)
        ad = re.search(r"\n([^\n]{3,40}\d[^\n]{0,10})\nIS-\d{3}", body)
        site = re.search(r'(?:Website|Webpage):.*?href="(https?://[^"]+)"', raw, re.S)
        tp, c = guess_type(name + " " + desc)
        draft = {"id": slugify(name), "n": name, "t": tp, "c": c, "d": desc, "a": ad.group(1).strip() if ad else "", "p": ph.group(1).strip() if ph else "",
                 "h": None, "tags": [], "unc": "", "site": site.group(1) if site and "facebook" not in site.group(1) else "",
                 "sources": {"va": s}, "verified": None, "src": None, "srcUrl": None}
        if propose(till, {"lykill": "nyr:" + s, "tegund": "nýr", "lysing": "%s (nýr á lista Visit Akureyri)" % name, "slod": VA_PAGE + s, "drog": draft,
                          "athugasemd": "Lýsingin er drög úr enska textanum hjá Visit Akureyri – þýddu og lagaðu hana í \"drog\" áður en þú svarar já. Opnunartími er ekki tekinn frá Visit Akureyri: settu \"handvirkt\" eða \"sources.vefur\" inn, annars birtist staðurinn óstaðfestur.",
                          "hvad_gerist": "já = staðurinn birtist á vefnum með drögunum. nei = hann kemur ekki aftur."}):
            rep["ny_till"].append("Nýr staður: %s" % name)
        seen["va:" + s] = "tillaga"  # síðan er ekki sótt aftur í hverri viku
    # Staðir hjá okkur sem eru horfnir af lista Visit Akureyri
    for s, v in ours.items():
        if s not in slugs:
            if propose(till, {"lykill": "lokadur:%s:aflista" % v["id"], "tegund": "gæti verið lokaður", "stadur": v["id"],
                              "lysing": "%s: horfinn af lista Visit Akureyri" % v["n"], "slod": VA_PAGE + s,
                              "hvad_gerist": "já = staðurinn er tekinn út af vefnum. nei = hann helst inni (og þessi tillaga kemur ekki aftur)."}):
                rep["ny_till"].append("Gæti verið lokaður: %s (horfinn af lista Visit Akureyri)" % v["n"])


# =====================================================================================
# Vikuleg athugun: nýir eða lokaðir staðir – AÐEINS tilkynning (skýrsla + matur_tilkynning.md → GitHub-mál
# sem sendir Hermanni póst). Breytir aldrei matur.json. Sama atriðið er aðeins tilkynnt einu sinni (stada["tilkynnt"]).
# Heimildir: listi Visit Akureyri (compare_va_list, sama vika), fréttir síðustu 8 daga (news.json) og heimasíður staðanna.
# =====================================================================================
F_TILK = "matur_tilkynning.md"   # EKKI vistuð í repo (workflow býr til GitHub-mál úr henni)
_PW = r"(?:veitingasta[ðd]|veitingah[úu]s|kaffih[úu]s|bakar[íi]|ísbúð|mathöll|mathall|matsölusta[ðd]|skyndibita|pítsusta[ðd]|pizzasta[ðd]|kebab|bistr[óo]|matarvagn|veitingasöl)"
_GAP = r"\W+(?:[\w'’.-]+\W+){0,6}?"
NEW_NEWS = re.compile(r"(?<!\w)(?:nýr|ný|nýtt|nýir|nýjan|opna[rðs]?|opnaði|opnuðu|opnun|bæst|bætist)" + _GAP + _PW + r"|" + _PW + r"\w*" + _GAP + r"(?:opna[rðs]?|opnaði|opnuðu|opnað)(?!\w)"
                      r"|(?<!\w)(?:hefur|hafa) opnað (?:á|í|við)\s+(?:Glerártorg|Norðurtorg|Ráðhústorg|miðbæ|Akureyri|Hafnarstræti|Kaupang)", re.I)
CLOSED_NEWS = re.compile(r"(?<!\w)(?:lokar|lokað|lokaði|lokuðu|hætt|hættir|hættu|skellt í lás|gjaldþrot\w*)" + _GAP + _PW + r"|" + _PW + r"\w*" + _GAP + r"(?:lokar|lokað|lokaði|lokuðu|hætt\w*|skellt í lás|gjaldþrot\w*)(?!\w)", re.I)
CLOSED_SITE = re.compile(r"lokað varanlega|varanlega lokað|hætt(?:um|ir|ur)? (?:starfsemi|rekstri)|höfum lokað|höfum skellt í lás|permanently closed|closed permanently|we have closed|has closed its doors", re.I)
NOT_FOOD_NEWS = re.compile(r"sundlaug|skíð|hlíðarfjall|vínbúð|apótek|verslun\b|skóla|leikskól|banka|pósthús|veg(?:inn|urinn|i)?\b|snjófl|svell|sýning", re.I)
DEAD_WEEKS = 3   # heimasíða sem svarar ekki 3 vikur í röð er tilkynnt


def weekly_check(net, data, stada, news, rep, t):
    told = stada.setdefault("tilkynnt", {})
    dead = stada.setdefault("vefur_svarar_ekki", {})
    out = []

    def tell(key, text):
        if key in told or ALDREI.search(text):
            return
        told[key] = t.isoformat()
        out.append(text)

    # a) Listi Visit Akureyri (compare_va_list keyrir sömu viku): nýir staðir og staðir sem hurfu af listanum
    for x in rep.get("ny_till", []):
        if x.startswith("Nýr staður") or x.startswith("Gæti verið lokaður"):
            tell("va:" + h8(x), x + " – tillaga bíður í matur_tillogur.json")
    # b) Fréttir síðustu 8 daga sem segja frá opnun eða lokun veitingastaðar
    since = (t - timedelta(days=8)).isoformat()
    for a in news:
        if (a.get("date") or "")[:10] < since:
            continue
        txt = "%s. %s" % (a.get("title", ""), a.get("summary", ""))
        if NOT_FOOD_NEWS.search(a.get("title", "")):
            continue
        kind = "Lokun?" if CLOSED_NEWS.search(txt) else "Nýr staður?" if NEW_NEWS.search(txt) else None
        if kind:
            tell("frett:" + h8(a.get("link", "") or a.get("title", "")), "%s Frétt (%s): „%s“ %s" % (kind, a.get("source", "?"), a.get("title", "").strip(), a.get("link", "")))
    # c) Heimasíður staðanna: 404/410, „lokað varanlega“ á síðunni, eða svara ekki DEAD_WEEKS vikur í röð
    seen_url = {}
    for v in data["stadir"]:
        url = (v.get("site") or "").strip()
        if not url.startswith("http"):
            continue
        if url not in seen_url:
            seen_url[url] = net.get(url)
        code, raw = seen_url[url]
        if code in (404, 410):
            tell("vefur404:%s:%s" % (v["id"], t.isoformat()[:7]), "Gæti verið lokaður: heimasíða %s (%s) svarar %s" % (v["n"], url, code))
        elif code == 0:
            dead[v["id"]] = dead.get(v["id"], 0) + 1
            if dead[v["id"]] >= DEAD_WEEKS:
                tell("vefurdautt:%s:%s" % (v["id"], t.isoformat()[:7]), "Gæti verið lokaður: heimasíða %s (%s) hefur ekki svarað %d vikur í röð" % (v["n"], url, dead[v["id"]]))
        elif code == 200 and raw:
            dead.pop(v["id"], None)
            m = CLOSED_SITE.search(page_text(raw))
            if m:
                tell("vefurlokad:%s:%s" % (v["id"], h8(m.group(0))), "Gæti verið lokaður: heimasíða %s segir „%s“ (%s)" % (v["n"], m.group(0), url))
    stada["vikuleg"] = t.isoformat()
    rep["vikuleg"] = out
    if out:
        with open(F_TILK, "w", encoding="utf-8") as f:
            f.write("Vikuleg athugun á Matur-síðunni (%s) fann þetta. **Engu var breytt.** Þú ákveður hvort eitthvað á að fara inn eða út.\n\n" % t.isoformat())
            f.write("\n".join("- " + x for x in out) + "\n\n")
            f.write("Nýir staðir af lista Visit Akureyri bíða sem tillögur í matur_tillogur.json (\"svar\": \"já\"/\"nei\"). Flugkaffi er aldrei stungið upp á.\n")


def report(data, stale_days, stada, till, rep, sersok, t, net):
    places = targets(data["stadir"])
    names = {v["id"]: v["n"] for v in places}
    ver = [v for v in places if v.get("verified") and (t - date.fromisoformat(v["verified"])).days <= stale_days and v.get("h")]
    unver = [v for v in places if v not in ver]
    by = {"vefur": [], "handvirkt": [], None: []}
    for v in places:
        by[rep["upptok"].get(v["id"])].append(v["n"])
    L = ["# Matur – skýrsla %s" % t.isoformat(), ""]
    warn = len(unver) / max(1, len(places)) > UNVERIFIED_WARN
    if warn:
        L += ["> **VIÐVÖRUN:** %d af %d stöðum (%d%%) eru óstaðfestir (ekki staðfestir síðustu %d daga). Vefurinn sýnir „Opnunartími óstaðfestur“ hjá þeim." % (len(unver), len(places), round(100 * len(unver) / len(places)), stale_days), ""]
    L += ["## Yfirlit", "",
          "- Staðfestir opnunartímar síðustu %d daga: **%d af %d**" % (stale_days, len(ver), len(places)),
          "- Heimasíða staðarins: %d · handvirk skráning (Google o.fl.): %d · engin heimild í dag: %d" % (len(by["vefur"]), len(by["handvirkt"]), len(by[None])),
          "- Breytingar í dag: %d · Stórar breytingar sem bíða: %d · Tillögur sem bíða samþykkis: %d" % (len(rep["breytingar"]), len(rep["storar"]), len(till.get("bida", []))),
          ""]
    for name, _, days in big_feasts(t):
        missing = [v["n"] for v in places if not all(v["id"] in (sersok.get(d.isoformat()) or {}) for d in days)]
        if missing:
            L += ["> **Áminning:** Hátíðartímar vantar fyrir %d staði fyrir %s (%s). Settu þá í matur_sersok.json. Annars sýnir vefurinn „Óvíst í dag“ hjá þeim." % (len(missing), name, ", ".join(d.strftime("%d.%m.") for d in days)), ""]
    if rep.get("afgreitt"):
        L += ["## Afgreiddar tillögur", ""] + ["- " + x for x in rep["afgreitt"]] + [""]
    if rep["breytingar"]:
        L += ["## Breytingar síðasta sólarhring", ""] + ["- " + x for x in rep["breytingar"]] + [""]
    if rep["storar"]:
        L += ["## Stórar breytingar – EKKI birtar, bíða samþykkis í matur_tillogur.json", ""] + ["- " + x for x in rep["storar"]] + [""]
    streak = sorted(((n, stada["villur"][i]) for i, n in names.items() if stada["villur"].get(i, 0) >= FAIL_WARN_DAYS), key=lambda x: -x[1])
    if streak:
        L += ["## Ekki tókst að lesa nokkra daga í röð", ""] + ["- %s: %d dagar (%s)" % (n, d, "; ".join(rep["lesvillur"].get(next(k for k, x in names.items() if x == n), []))) for n, d in streak] + [""]
    if till.get("bida"):
        L += ["## Tillögur sem bíða samþykkis (matur_tillogur.json)", ""] + ["- %s: %s" % (p.get("tegund"), p.get("lysing")) for p in till["bida"]] + [""]
    if rep["ny_till"]:
        L += ["Nýjar tillögur í dag: " + "; ".join(rep["ny_till"]), ""]
    L += ["## Upptök hvers staðar", "",
          "- **Heimasíða:** " + (", ".join(by["vefur"]) or "–"),
          "- **Handvirk skráning:** " + (", ".join("%s (%s)" % (v["n"], SRC_LABEL.get(v["handvirkt"].get("src"), "?")) for v in places if rep["upptok"].get(v["id"]) == "handvirkt") or "–"),
          "- **Engin heimild í dag:** " + (", ".join(by[None]) or "–"),
          "- **Óstaðfestir núna (vefurinn sýnir „Opnunartími óstaðfestur“):** " + (", ".join(v["n"] for v in unver) or "–"), ""]
    if rep.get("vikuleg") is not None:
        L += ["## Vikuleg athugun: nýir eða lokaðir staðir (aðeins tilkynning, engu breytt)", ""] + (["- " + x for x in rep["vikuleg"]] or ["- Ekkert nýtt þessa vikuna."]) + [""]
    if rep.get("va_listi_villa"):
        L += ["", "- " + rep["va_listi_villa"]]
    if net.log:
        L += ["", "<details><summary>Netvillur (%d)</summary>" % len(net.log), ""] + ["- " + x for x in net.log[:60]] + ["", "</details>"]
    strip_targets(data["stadir"])
    txt = "\n".join(L) + "\n"
    with open(F_SKYRSLA, "w", encoding="utf-8") as f:
        f.write(txt)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(txt)
    print(txt)
    if warn:
        print("VIÐVÖRUN matur: %d af %d stöðum óstaðfestir" % (len(unver), len(places)))


# =====================================================================================
# Sjálfprófanir (án nets): python3 matur.py --prof
# =====================================================================================
def selftest():
    cases = {
        "Mon-Thu 08.00-23.00, Fri-Sat 8.00-00, Sun 8.00-23.00": "Sun-Fim 8-23, Fös-Lau 8-24",
        "Daily: 12-21 (lunch 12-14, dinner 18-21), Bar open 12-24.00": "Mán-Sun 12-21",
        "Mon-Thur 11.30-21.30, Fri 11.30-22, Sat 12-22, Sun 12-21.30": "Mán-Fim 11:30-21:30, Fös 11:30-22, Lau 12-22, Sun 12-21:30",
        "Sun-Wed 11.30-23.00, Thu-Sat 11.30-00.00": "Sun-Mið 11:30-23, Fim-Lau 11:30-24",
        "Weekdays 11.30-21.00, Weekends 12.00-21.00": "Mán-Fös 11:30-21, Lau-Sun 12-21",
        "Tuesday-Thursday 16.00-22.00, Friday-Saturday 16.00-00.00": "Þri-Fim 16-22, Fös-Lau 16-24",
        "Sun-Thur 11.30 - 21.00 & Fri - Sat 11.30-22.00": "Sun-Fim 11:30-21, Fös-Lau 11:30-22",
        "Mon-Fri 11.30-13.30, 17.00-19.15, Weekends closed": "Mán-Fös 11:30-13:30&17-19:15",
        "Mon-Fri:11.30-13.30/17.00 -21.00 Sat-Sun:17.00-21.00": "Mán-Fös 11:30-13:30&17-21, Lau-Sun 17-21",
        "Mon-Fri 11.30-13.30, 17.00-21.30; Sat & Sun 17.00-21.30": "Mán-Fös 11:30-13:30&17-21:30, Lau-Sun 17-21:30",
        "Sun-Thur: 11.00-23.00, Fri-Sat: 11.00-05.00": "Sun-Fim 11-23, Fös-Lau 11-5",
        "Mon-Fri 11.30-01.00 & Sat-Sun 15.00-01.00": "Mán-Fös 11:30-1, Lau-Sun 15-1",
        "Daily 7.00-11.00 breakfast, Wed-Sat 18.00-22.00 for dinner": "Sun-Þri 7-11, Mið-Lau 7-11&18-22",
        "Mon-Thur 11.30-14 & 17-22, Fri 11.30-14, Fri-Sun 17-23.00": "Mán-Fim 11:30-14&17-22, Fös 11:30-14&17-23, Lau-Sun 17-23",
        "Breakfast daily 7-10.00. A la carte wed-sun 11.30-14, & 17-21": "Mán-Þri 7-10, Mið-Sun 7-10&11:30-14&17-21",
        "Weekdays 07.00-17.00, Sat 07.00-16.00, Sun 08.00-16.00": "Mán-Fös 7-17, Lau 7-16, Sun 8-16",
        "Daily 10.00-17.00. Open evenings Thu-Sat or w/reservation": "Mán-Sun 10-17",
        "Tue-Sun 11.30-20.00, Closed Mon": "Þri-Sun 11:30-20",
        "Sund-Thursd 10.00-19.00, Frid-Saturd 10.00-23.00": "Sun-Fim 10-19, Fös-Lau 10-23",
        "Sundays-Thursdays 11.30-21.00, Fridays-Saturdays 11.30-22.00": "Sun-Fim 11:30-21, Fös-Lau 11:30-22",
        "Monday - Friday: 7:00 - 17:00 Saturday: 7:00 - 16:00 Sunday: 8:00 - 16:00": "Mán-Fös 7-17, Lau 7-16, Sun 8-16",
        "Opening hours, Weekdays: 7.00 until 17.00 and weekends: 7.00 until 16.00.": "Mán-Fös 7-17, Lau-Sun 7-16",
        "Opening hours are 11.30-13.30 & 17.00-19.15 on weekdays": "Mán-Fös 11:30-13:30&17-19:15",
        "08:00-18:00 alla daga": "Mán-Sun 8-18",
        "Mondays/Mánudaga:\n16:00-22:00\nTuesdays/Þriðjudaga:\n16:00-22:00\nHappy hour:\n16:00-18:00": "Mán-Þri 16-22",
        "Mán - Fös\n14:00\n- 23:00\nLau - Sun\n12:00\n- 23:00": "Mán-Fös 14-23, Lau-Sun 12-23",
        "Mán-fös 11:30-21:00, lau-sun 12:00-21:00": "Mán-Fös 11:30-21, Lau-Sun 12-21",
        "Opið alla daga 11-22": "Mán-Sun 11-22",
        "Mánudagar : 11:30 - 20:00\nÞriðjudagar: 11:30 - 20 :00\nMiðvikudagar: 11:30 - 20 :00\nFimmtudagar: 11:30 - 20:00\nFöstudagar: 11:30 - 20:00\nLaugardagar: 11:30 - 20:00\nSunnudagar: 11:30 - 20:00": "Mán-Sun 11:30-20",
        "Closed 24-26 December": None,
    }
    bad = 0
    for txt, want in cases.items():
        d, why = parse_text(txt)
        got = compact(d) if d else None
        if got != want:
            bad += 1
            print("VILLA  %r\n   fékk %r (%s)\n   vildi %r" % (txt, got, why, want))
    # þjappað snið fram og til baka
    for h in ["Mán-Fös 11:30-13:30&17-21, Lau 12-22", "Sun-Mið 11:30-23, Fim-Lau 11:30-24", "Mán-Sun 17-", "Sun-Fim 11-23, Fös-Lau 11-5"]:
        if parse_compact(compact(parse_compact(h))) != parse_compact(h):
            bad += 1
            print("VILLA compact", h, compact(parse_compact(h)))
    ld = '<script type="application/ld+json">{"@type":"Restaurant","openingHoursSpecification":[{"dayOfWeek":["Monday","Tuesday","Wednesday","Thursday"],"opens":"11:30","closes":"21:00"},{"dayOfWeek":"https://schema.org/Friday","opens":"11:30","closes":"01:00"}]}</script>'
    d, _ = parse_jsonld(ld)
    if compact(d) != "Mán-Fim 11:30-21, Fös 11:30-1":
        bad += 1
        print("VILLA jsonld", compact(d) if d else d)
    if easter(2027) != date(2027, 3, 28) or easter(2026) != date(2026, 4, 5) or easter(2028) != date(2028, 4, 16):
        bad += 1
        print("VILLA páskar")
    H = holidays(2027)
    for d, n in ((date(2027, 4, 22), "sumardagurinn fyrsti"), (date(2027, 6, 6), "sjómannadagurinn"), (date(2027, 8, 2), "frídagur verslunarmanna"), (date(2027, 5, 6), "uppstigningardagur")):
        if H.get(d) != n:
            bad += 1
            print("VILLA hátíð", d, H.get(d), n)
    g = holiday_guess("24. til 25. desember (Aðfangadagur og jóladagur): lokað", date(2026, 12, 6))
    g2 = holiday_guess("26. desember (Annar í jólum): 16:00-22:00", date(2026, 12, 6))
    if g != {"2026-12-24": "lokað", "2026-12-25": "lokað"} or g2 != {"2026-12-26": "16-22"} or holiday_guess("1. janúar 12-18", date(2026, 12, 6)) != {"2027-01-01": "12-18"}:
        bad += 1
        print("VILLA holiday_guess", g, g2)
    if big_change(parse_compact("Mán-Sun 11-22"), parse_compact("Lau-Sun 11-22")) is False or big_change(parse_compact("Mán-Sun 11-22"), parse_compact("Mán-Sun 11-21")):
        bad += 1
        print("VILLA big_change")
    # forgangsröð heimilda og handvirkar leiðréttingar
    T = date(2026, 12, 10)
    hvp = {"id": "x", "h": "Mán-Sun 9-17", "src": "google", "verified": "2026-12-06",
           "handvirkt": {"h": "Mán-Sun 9-17", "src": "google", "dags": "2026-12-06"}}
    D = parse_compact
    checks = [
        (decide(hvp, None, T, 120)[0], "handvirkt"),                                              # handvirkt gildir án heimasíðu
        (decide(hvp, (D("Mán-Sun 10-17"), "vefur", "", "2026-12-10"), T, 120)[0], "nota"),       # heimasíðan má skrifa yfir
        (decide(dict(hvp, h="Mán-Sun 10-17", src="vefur", verified="2026-12-08"), None, T, 120)[0], "halda"),  # heimasíða nýrri, bilar í dag
        (decide({"h": "Mán-Sun 9-17", "src": "pdf", "verified": "2026-03-23"}, None, T, 120)[0], "ostadfest"),  # gamlir PDF-tímar fjarlægðir
        (decide({"h": "Mán-Sun 9-17", "src": "va", "verified": "2026-12-06"}, None, T, 120)[0], "ostadfest"),
        (decide({"h": "Mán-Sun 9-17", "src": "vefur", "verified": "2026-12-09"}, None, T, 120)[0], "halda"),    # heimasíða svaraði ekki í dag
        (decide({"h": None, "src": None}, None, T, 120)[0], "halda"),
    ]
    for i, (got, want) in enumerate(checks):
        if got != want:
            bad += 1
            print("VILLA decide #%d: fékk %s, vildi %s" % (i, got, want))
    # staður á tveimur heimilisföngum (loc), vikuleg athugun og Flugkaffi
    st = [{"id": "a", "n": "A"}, {"id": "b", "n": "Bak", "loc": [{"k": "x", "a": "X 1"}, {"k": "y", "a": "Y 2"}]}]
    uids = [x["id"] for x in targets(st)]
    strip_targets(st)
    news_cases = [("Nýtt á Glerártorgi. The Codfather og Coffee Corner hafa opnað á Glerártorgi", NEW_NEWS, True),
                  ("Nýr veitingastaður opnar í miðbænum", NEW_NEWS, True),
                  ("Kaffihúsinu lokað eftir tíu ár", CLOSED_NEWS, True),
                  ("Búið að opna veginn um Ólafsfjarðarmúla", NEW_NEWS, False),
                  ("Höllin kynnir opnunartíma veitingastaðarins yfir hátíðirnar", NEW_NEWS, False)]
    extra = [(uids == ["a", "b:x", "b:y"]), ("id" not in st[1]["loc"][0] and "n" not in st[1]["loc"][1]),
             bool(ALDREI.search("Flugkaffi Backpackers"))] + [bool(rx.search(txt)) == want for txt, rx, want in news_cases]
    for i, ok in enumerate(extra):
        if not ok:
            bad += 1
            print("VILLA loc/vikuleg #%d" % i)
    print("Sjálfprófanir: %d villur af %d" % (bad, len(cases) + 9 + len(checks) + len(extra)))
    return 1 if bad else 0


if __name__ == "__main__":
    if "--prof" in sys.argv:
        sys.exit(selftest())
    sys.exit(run(Net()))
