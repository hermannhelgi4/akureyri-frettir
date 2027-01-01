#!/usr/bin/env python3
"""Forbirting (SEO, 2026-12-29): raunverulegt efni í HTML síðnanna, svo leitarvélar (og fólk án JavaScript) sjái það.

Hvernig: hver síða er opnuð í Chrome (headless) af staðbundnum vefþjóni í rót repo-sins, nákvæmlega eins og vafri
gerir, og innihald valinna kassa (id) er afritað inn í HTML-skrána sjálfa. Markupið er því ALVEG eins og JavaScript
býr það til (ekkert hopp) og JavaScript tæmir kassana og teiknar þá aftur við hleðslu (engin tvítekning).
Haus og fótur (data-shell í site.js) fara inn í #site-header/#site-footer: AB.page skiptir þeim út fyrir nýja.

- Engin net-umferð út fyrir vélina (--host-resolver-rules): engar heimsóknir/smellir taldar í Worker, ekkert YouTube.
- Skrá er aðeins skrifuð ef efnið breyttist. sitemap.xml fær lastmod = dagurinn sem efni síðunnar breyttist síðast
  (seo_stada.json geymir fingrafar hverrar síðu).
- Ef Chrome finnst ekki eða síða bregst: ekkert er skrifað fyrir þá síðu (síðasta útgáfa helst). Stöðvar aldrei keyrsluna.

Kallað úr frettir.py (full keyrsla). Prófun: python3 forbirting.py [--chrome <slóð>]
"""
import hashlib, html, http.server, json, os, re, shutil, socketserver, subprocess, sys, tempfile, threading, time
from datetime import datetime, timezone

SITE = "https://hjartaakureyrar.is/"
F_STADA = "seo_stada.json"

# Kassar (id) sem fá efni, og kassar (id) þar sem "hidden" fylgir því sem JavaScript gerði
PAGES = {
    "index":      {"inner": ["lead", "news", "helst", "games", "events", "flights", "joList", "joSum", "faList", "vv", "stSel", "stBox"],
                   "hidden": ["ny-storf", "nyjar-eignir", "veitingastadur"]},
    "frettir":    {"inner": ["lead", "list", "helstSide", "events"], "hidden": ["more", "lead"]},
    "vidburdir":  {"inner": ["list"]},
    "ithrottir":  {"inner": ["state", "next", "res", "stSel", "stBox"], "hidden": ["nextSec", "resSec", "moreNext", "moreRes"]},
    "flug":       {"inner": ["flights", "flmCred"], "hidden": ["disclaimer", "flmCred"]},
    "matur":      {"inner": ["list", "sub"]},
    "fasteignir": {"inner": ["list", "count", "src"], "hidden": ["more"]},
    "storf":      {"inner": ["list", "sub", "count", "src"], "hidden": ["more"]},
}
EXTRA_SITEMAP = ["personuvernd"]   # í sitemap en ekki forbirt
CHROMES = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
           "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


def find_chrome(arg=None):
    for c in ([arg] if arg else []) + CHROMES:
        p = shutil.which(c) or (c if os.path.isfile(c) else None)
        if p:
            return p
    return None


# ---------------- Einföld leit að einingum í HTML (ekkert utanaðkomandi safn) ----------------
def _element(s, start_re):
    """(byrjun start-tags, endir start-tags, byrjun end-tags, endir end-tags) fyrir fyrstu einingu sem passar við start_re."""
    m = re.search(start_re, s)
    if not m:
        return None
    tag = m.group("tag").lower()
    st, se = m.start(), m.end()
    if tag in VOID:
        return st, se, se, se
    depth, pos = 1, se
    pat = re.compile(r"<(/?)%s(?=[\s>/])[^>]*>|<!--.*?-->" % re.escape(tag), re.I | re.S)
    while True:
        n = pat.search(s, pos)
        if not n:
            return None
        pos = n.end()
        if n.group(0).startswith("<!--"):
            continue
        if n.group(1):
            depth -= 1
            if depth == 0:
                return st, se, n.start(), n.end()
        elif not n.group(0).endswith("/>"):
            depth += 1


def by_id(s, i):
    return _element(s, r'<(?P<tag>[a-zA-Z][\w-]*)\b[^>]*?\sid="%s"[^>]*>' % re.escape(i))


def shells(s):
    """Allar einingar með data-shell (haus, fliparöð, fótur) í röð, sem HTML-strengir án id-eiginda."""
    out, pos = [], 0
    while True:
        e = _element(s[pos:], r'<(?P<tag>[a-zA-Z][\w-]*)\b[^>]*?\sdata-shell="1"[^>]*>')
        if not e:
            return out
        a, _, _, d = e
        frag = s[pos + a:pos + d]
        out.append(re.sub(r'\s(?:id|aria-controls|aria-labelledby)="[^"]*"', "", frag))
        pos += d


def set_hidden(s, i, hidden):
    e = by_id(s, i)
    if not e:
        return s
    st, se = e[0], e[1]
    tag = s[st:se]
    new = re.sub(r'\shidden(?:="[^"]*")?(?=[\s>/])', "", tag)
    if hidden:
        new = new[:-1].rstrip("/").rstrip() + " hidden>" if not new.endswith("/>") else new[:-2] + " hidden/>"
    return s[:st] + new + s[se:]


def put_inner(s, i, inner):
    e = by_id(s, i)
    if not e:
        return s, False
    return s[:e[1]] + inner + s[e[2]:], True


