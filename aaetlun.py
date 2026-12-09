#!/usr/bin/env python3
"""Áætlunarflug frá Akureyri – sjálfvirk uppfærsla dagatala í flug.json.

Kallað úr fullu keyrslu frettir.py (mest á 3 klst. fresti, eins og ferðir ferðaskrifstofa).

easyJet (London Gatwick, Manchester ↔ AEY):
  * Leiðir: https://www.easyjet.com/api/routepricing/v3/Routes  (sami listi og bókunarsíðan notar)
  * Flugdagar: https://www.easyjet.com/api/routepricing/v3/searchfares/GetLowestDailyFares?departureAirport=AEY&arrivalAirport=XXX
    (lægsta verð á hverjum flugdegi = þau flug sem easyJet selur núna)
  robots.txt hjá easyJet bannar ekki þessar slóðir.
Icelandair og Edelweiss: vefirnir loka á sjálfvirkar fyrirspurnir (Cloudflare, 403). Þeir eru aðeins athugaðir einu sinni á dag
og lokunin skráð í aaetlun_stada.json – aldrei reynt að komast fram hjá henni. Flug þeirra eru áfram handskráð.

Reglur:
  * Aðeins flug sem flugfélagið sjálft selur. Leið sem er þegar í flug.json uppfærist sjálf (nýtt tímabil, lengra tímabil,
    aðrir vikudagar, stök aukaflug í "extra").
  * Ný leið frá Akureyri er EKKI birt – hún er skráð í aaetlun_stada.json („nyjar_leidir“) og prentuð sem VIÐVÖRUN í keyrsluna.
  * Flugdagar sem hafa sést haldast (þeir hverfa ekki þótt sæti seljist upp eða lestur bregðist); liðnir dagar detta út.
  * Ef lestur bregst er ekkert breytt.
Snið í flug.json: ein "weekly"-færsla á hvert samfellt tímabil (from/until/days), merkt "auto": "easyjet"; dagsetningar sem passa
ekki við vikudagana eru í "extra", og dagar í vikumynstrinu sem easyJet hefur aldrei sýnt flug á eru í "skip". Allt annað í flug.json (ferðir, handskráð flug) er óhreyft.
"""
import json, os, re, time, urllib.error, urllib.parse, urllib.request, urllib.robotparser
from datetime import date, datetime, timedelta, timezone

UA = "Mozilla/5.0 (compatible; Akureyrarbladid-flug/1.0; +https://hermannhelgi4.github.io/akureyri-frettir/)"
F_FLUG, F_STADA = "flug.json", "aaetlun_stada.json"
EVERY_HOURS = 3
SLEEP = 3.0
EJ = "https://www.easyjet.com"
EJ_ROUTES = EJ + "/api/routepricing/v3/Routes"
EJ_DAILY = EJ + "/api/routepricing/v3/searchfares/GetLowestDailyFares?departureAirport=AEY&arrivalAirport={dst}&currency=GBP"
BLOCKED_CHECK = {"Icelandair": "https://www.icelandair.com/flights/", "Edelweiss": "https://www.flyedelweiss.com/en/flightinformation/timetable"}
WD = ["mán", "þri", "mið", "fim", "fös", "lau", "sun"]
GAP_DAYS = 21          # lengra hlé milli fluga = nýtt tímabil (t.d. sumarhlé)


def log(*a):
    print(*a, flush=True)


class Net:
    def __init__(self):
        self.robots, self.last = {}, {}

    def allowed(self, url):
        p = urllib.parse.urlparse(url)
        base = p.scheme + "://" + p.netloc
        if base not in self.robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                rp.parse(self._open(base + "/robots.txt").read().decode("utf-8", "replace").splitlines())
            except urllib.error.HTTPError as e:
                rp = "lokað" if e.code in (401, 403) else None
                if e.code in (404, 410):
                    rp = urllib.robotparser.RobotFileParser(); rp.parse([])
            except Exception:
                rp = None
            self.robots[base] = rp
        rp = self.robots[base]
        if rp == "lokað":
            return "lokað"
        return rp is not None and rp.can_fetch(UA, url)

    def _open(self, url, accept="*/*"):
        host = urllib.parse.urlparse(url).netloc
        w = self.last.get(host, 0) + SLEEP - time.time()
        if w > 0:
            time.sleep(w)
        self.last[host] = time.time()
        return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept}), timeout=30)

    def get_json(self, url):
        ok = self.allowed(url)
        if ok == "lokað":
            return None, "vefurinn lokar á okkur (403)"
        if not ok:
            return None, "bannað í robots.txt eða robots.txt náðist ekki"
        try:
            return json.loads(self._open(url, "application/json").read().decode("utf-8")), None
        except urllib.error.HTTPError as e:
            return None, "HTTP %s" % e.code
        except Exception as e:
            return None, str(e)[:120]

    def status(self, url):
        try:
            return self._open(url).status
        except urllib.error.HTTPError as e:
            return e.code
        except Exception:
            return 0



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


