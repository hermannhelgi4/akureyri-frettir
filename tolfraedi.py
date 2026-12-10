#!/usr/bin/env python3
"""Vikulegar tölur: fasteignir og laus störf (fasteignir.json, storf.json → tolfraedi.json).

Keyrt á sunnudagskvöldum í GitHub Actions („Vikulegar tölur“, .github/workflows/tolfraedi.yml).
Hver vika fær eina færslu, merkta sunnudeginum sem hún endar á. Eldri vikum er ALDREI breytt; ef vikan er þegar skráð gerist ekkert.
GitHub-cron getur komið of seint, svo keyrsla á mánudegi skráir líka vikuna sem lauk á sunnudeginum (merkt þeim sunnudegi,
með raunverulegum mælitíma í "maelt").

Fyrsta mæling: sunnudaginn 13. desember 2026 (FYRSTA). Ekki er reiknað aftur í tímann: heimildunum fjölgaði 10. desember 2026,
svo eldri tölur eru ekki sambærilegar.

„Nýjar/horfnar í vikunni“ er reiknað út frá lista síðustu viku (tolfraedi_stada.json). Í fyrstu mælingu er enginn eldri listi,
svo nýjar fasteignir eru taldar út frá því hvenær eignin sást fyrst (fasteignir_stada.json) og horfnar = null.
Ný störf = birt (eða fyrst séð) síðustu 7 daga.

Prófun: python3 tolfraedi.py --prof    Prufukeyrsla á tilteknum degi: python3 tolfraedi.py --dagur 2026-12-13 --skra prufa.json
"""
import json, os, statistics, sys, time
from datetime import date, datetime, timedelta, timezone

FYRSTA = date(2026, 12, 13)
F_OUT, F_STADA = "tolfraedi.json", "tolfraedi_stada.json"
IBUD = {"Fjölbýli", "Einbýli", "Raðhús", "Parhús", "Hæð"}  # verð á m² aðeins fyrir íbúðarhúsnæði (lóðir/atvinnuhúsnæði skekkja)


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


def sunnudagur(d):
    """Sunnudagurinn sem vikan endar á: sunnudagur = sami dagur, mánudagur = í gær (seinkuð keyrsla), annars None."""
    if d.weekday() == 6:
        return d
    if d.weekday() == 0:
        return d - timedelta(days=1)
    return None


def talning(items, key):
    out = {}
    for x in items:
        ks = key(x)
        for k in (ks if isinstance(ks, list) else [ks]):
            out[k] = out.get(k, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: (-kv[1], str(kv[0]))))


def midgildi(v):
    v = [x for x in v if x]
    return round(statistics.median(v)) if v else None


def eign_lyklar(e):
    return sorted("%s:%s" % (s.get("s"), s.get("id")) for s in e.get("solur") or [])


def fasteignir(fj, fst, adur, nu_ts):
    E = [e for e in (fj or {}).get("eignir") or [] if e.get("solur") and not e.get("leiga")]
    lyklar = [eign_lyklar(e) for e in E]
    nu_set = {k for ks in lyklar for k in ks}
    if adur is not None:
        adur_set = {k for ks in adur for k in ks}
        nyjar = sum(1 for ks in lyklar if not any(k in adur_set for k in ks))
        horfnar = sum(1 for ks in adur if not any(k in nu_set for k in ks))
    else:  # fyrsta mæling: eftir því hvenær eignin sást fyrst
        sed = (fst or {}).get("sed") or {}
        nyjar = sum(1 for ks in lyklar if min((sed.get(k, 0) for k in ks), default=0) >= nu_ts - 7 * 86400)
        horfnar = None
    m2v = [e["verd"] / e["m2"] for e in E if e.get("verd") and e.get("m2") and e["m2"] >= 20 and e.get("teg") in IBUD]
    return {"til_solu": len(E), "nyjar": nyjar, "horfnar": horfnar,
            "midgildi_verd": midgildi([e.get("verd") for e in E]),
            "midgildi_verd_m2_ibudir": midgildi(m2v),
            "eftir_postnumeri": {str(k): v for k, v in talning(E, lambda e: e.get("pn")).items()},
            "eftir_tegund": talning(E, lambda e: e.get("teg") or "Annað")}, lyklar


def storf(sj, dagur):
    S = [s for s in (sj or {}).get("storf") or [] if not s.get("frestur") or s["frestur"] >= dagur.isoformat()]
    nafn = {k: v.get("nafn", k) for k, v in ((sj or {}).get("heimildir") or {}).items()}
    fra = (dagur - timedelta(days=6)).isoformat()
    aug = lambda s: s.get("aug") or [{"h": "alfred"}]
    return {"fjoldi": len(S), "ny": sum(1 for s in S if (s.get("birt") or "") >= fra),
            "eftir_heimild": talning(S, lambda s: [nafn.get(a["h"], a["h"]) for a in aug(s)]),
            "eftir_tegund": talning(S, lambda s: s.get("teg") or ["Ótilgreint"])}