# ---------------- Chrome ----------------
class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def serve(root):
    handler = lambda *a, **k: _Quiet(*a, directory=root, **k)
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def render(chrome, url, profile):
    cmd = [chrome, "--headless=new", "--disable-gpu", "--no-sandbox", "--no-first-run", "--hide-scrollbars",
           "--user-data-dir=" + profile, "--window-size=1440,1000", "--virtual-time-budget=12000",
           "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1", "--dump-dom", url]
    r = subprocess.run(cmd, capture_output=True, timeout=90)
    return r.stdout.decode("utf-8", "replace")


def text_fp(frags):
    """Fingrafar efnisins (texti + tenglar, án afstæðra tíma eins og „fyrir 5 klst.“) fyrir lastmod."""
    t = " ".join(frags)
    t = re.sub(r"fyrir \d+ (?:mín|klst|dög|dag)\S*|Eftir \d+ daga|eftir \d+ daga", "", t)
    t = re.sub(r"<[^>]+?(href=\"[^\"]*\")?[^>]*>", lambda m: " " + (m.group(1) or "") + " ", t)
    return hashlib.sha1(re.sub(r"\s+", " ", t).encode("utf-8")).hexdigest()[:16]


def run(root=".", chrome=None, only=None, log=print):
    t0 = time.time()
    chrome = find_chrome(chrome)
    if not chrome:
        log("X  Forbirting: Chrome fannst ekki – síðum ekki breytt")
        return 0
    try:
        stada = json.load(open(os.path.join(root, F_STADA), encoding="utf-8"))
    except Exception:
        stada = {}
    today = datetime.now(timezone.utc).date().isoformat()
    srv = serve(root)
    port = srv.server_address[1]
    profile = tempfile.mkdtemp(prefix="forbirting-")
    changed, failed = [], []
    try:
        for page, spec in PAGES.items():
            if only and page not in only:
                continue
            fn = os.path.join(root, page + ".html")
            try:
                src = open(fn, encoding="utf-8").read()
                dom = render(chrome, "http://127.0.0.1:%d/%s.html" % (port, page), profile)
                if "data-shell" not in dom:
                    raise RuntimeError("síðan teiknaðist ekki (enginn haus)")
                out, frags = src, []
                # haus + fliparöð og fótur
                sh = shells(dom)
                if len(sh) >= 3:
                    out, ok1 = put_inner(out, "site-header", "".join(sh[:2]))
                    out, ok2 = put_inner(out, "site-footer", "".join(sh[2:]))
                    frags += sh
                for i in spec["inner"]:
                    e = by_id(dom, i)
                    if not e:
                        continue
                    inner = dom[e[1]:e[2]]
                    if "Hleð" in inner and len(inner) < 200:
                        continue  # gögnin náðust ekki: höldum því sem var
                    out, _ = put_inner(out, i, inner)
                    frags.append(inner)
                for i in spec.get("hidden", []):
                    e = by_id(dom, i)
                    if e:
                        out = set_hidden(out, i, bool(re.search(r'\shidden(?:="[^"]*")?(?=[\s>/])', dom[e[0]:e[1]])))
                if "<!--forbirt-->" not in out:
                    out = out.replace("</head>", "<!--forbirt-->\n</head>", 1)
                fp = text_fp(frags)
                st = stada.setdefault(page, {})
                if st.get("fp") != fp:
                    st["fp"], st["lastmod"] = fp, today
                if out != src:
                    with open(fn, "w", encoding="utf-8") as f:
                        f.write(out)
                    changed.append(page)
            except Exception as ex:
                failed.append("%s (%s)" % (page, str(ex)[:120]))
    finally:
        srv.shutdown()
        shutil.rmtree(profile, ignore_errors=True)
    write_sitemap(root, stada, today)
    with open(os.path.join(root, F_STADA), "w", encoding="utf-8") as f:
        json.dump(stada, f, ensure_ascii=False, indent=1)
    log("OK Forbirting: %d síður uppfærðar (%s)%s – %.0f sek." % (len(changed), ", ".join(changed) or "engin breyting",
        ("; VILLA: " + "; ".join(failed)) if failed else "", time.time() - t0))
    return len(changed)


def write_sitemap(root, stada, today):
    urls = []
    for page in list(PAGES) + EXTRA_SITEMAP:
        if not os.path.exists(os.path.join(root, page + ".html")):
            continue
        loc = SITE if page == "index" else SITE + page + ".html"
        lm = (stada.get(page) or {}).get("lastmod")
        if not lm:  # síður sem eru ekki forbirtar: dagsetning skrárinnar í repo-inu breytist ekki – notum fyrsta skiptið
            lm = stada.setdefault(page, {}).setdefault("lastmod", today)
        urls.append("  <url><loc>%s</loc><lastmod>%s</lastmod></url>" % (html.escape(loc), lm))
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "\n".join(urls) + "\n</urlset>\n"
    fn = os.path.join(root, "sitemap.xml")
    try:
        old = open(fn, encoding="utf-8").read()
    except Exception:
        old = ""
    if old != xml:
        with open(fn, "w", encoding="utf-8") as f:
            f.write(xml)


if __name__ == "__main__":
    a = sys.argv[1:]
    ch = a[a.index("--chrome") + 1] if "--chrome" in a else None
    only = [x for x in a if not x.startswith("--") and x != ch] or None
    run(".", ch, only)