def periods(dates):
    """Dagsetningar (ISO, raðaðar) → tímabil [{from, until, days, extra}]. Nýtt tímabil ef hlé > GAP_DAYS."""
    ds = sorted({date.fromisoformat(d) for d in dates})
    groups, cur = [], []
    for d in ds:
        if cur and (d - cur[-1]).days > GAP_DAYS:
            groups.append(cur); cur = []
        cur.append(d)
    if cur:
        groups.append(cur)
    out = []
    for g in groups:
        cnt = [0] * 7
        for d in g:
            cnt[d.weekday()] += 1
        top = max(cnt)
        pat = [i for i in range(7) if cnt[i] >= 3 or (cnt[i] and cnt[i] >= 0.4 * top and top < 3)]
        if not pat:
            pat = [i for i in range(7) if cnt[i]]
        extra = [d.isoformat() for d in g if d.weekday() not in pat]
        # dagar í vikumynstrinu sem easyJet hefur aldrei sýnt flug á (t.d. jóladagur) → "skip" (ekkert flug)
        have, skip, x = set(g), [], g[0]
        while x <= g[-1]:
            if x.weekday() in pat and x not in have:
                skip.append(x.isoformat())
            x += timedelta(days=1)
        out.append({"from": g[0].isoformat(), "until": g[-1].isoformat(), "days": [WD[i] for i in pat], "extra": extra, "skip": skip})
    return out


def dest_of(f):
    m = re.search(r"[?&]dest=([A-Z]{3})", f.get("bookRT") or f.get("bookOW") or "")
    return m.group(1) if m else None


def build_entries(template, ps):
    keep = ["to", "short", "operator", "note", "flag", "link", "linkText", "bookRT", "bookOW"]
    out = []
    for p in ps:
        e = {"kind": "weekly"}
        for k in keep:
            if k in template:
                e[k] = template[k]
        e["days"], e["from"], e["until"] = p["days"], p["from"], p["until"]
        if p["extra"]:
            e["extra"] = p["extra"]
        if p.get("skip"):
            e["skip"] = p["skip"]
        e["confirmed"] = True
        e["auto"] = "easyjet"
        out.append(e)
    return out