def run(dagur=None, skra=F_OUT, afl=False):
    now = datetime.now(timezone.utc)
    d = dagur or sunnudagur(now.date())
    if d is None:
        print("Í dag er hvorki sunnudagur né mánudagur – ekkert skráð")
        return 0
    if d < FYRSTA:
        print("Fyrsta mæling er %s – ekkert skráð (%s)" % (FYRSTA, d))
        return 0
    out = load(skra, None) or {"skyring": SKYRING, "vikur": []}
    if any(v.get("vika") == d.isoformat() for v in out["vikur"]) and not afl:
        print("Vikan %s er þegar skráð – engu breytt" % d)
        return 0
    stada = load(F_STADA, {}) or {}
    fj, fst, sj = load("fasteignir.json", None), load("fasteignir_stada.json", None), load("storf.json", None)
    if not fj or not sj:
        print("X  VILLA: fasteignir.json eða storf.json vantar – ekkert skráð")
        return 1
    fa, lyklar = fasteignir(fj, fst, stada.get("eignir"), int(now.timestamp()))
    st = storf(sj, d)
    vika = {"vika": d.isoformat(), "maelt": now.strftime("%Y-%m-%dT%H:%MZ"), "fasteignir": fa, "storf": st}
    out["vikur"] = [v for v in out["vikur"] if v.get("vika") != d.isoformat()] + [vika]
    out["vikur"].sort(key=lambda v: v["vika"])
    save(skra, out)
    if skra == F_OUT:
        save(F_STADA, {"vika": d.isoformat(), "eignir": lyklar})
    print("Vika %s: %d fasteignir til sölu (nýjar %s, horfnar %s), %d laus störf (ný %d)"
          % (d, fa["til_solu"], fa["nyjar"], fa["horfnar"], st["fjoldi"], st["ny"]))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("# Vikulegar tölur %s\n\n```json\n%s\n```\n" % (d, json.dumps(vika, ensure_ascii=False, indent=1)))
    return 0


SKYRING = {
    "vika": "sunnudagurinn sem vikan endar á (mælt um kl. 23 að íslenskum tíma, eða næsta morgun ef keyrslan tafðist; sjá 'maelt', UTC)",
    "fasteignir": "eignir til sölu í 600–607 (ekki leiga), eftir sameiningu sömu eignar hjá fleiri sölum. nyjar/horfnar = miðað við síðustu viku "
                  "(fyrsta vika: nyjar = sást fyrst síðustu 7 daga, horfnar = null). midgildi_verd í kr. (eignir með verði). "
                  "midgildi_verd_m2_ibudir í kr./m² (Fjölbýli, Einbýli, Raðhús, Parhús, Hæð; m² ≥ 20).",
    "storf": "laus störf á 600–607 og 610 eftir sameiningu (sama starf á fleiri stöðum = eitt). ny = birt/fyrst séð síðustu 7 daga. "
             "eftir_heimild: starf sem er auglýst á tveimur stöðum telst hjá báðum. eftir_tegund: starf getur haft fleiri en eina tegund.",
    "fyrsta_vika": FYRSTA.isoformat(),
}


def selftest():
    bad = 0
    if sunnudagur(date(2026, 12, 13)) != date(2026, 12, 13) or sunnudagur(date(2026, 12, 14)) != date(2026, 12, 13) or sunnudagur(date(2026, 12, 15)) is not None:
        bad += 1; print("VILLA sunnudagur")
    fj = {"eignir": [{"solur": [{"s": "a", "id": 1}], "verd": 50000000, "m2": 100, "teg": "Fjölbýli", "pn": 600},
                     {"solur": [{"s": "b", "id": 2}], "verd": 30000000, "m2": 1000, "teg": "Lóð", "pn": 601},
                     {"solur": [{"s": "c", "id": 3}], "leiga": True, "pn": 600}]}
    fa, ly = fasteignir(fj, None, [["a:1"], ["x:9"]], 0)
    if fa["til_solu"] != 2 or fa["nyjar"] != 1 or fa["horfnar"] != 1 or fa["midgildi_verd_m2_ibudir"] != 500000 or fa["midgildi_verd"] != 40000000:
        bad += 1; print("VILLA fasteignir", fa)
    sj = {"heimildir": {"alfred": {"nafn": "Alfreð"}, "starfatorg": {"nafn": "Starfatorg"}},
          "storf": [{"birt": "2026-12-10", "teg": ["Fullt starf"], "aug": [{"h": "alfred"}, {"h": "starfatorg"}]},
                    {"birt": "2026-11-01", "frestur": "2026-12-01", "aug": [{"h": "alfred"}]},
                    {"birt": "2026-11-20", "aug": [{"h": "starfatorg"}]}]}
    st = storf(sj, date(2026, 12, 13))
    if st["fjoldi"] != 2 or st["ny"] != 1 or st["eftir_heimild"] != {"Starfatorg": 2, "Alfreð": 1} or st["eftir_tegund"].get("Ótilgreint") != 1:
        bad += 1; print("VILLA storf", st)
    print("Sjálfprófanir: %d villur af 3" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--prof" in a:
        sys.exit(selftest())
    dg = date.fromisoformat(a[a.index("--dagur") + 1]) if "--dagur" in a else None
    sk = a[a.index("--skra") + 1] if "--skra" in a else F_OUT
    sys.exit(run(dg, sk, afl="--afl" in a))