def run(today=None, force=False):
    today = today or date.today()
    st = load(F_STADA, {}) or {}
    try:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(st.get("updated", ""))).total_seconds() / 3600
    except Exception:
        age = 999
    if not force and age < EVERY_HOURS:
        log("OK Áætlun: nýlega athugað (%.1f klst.), sleppi" % age)
        return
    flug = load(F_FLUG, None)
    if not isinstance(flug, list):
        log("X  Áætlun: flug.json fannst ekki – ekkert gert")
        return
    net = Net()
    st.setdefault("easyjet", {})
    st.setdefault("nyjar_leidir", {})
    t0 = today.isoformat()

    # --- easyJet: leiðir frá Akureyri ---
    ej_entries = [f for f in flug if isinstance(f, dict) and f.get("kind") == "weekly" and f.get("operator") == "easyJet" and dest_of(f)]
    known = {}
    for f in ej_entries:
        known.setdefault(dest_of(f), f)
    routes, err = net.get_json(EJ_ROUTES)
    if err or not isinstance(routes, list):
        log("X  Áætlun easyJet: leiðalisti náðist ekki (%s) – held síðustu gögnum" % err)
        dests = list(known)
    else:
        dests = sorted({r.get("destinationIata") for r in routes if r.get("originIata") == "AEY" and (r.get("endDate") or "")[:10] >= t0})
        for d in dests:
            if d not in known:
                if d not in st["nyjar_leidir"]:
                    st["nyjar_leidir"][d] = {"flugfelag": "easyJet", "fannst": t0}
                log("VIÐVÖRUN Áætlun: ný easyJet-leið frá Akureyri til %s – EKKI birt fyrr en Hermann samþykkir (bæta henni við flug.json)" % d)
    changed = False
    new_flug = [f for f in flug if not (isinstance(f, dict) and f in ej_entries)]
    insert_at = min([flug.index(f) for f in ej_entries] or [0])
    generated = []
    for dst in sorted(known):
        rec = st["easyjet"].setdefault(dst, {"dates": []})
        data, err = net.get_json(EJ_DAILY.format(dst=dst))
        if err or not isinstance(data, list):
            log("X  Áætlun easyJet AEY–%s: lestur brást (%s) – held síðustu gögnum" % (dst, err))
            fresh = []
        else:
            fresh = sorted({(x.get("departureDateTime") or "")[:10] for x in data
                            if x.get("departureAirport") == "AEY" and x.get("arrivalAirport") == dst and (x.get("departureDateTime") or "")[:10] >= t0})
            rec["lesid"] = t0
        allds = sorted({d for d in rec["dates"] + fresh if d >= t0})
        new_d = sorted(set(fresh) - set(rec["dates"]))
        rec["dates"] = allds
        if not allds:
            # engin gögn (hvorki ný né eldri): halda handskráðu færslunum óbreyttum
            generated += [f for f in ej_entries if dest_of(f) == dst]
            continue
        ents = build_entries(known[dst], periods(allds))
        generated += ents
        log("OK Áætlun easyJet AEY–%s: %d flugdagar (%d nýir), %s" % (dst, len(allds), len(new_d),
            "; ".join("%s–%s %s%s" % (e["from"], e["until"], "/".join(e["days"]), (" +" + ",".join(e["extra"])) if e.get("extra") else "") for e in ents)))
    old_sig = json.dumps([f for f in flug if f in ej_entries], ensure_ascii=False, sort_keys=True)
    new_sig = json.dumps(generated, ensure_ascii=False, sort_keys=True)
    if generated and new_sig != old_sig:
        new_flug[insert_at:insert_at] = generated
        save(F_FLUG, new_flug)
        changed = True

    # --- Icelandair / Edelweiss: athugað einu sinni á dag hvort vefurinn sé enn lokaður ---
    lok = st.setdefault("lokad", {})
    for name, url in BLOCKED_CHECK.items():
        if lok.get(name, {}).get("athugad") == t0:
            continue
        code = net.status(url)
        lok[name] = {"athugad": t0, "svar": code, "lokad": code in (401, 403, 429, 503)}
        log(("VIÐVÖRUN Áætlun: %s lokar á sjálfvirkar fyrirspurnir (HTTP %s) – flug þeirra eru áfram handskráð" if lok[name]["lokad"]
             else "OK Áætlun: %s svaraði (HTTP %s) – lesari ekki enn smíðaður") % (name, code))

    st["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    save(F_STADA, st)
    log("OK Áætlun: flug.json %s" % ("uppfærð" if changed else "óbreytt"))


def selftest():
    bad = 0
    man = ["2026-12-11", "2026-12-14", "2026-12-18", "2026-12-21", "2026-12-24", "2026-12-28", "2027-01-01", "2027-01-04", "2027-04-30",
           "2027-11-12", "2027-11-15", "2027-11-19", "2027-11-22"]
    # fylla inn mán/fös milli 4.1 og 30.4
    d = date(2027, 1, 4)
    while d <= date(2027, 4, 30):
        if d.weekday() in (0, 4):
            man.append(d.isoformat())
        d += timedelta(days=1)
    ps = periods(man)
    lgw = [x for x in man]  # sama og ofan, en fjarlægjum einn mánudag → á að lenda í skip
    lgw.remove("2027-02-01")
    if periods(lgw)[0]["skip"] != ["2026-12-25", "2027-02-01"]:
        bad += 1
        print("VILLA skip", periods(lgw)[0]["skip"])
    if len(ps) != 2 or ps[0]["days"] != ["mán", "fös"] or ps[0]["extra"] != ["2026-12-24"] or ps[0]["until"] != "2027-04-30" or ps[1]["from"] != "2027-11-12" or ps[0]["skip"] != ["2026-12-25"]:
        bad += 1
        print("VILLA periods", ps)
    if dest_of({"bookRT": "https://www.easyjet.com/deeplink?lang=EN&dep=AEY&dest=MAN&dd={dd}"}) != "MAN":
        bad += 1
        print("VILLA dest_of")
    print("Sjálfprófanir: %d villur af 2" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    import sys
    if "--prof" in sys.argv:
        sys.exit(selftest())
    run(force="--force" in sys.argv)
