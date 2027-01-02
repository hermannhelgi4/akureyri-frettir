/* Hjarta Akureyrar – sameiginlegur kóði allra síðna:
   haus, valstika, fótur, liðaval, hjálparföll fyrir gögn og dagsetningar, og einingar (fréttir, viðburðir, leikir, staðan, flug, mest lesið).
   Hver síða kallar á AB.page({ page: "frettir", view: "news" }) og notar svo einingarnar. Engin rakning umfram þá talningu sem fyrir var. */
(function () {
"use strict";
var AB = window.AB = {};

// ---- Stillingar ----
var API = AB.API = "https://akureyri-smellir.hermannh2000.workers.dev"; // teljari (Mest lesið, heimsóknir) og bein staða leikja
var APP_STORE_URL = AB.APP_STORE_URL = "";  // sett þegar appið er komið í App Store; þá birtist „Sækja appið“
AB.NAME = "Hjarta Akureyrar";
AB.NAV = [["index", "Forsíða"], ["frettir", "Fréttir"], ["vidburdir", "Viðburðir"], ["ithrottir", "Íþróttir"], ["flug", "Flug"], ["matur", "Matur"], ["fasteignir", "Fasteignir"], ["storf", "Störf"]];

// ---- Hjálparföll ----
var $ = AB.$ = function (id) { return document.getElementById(id); };
var el = AB.el = function (tag, cls, txt) { var e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };
var store = AB.store = function (k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } };
// Hver skrá er sótt einu sinni á síðu og deilt milli hluta
var cache = {};
var getJSON = AB.getJSON = function (u) {
  if (!cache[u]) cache[u] = fetch(u, { cache: "no-cache" }).then(function (r) { if (!r.ok) throw r.status; return r.json(); });
  return cache[u];
};
AB.WD = ["sunnudagur", "mánudagur", "þriðjudagur", "miðvikudagur", "fimmtudagur", "föstudagur", "laugardagur"];
AB.WDS = ["sun.", "mán.", "þri.", "mið.", "fim.", "fös.", "lau."];
AB.MON = ["janúar", "febrúar", "mars", "apríl", "maí", "júní", "júlí", "ágúst", "september", "október", "nóvember", "desember"];
AB.MONS = ["jan.", "feb.", "mars", "apr.", "maí", "júní", "júlí", "ág.", "sept.", "okt.", "nóv.", "des."];
var WD = AB.WD, WDS = AB.WDS, MON = AB.MON, MONS = AB.MONS;
// Íslenskur tími = UTC allt árið. ?nu=2026-12-05T13:00Z líkir eftir öðrum tíma (aðeins til prófunar)
var NOW_OFF = (function () { var q = new URLSearchParams(location.search).get("nu"); var t = q ? Date.parse(q) : NaN; return isNaN(t) ? 0 : t - Date.now(); })();
var nowUTC = AB.nowUTC = function () { return new Date(Date.now() + NOW_OFF); };
var ymd = AB.ymd = function (d) { return d.toISOString().slice(0, 10); };
var pd = AB.pd = function (s) { var p = (s || "").slice(0, 10).split("-"); return new Date(Date.UTC(+p[0], +p[1] - 1, +p[2])); };
function ago(iso) {
  if (!iso) return "";
  var m = Math.round((Date.now() - new Date(iso).getTime()) / 60000); // raunklukka (ekki prófunartími)
  if (m < 1) return "rétt í þessu"; if (m < 60) return m + " mín."; var h = Math.round(m / 60);
  if (h < 24) return h + " klst."; var d = Math.round(h / 24); return d === 1 ? "í gær" : d + " dögum";
}
var agoTxt = AB.agoTxt = function (iso) { var a = ago(iso); return !a ? "" : (/mín|klst|dögum/.test(a) ? "fyrir " + a : a); };
AB.longDate = function (d) { return WD[d.getUTCDay()] + " " + d.getUTCDate() + ". " + MON[d.getUTCMonth()] + " " + d.getUTCFullYear(); };
// „Í dag“, „Á morgun“, annars „Laugardagur 12. desember“
AB.dayHead = function (s) {
  var d = pd(s), t = pd(ymd(nowUTC())), diff = Math.round((d - t) / 864e5);
  if (diff === 0) return "Í dag"; if (diff === 1) return "Á morgun";
  var w = WD[d.getUTCDay()]; return w.charAt(0).toUpperCase() + w.slice(1) + " " + d.getUTCDate() + ". " + MON[d.getUTCMonth()] + (d.getUTCFullYear() !== t.getUTCFullYear() ? " " + d.getUTCFullYear() : "");
};
AB.loading = function (box, txt) { box.innerHTML = ""; box.appendChild(el("p", "loading", txt || "Hleð…")); };
AB.fail = function (box, txt) { box.innerHTML = ""; box.appendChild(el("p", "err", txt)); };

// ---- Lið: sama nafnasamræming og í appinu („Þór Ak.“ = Þór) ----
var ALIAS = { "þór ak.": "Þór", "þór ak": "Þór", "þór akureyri": "Þór", "ka akureyri": "KA", "skautafélag akureyrar": "SA" };
var teamName = AB.teamName = function (x) { x = (x || "").trim(); return ALIAS[x.toLowerCase()] || x; };
AB.HOME = ["Þór", "KA", "KA/Þór", "SA"];
var SPORT_ORDER = AB.SPORT_ORDER = ["Handbolti", "Fótbolti", "Körfubolti", "Blak", "Íshokkí"];
var SPORT_ICON = AB.SPORT_ICON = { "Fótbolti": "⚽", "Handbolti": "🤾", "Körfubolti": "🏀", "Blak": "🏐", "Íshokkí": "🏒" };
var BASE_TEAMS = [["Þór","Handbolti","Karlar"],["KA","Handbolti","Karlar"],["KA/Þór","Handbolti","Konur"],["Þór","Fótbolti","Karlar"],["KA","Fótbolti","Karlar"],["Þór","Fótbolti","Konur"],["KA","Fótbolti","Konur"],["Þór","Körfubolti","Karlar"],["Þór","Körfubolti","Konur"],["KA","Blak","Karlar"],["KA","Blak","Konur"],["SA","Íshokkí","Karlar"],["SA","Íshokkí","Konur"]];
var myTeams = AB.myTeams = function () { try { return JSON.parse(store("myTeams") || "[]"); } catch (e) { return []; } };
var isMine = AB.isMine = function (club, sport, gender) { return myTeams().indexOf(club + "|" + sport + "|" + gender) >= 0; };
var gameMine = AB.gameMine = function (e) { return (e.teams || []).some(function (t) { return isMine(teamName(t), e.sport, e.gender); }); };

var LOGOS = {};
AB.loadLogos = function () { return getJSON("logos.json").then(function (l) { LOGOS = l || {}; }, function () {}); };
function logoFor(n) { n = teamName(n); return LOGOS[n] || LOGOS[n === "Þór" ? "Þór Ak." : n] || ""; }
var crest = AB.crest = function (n, sport) {
  var u = (sport && LOGOS[teamName(n) + "|" + sport]) || logoFor(n); // „lið|íþrótt“ fyrst (t.d. U20|Íshokkí), svo bara nafnið
  if (u) { var i = el("img", "crest"); i.src = u; i.alt = ""; i.loading = "lazy"; i.onerror = function () { i.replaceWith(ph(n)); }; return i; }
  return ph(n);
  function ph(n) { var s = el("span", "crest ph", (n || "?").replace(/[^A-Za-zÁÐÉÍÓÚÝÞÆÖáðéíóúýþæö]/g, "").slice(0, 3).toUpperCase()); s.setAttribute("aria-hidden", "true"); return s; }
};

// ================= Haus, valstika og fótur =================
AB.page = function (opt) {
  var page = opt.page || "index", h = $("site-header"), f = $("site-footer");
  if (h) {
    // Haus: ljós stika með logoi (umferðarljós með hjarta) til vinstri, dagsetning til hægri, fliparnir í línu undir
    var hd = el("header", "mast");
    var row = el("div", "wrap mast-row");
    var logo = el("a", "logo"); logo.href = "index.html"; logo.setAttribute("aria-label", AB.NAME + " – forsíða");
    logo.innerHTML = '<svg class="tl" viewBox="0 0 26 64" aria-hidden="true" focusable="false">' +
      '<rect class="tl-box" x="0.75" y="0.75" width="24.5" height="62.5" rx="12.25"/>' +
      '<path class="tl-heart" d="M13 20.2c-.3 0-.6-.1-.8-.3-3.6-3-6.1-5.3-6.1-8.1 0-2.1 1.6-3.7 3.6-3.7 1.4 0 2.6.8 3.3 1.9.7-1.1 1.9-1.9 3.3-1.9 2 0 3.6 1.6 3.6 3.7 0 2.8-2.5 5.1-6.1 8.1-.2.2-.5.3-.8.3z"/>' +
      '<circle class="tl-y" cx="13" cy="32" r="6.2"/><circle class="tl-g" cx="13" cy="50.5" r="6.2"/></svg>';
    var lt = el(page === "index" ? "h1" : "span", "lt");
    lt.appendChild(el("b", "", "Hjarta")); lt.appendChild(document.createTextNode(" ")); lt.appendChild(el("small", "", "AKUREYRAR")); // bil: „Hjarta AKUREYRAR“ í texta (H1 forsíðu)
    logo.appendChild(lt); row.appendChild(logo);
    var right = el("div", "mast-r");
    right.appendChild(el("span", "today", AB.longDate(nowUTC())));
    var ab = el("a", "btn solid", "Sækja appið"); ab.id = "appBtn"; ab.href = APP_STORE_URL || "#"; ab.hidden = !APP_STORE_URL; right.appendChild(ab);
    right.appendChild(themeButton());
    row.appendChild(right); hd.appendChild(row);
    var bar = el("div", "navbar"), nw = el("div", "wrap nav-wrap");
    var nav = el("nav", "nav"); nav.setAttribute("aria-label", "Efnisflokkar");
    AB.NAV.forEach(function (n) { var a = el("a", "", n[1]); a.href = n[0] + ".html"; if (n[0] === page) a.setAttribute("aria-current", "page"); nav.appendChild(a); });
    nw.appendChild(nav); bar.appendChild(nw);
    hd.setAttribute("data-shell", "1"); bar.setAttribute("data-shell", "1"); // forbirting.py vistar hausinn í HTML (tenglar sjást án JavaScript)
    h.replaceWith(hd, bar); // fliparöðin er utan hausins svo hún geti fest sig efst á allri síðunni
    // Skuggi undir fliparöðinni þegar hún er föst (hausinn horfinn upp af skjánum)
    var stuckTick = false;
    var onScroll = function () { if (stuckTick) return; stuckTick = true; requestAnimationFrame(function () { stuckTick = false; bar.classList.toggle("stuck", hd.getBoundingClientRect().bottom <= 0); }); };
    window.addEventListener("scroll", onScroll, { passive: true }); onScroll();
    // Í síma: opni flipinn alltaf sýnilegur í röðinni sem rennur til hliðar (aftur þegar letrið hefur hlaðist, því breiddin breytist)
    var showCur = function () {
      var cur = nav.querySelector('[aria-current="page"]');
      if (cur && nav.scrollWidth > nav.clientWidth) nav.scrollLeft = Math.max(0, cur.offsetLeft - (nav.clientWidth - cur.offsetWidth) / 2);
    };
    showCur(); window.addEventListener("load", showCur);
    try { document.fonts.ready.then(showCur); } catch (e) {}
  }
  if (f) {
    var ft = el("footer", "wrap"); ft.id = "fotur";
    // Fótur í þremur dálkum: um vefinn · tenglar · hafa samband (í síma hver undir öðrum)
    var cols = el("div", "fcols"), about = el("div", "fabout");
    about.appendChild(el("h2", "", AB.NAME));
    about.appendChild(el("p", "", AB.NAME + " safnar fréttum, viðburðum, íþróttaleikjum og flugi á Akureyri á einn stað. Efnið kemur frá miðlunum og félögunum sjálfum og við vísum á það, en afritum það ekki."));
    cols.appendChild(about);
    // Tenglar í miðjunni: Um / Auglýsa / Hafa samband opna sinn texta undir fætinum (einn í einu); #um, #auglysa, #samband í slóð opnar hann beint.
    var fn = el("nav", "flinks"); fn.setAttribute("aria-label", "Um vefinn");
    var panel = el("div", "fpanel"); panel.hidden = true; panel.setAttribute("role", "region");
    var openKey = null, btns = {};
    var showInfo = function (k, scroll) {
      if (openKey === k || !INFO[k]) { openKey = null; panel.hidden = true; panel.innerHTML = ""; panel.removeAttribute("id"); }
      else {
        openKey = k; panel.innerHTML = INFO[k][1]; panel.id = k; panel.hidden = false;
        if (k === "midlar") { var ul = panel.querySelector("ul"); MEDIA.forEach(function (m) { var li = el("li"), a = el("a", "", m[0]); a.href = m[1]; a.target = "_blank"; a.rel = "noopener"; li.appendChild(a); li.appendChild(el("small", "", m[2])); ul.appendChild(li); }); }
        if (scroll) panel.scrollIntoView({ block: "start", behavior: scroll === "now" ? "auto" : "smooth" });
      }
      Object.keys(btns).forEach(function (x) { btns[x].setAttribute("aria-expanded", x === openKey ? "true" : "false"); });
    };
    [["um"], ["auglysa"], ["personuvernd.html", "Persónuvernd"], ["samband"], ["fyrirvari"], ["midlar"], ["app", "Sækja appið"]].forEach(function (x) {
      var a;
      if (INFO[x[0]]) {
        a = el("a", "", INFO[x[0]][0]); a.href = "#" + x[0]; a.setAttribute("aria-expanded", "false"); btns[x[0]] = a;
        a.onclick = function (ev) { ev.preventDefault(); showInfo(x[0], true); };
      } else if (x[0] === "app") {
        a = el("a", "", x[1]); a.href = APP_STORE_URL || "#"; a.hidden = !APP_STORE_URL;
      } else { a = el("a", "", x[1]); a.href = x[0]; }
      fn.appendChild(a);
    });
    cols.appendChild(fn);
    var con = el("div", "fcontact");
    con.appendChild(el("h2", "", "Hafa samband"));
    var cp = el("p"), ml = el("a", "", EMAIL); ml.href = "mailto:" + EMAIL; cp.appendChild(ml); con.appendChild(cp);
    cols.appendChild(con);
    ft.appendChild(cols); ft.appendChild(panel); ft.setAttribute("data-shell", "1"); f.replaceWith(ft);
    var fromHash = function (scroll) { var k = (location.hash || "").slice(1); if (k === "appid") k = "um"; if (INFO[k] && openKey !== k) showInfo(k, scroll); };
    fromHash("now"); window.addEventListener("hashchange", function () { fromHash(true); });
  }
  mountTeamsDialog();
  visit(opt.view || "news");
  topBanner(page);
  sponsor(page);
  halfAd(page);
};

// ================= Textar í fætinum (áður meira.html) =================
var EMAIL = AB.EMAIL = "hjarta@hjartaakureyrar.is";
var AD_EMAIL = AB.AD_EMAIL = "auglysingar@hjartaakureyrar.is";  // auglýsingafyrirspurnir (Cloudflare Email Routing → Gmail)
var MAIL = '<a href="mailto:' + EMAIL + '">' + EMAIL + '</a>';
var INFO = {
  um: ["Um Hjarta Akureyrar", '<h3>Um Hjarta Akureyrar</h3><p>Hjarta Akureyrar safnar á einn stað fréttum, viðburðum, íþróttaleikjum, flugi, veðri, mat, lausum störfum og fasteignum á Akureyri og nágrenni. Efnið kemur frá staðbundnum miðlum, sveitarfélögum, félögum og fyrirtækjum, og frá landsmiðlum þegar frétt fjallar um Akureyri. Hver frétt vísar á upprunalegu greinina hjá miðlinum sem birti hana. Við afritum ekki efnið. Vefurinn er rekinn af Hjarta Akureyrar ehf.</p>' +
    '<h3>Appið</h3><p>App Hjarta Akureyrar fyrir iPhone er væntanlegt í App Store. Þar verður sama efni og hér, auk tilkynninga á leikdögum þinna liða.</p>'],
  samband: ["Hafa samband", '<h3>Hafa samband</h3><p>Ábendingar, leiðréttingar og spurningar: ' + MAIL + '</p><p>Ef þú átt efni sem birtist hér og vilt að það sé leiðrétt eða fjarlægt, sendu okkur línu og við bregðumst fljótt við.</p>'],
  personuvernd: ["Persónuvernd", '<h3>Persónuvernd</h3><p>Við biðjum ekki um nafn, netfang eða innskráningu, vistum ekki IP-tölur og notum engar auglýsinga- eða rakningarkökur.</p><p><a href="personuvernd.html">Lesa alla persónuverndarstefnuna ›</a></p>'],
  auglysa: ["Auglýsa á vefnum", '<h3>Auglýsa á vefnum</h3><p>Auglýsingar á Hjarta Akureyrar koma beint frá fyrirtækjum, eru merktar sem auglýsingar og byggja ekki á því hvað notendur hafa skoðað.</p><p>Auglýsingapláss eru í þremur stöðluðum stærðum: <b>970×90</b> (borði efst; 728×90 á spjaldtölvum og 320×100 í símum), <b>300×250</b> og <b>300×600</b> (hliðardálkur). Sendu fyrirspurn á <a href="mailto:' + AD_EMAIL + '?subject=Augl%C3%BDsing%20%C3%A1%20Hjarta%20Akureyrar">' + AD_EMAIL + '</a>.</p>'],
  fyrirvari: ["Fyrirvari", '<h3>Fyrirvari</h3><p>Upplýsingar um viðburði, leiki, flug, opnunartíma, störf og fasteignir eru sóttar sjálfkrafa af vefjum annarra og geta breyst án fyrirvara. Staðfestu alltaf tíma og verð hjá viðkomandi áður en þú bókar, kaupir eða mætir.</p>'],
  midlar: ["Miðlarnir", '<h3>Miðlarnir sem eru lesnir</h3><ul class="media-list"></ul>']
};
// Miðlarnir sem gagnavélin les (úr FEEDS í frettir.py, desember 2026) – uppfæra ef FEEDS breytist
var MEDIA = [
  ["Akureyri.net", "https://www.akureyri.net/", "Fréttamiðill"], ["Kaffið", "https://www.kaffid.is/", "Fréttamiðill"], ["Vikudagur", "https://www.vikudagur.is/", "Fréttamiðill"],
  ["Dal.is", "https://dal.is/", "Fréttamiðill"],
  ["RÚV", "https://www.ruv.is/", "Landsmiðill (fréttir um Akureyri)"], ["mbl.is", "https://www.mbl.is/", "Landsmiðill (fréttir um Akureyri)"], ["Vísir", "https://www.visir.is/", "Landsmiðill (fréttir um Akureyri)"],
  ["Fótbolti.net", "https://fotbolti.net/", "Íþróttir"], ["KA", "https://www.ka.is/", "Íþróttir"], ["Þór", "https://www.thorsport.is/", "Íþróttir"], ["Skautafélag Akureyrar", "https://www.sasport.is/", "Íþróttir"], ["Hlíðarfjall", "https://www.hlidarfjall.is/", "Íþróttir"],
  ["Akureyrarbær", "https://www.akureyri.is/", "Bærinn"], ["Norðurorka", "https://www.no.is/", "Bærinn"], ["Vistorka", "https://www.vistorka.is/", "Bærinn"],
  ["Fjallabyggð", "https://www.fjallabyggd.is/", "Nærsveitir"], ["Eyjafjarðarsveit", "https://www.esveit.is/", "Nærsveitir"], ["Hörgársveit", "https://www.horgarsveit.is/", "Nærsveitir"], ["Grýtubakkahreppur", "https://www.grenivik.is/", "Nærsveitir"], ["Svalbarðsstrandarhreppur", "https://www.svalbardsstrond.is/", "Nærsveitir"],
  ["Háskólinn á Akureyri", "https://www.unak.is/", "Menntun"], ["Menntaskólinn á Akureyri", "https://www.ma.is/", "Menntun"], ["VMA", "https://www.vma.is/", "Menntun"],
  ["Menningarfélag Akureyrar", "https://www.mak.is/", "Menning"], ["Listasafnið á Akureyri", "https://www.listak.is/", "Menning"], ["Minjasafnið á Akureyri", "https://www.minjasafnid.is/", "Menning"], ["Visit Akureyri", "https://www.visitakureyri.is/", "Menning"],
  ["Samherji", "https://www.samherji.is/", "Fyrirtæki"], ["Kjarnafæði Norðlenska", "https://www.kn.is/", "Fyrirtæki"], ["Norlandair", "https://www.norlandair.is/", "Fyrirtæki"], ["SBA-Norðurleið", "https://www.sba.is/", "Fyrirtæki"], ["Glerártorg", "https://www.glerartorg.is/", "Fyrirtæki"]
];

// ================= Ljóst / dökkt útlit =================
// Klasinn .dark á <html> er settur strax í <head> hverrar síðu (svo hún blikki ekki ljós). Val notandans („light“/„dark“) er í
// localStorage (theme) og gildir á öllum síðum; ef ekkert er valið fylgir síðan stillingu tækisins, líka ef hún breytist.
function setTheme(dark) {
  var r = document.documentElement; r.classList.toggle("dark", dark); r.style.colorScheme = dark ? "dark" : "light";
  var b = document.getElementById("themeBtn");
  if (b) { b.setAttribute("aria-label", dark ? "Skipta í ljóst útlit" : "Skipta í dökkt útlit"); b.setAttribute("aria-pressed", dark ? "true" : "false"); }
}
function themeButton() {
  var b = el("button", "theme-btn"); b.type = "button"; b.id = "themeBtn";
  b.innerHTML = '<svg class="moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/></svg>' +
    '<svg class="sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6"/></svg>';
  b.addEventListener("click", function () { var d = !document.documentElement.classList.contains("dark"); store("theme", d ? "dark" : "light"); setTheme(d); });
  setTimeout(function () { setTheme(document.documentElement.classList.contains("dark")); }, 0);
  return b;
}
try {
  var mq = window.matchMedia("(prefers-color-scheme: dark)");
  var onSys = function () { if (!store("theme")) setTheme(mq.matches); };
  if (mq.addEventListener) mq.addEventListener("change", onSys); else if (mq.addListener) mq.addListener(onSys);
} catch (e) {}

// ================= Auglýsing í hægri dálki (gögn í auglysingar.json) =================
// "stadur": "allt" = allar síður, "forsida" = aðeins forsíðan, eða listi af síðum (t.d. ["matur", "storf"]).
// Birtist aðeins frá "fra" til og með "til" (íslenskur dagur = UTC). Kemur í stað auða auglýsingareitsins (.ad-mrec) í hægri dálkinum.
// Á tölvu fylgir hún með þegar skrunað er (neðst í dálkinum). Engin rakning, engin kex, engar utanaðkomandi skriftur.
// Auglýsing í gildi? (auglysingar.json: virk, fra/til, síður). svaedi „efst“ = borði efst á síðu, annars hægri dálkur.
function adOk(x, page, svaedi, dag) {
  if (!x || !x.mynd || !x.tengill || x.virk === false || (x.fra && x.fra > dag) || (x.til && dag > x.til)) return false;
  if ((x.svaedi || "hlid") !== svaedi) return false;
  var st = x.flipar || x.stadur || "allt";
  return st === "allt" || st === page || (st === "forsida" && page === "index") ||
    (Array.isArray(st) && (st.indexOf(page) >= 0 || (page === "index" && st.indexOf("forsida") >= 0)));
}

// ================= Auglýsingaborði efst (2026-12-19) =================
// Fyrsta auglýsing með svaedi „efst“ birtist sem borði efst í efnissvæðinu (undir flipaslánni), eins á öllum síðum.
// Síðasti borði HVERRAR SÍÐU er geymdur í vafranum („tb:<síða>“) svo réttur borði birtist strax (ekkert stökk), t.d. Verdi á
// Flugi og Hvammur á hinum (2026-12-31); fersk auglysingar.json staðfestir/fjarlægir.
// Smellur telst í Worker /click sem „ad:<id>“ (sér í /stats, ekki í „Mest lesið“).
function topBanner(page) {
  var main = document.querySelector("main.wrap"); if (!main) return;
  var box = null;
  function show(a) {
    if (box) box.remove();
    box = el("aside", "tb"); box.setAttribute("aria-label", "Auglýsing");
    var link = el("a"); link.href = a.tengill; link.target = "_blank"; link.rel = "sponsored noopener";
    link.setAttribute("data-ad", a.id || "auglysing");
    var pic = el("picture");
    if (a.webp) { var so = el("source"); so.type = "image/webp"; so.srcset = a.webp; so.sizes = "(max-width: 767px) calc(100vw - 32px), 600px"; pic.appendChild(so); }
    var img = el("img"); img.src = a.mynd; img.alt = a.alt || ("Auglýsing frá " + (a.auglysandi || "")); img.decoding = "async";
    if (a.breidd && a.haed) { img.width = a.breidd; img.height = a.haed; }
    img.onerror = function () { box.remove(); box = null; placeholders(false); };
    pic.appendChild(img); link.appendChild(pic);
    var lab = el("span", "tb-l", "Auglýsing"); lab.setAttribute("aria-hidden", "true"); link.appendChild(lab);
    box.appendChild(link); main.insertBefore(box, main.firstChild);
    placeholders(true);
  }
  // auði grái borðinn (.ad-top) víkur meðan raunverulegur borði er sýndur
  function placeholders(on) { document.querySelectorAll(".ad.ad-top").forEach(function (p) { if (p.dataset.tbHid === undefined) p.dataset.tbHid = p.hidden ? "1" : ""; p.hidden = on || p.dataset.tbHid === "1"; }); }
  var dag = new Date(nowUTC()).toISOString().slice(0, 10), cached = null;
  try { cached = JSON.parse(localStorage.getItem("tb:" + page) || "null"); localStorage.removeItem("tb"); } catch (e) {}
  if (cached && adOk(cached, page, "efst", dag)) show(cached);
  getJSON("auglysingar.json").then(function (d) {
    var a = ((d && d.auglysingar) || []).filter(function (x) { return adOk(x, page, "efst", dag); })[0];
    try { if (a) localStorage.setItem("tb:" + page, JSON.stringify(a)); else localStorage.removeItem("tb:" + page); } catch (e) {}
    if (!a) { if (box) { box.remove(); box = null; placeholders(false); } return; }
    if (!cached || JSON.stringify(cached) !== JSON.stringify(a)) show(a);
  }).catch(function () {});
}

function sponsor(page) {
  var slot = document.querySelector("#adside .ad-mrec") || document.querySelector(".side .ad-mrec");
  if (!slot) return;
  getJSON("auglysingar.json").then(function (d) {
    var dag = new Date(nowUTC()).toISOString().slice(0, 10);
    var a = ((d && d.auglysingar) || []).filter(function (x) { return adOk(x, page, "hlid", dag); })[0];
    if (!a) return; // engin auglýsing í gildi → auði reiturinn helst
    var box = el("aside", "spons"); box.setAttribute("aria-label", "Auglýsing");
    box.appendChild(el("p", "spons-l", "Auglýsing"));
    var link = el("a"); link.href = a.tengill; link.target = "_blank"; link.rel = "sponsored noopener noreferrer";
    var img = el("img"); img.src = a.mynd; img.alt = a.alt || ("Auglýsing frá " + (a.auglysandi || "")); img.loading = "lazy"; img.decoding = "async";
    if (a.breidd && a.haed) { img.width = a.breidd; img.height = a.haed; }
    link.appendChild(img); box.appendChild(link);
    var col = slot.closest(".side, .c-adside");
    var inSticky = !!slot.closest(".wheelbox"); // Matur: lukkuhjólsdálkurinn fylgir þegar með við skrun
    var parent = slot.parentNode, next = slot.nextSibling;
    if (col && col.classList.contains("side") && !inSticky) { slot.remove(); col.appendChild(box); } // neðst í dálkinum, svo hún skyggi ekki á annað efni
    else slot.replaceWith(box);
    if (col) col.classList.add("has-ad");
    if (!inSticky) box.classList.add("stick");
    img.onerror = function () { box.remove(); parent.insertBefore(slot, next && next.parentNode === parent ? next : null); if (col) col.classList.remove("has-ad"); };
  }).catch(function () {});
}

// ================= 300×600 reiturinn (.ad-half) + símaútgáfa (2026-12-27) =================
// Keypt auglýsing með svaedi „halft“ (mynd, helst 300×600) gengur fyrir. Annars birtist okkar eigin „Viltu auglýsa hér?“
// (færslan "auglystu-her" með "eigin": true í auglysingar.json). Hún er teiknuð STRAX á forsíðu og Fréttum (engin bið eftir
// JSON, ekkert hopp) og víkur sjálfkrafa þegar keypt auglýsing er í gildi – kemur aftur þegar sú keypta rennur út.
// Sími: reiturinn sjálfur er falinn; símaútgáfan fer í [data-halft-m] (forsíða: milli Stöðunnar og Flugs) og í fréttalistann
// (AB.halfAdMobile, á eftir 10. frétt). Smellur telst sem „ad:<id>“ á /stats.
var HOUSE_ID = "auglystu-her", HOUSE_PAGES = ["index", "frettir"];
var HOUSE_HREF = "mailto:" + AD_EMAIL + "?subject=" + encodeURIComponent("Auglýsing á Hjarta Akureyrar");
var half = { paid: null, house: false, page: "" };
function houseSvg() {
  return '<svg class="hq-tl" viewBox="0 0 26 64" aria-hidden="true" focusable="false">' +
    '<rect x="0.6" y="0.6" width="24.8" height="62.8" rx="12.4" fill="#22252C" stroke="#4A4E58" stroke-width="0.5"/>' +
    '<path class="hq-heart" fill="#E3262F" d="M13 20.2c-.3 0-.6-.1-.8-.3-3.6-3-6.1-5.3-6.1-8.1 0-2.1 1.6-3.7 3.6-3.7 1.4 0 2.6.8 3.3 1.9.7-1.1 1.9-1.9 3.3-1.9 2 0 3.6 1.6 3.6 3.7 0 2.8-2.5 5.1-6.1 8.1-.2.2-.5.3-.8.3z"/>' +
    '<circle cx="13" cy="32" r="6.2" fill="#5C4710"/><circle cx="13" cy="50.5" r="6.2" fill="#14442C"/></svg>';
}
function houseAd(mobile) {
  var a = el("a", "hq" + (mobile ? " hq-s" : "")); a.href = HOUSE_HREF; a.setAttribute("data-ad", HOUSE_ID);
  a.setAttribute("aria-label", "Viltu auglýsa hér? Hafðu samband á " + AD_EMAIL);
  a.innerHTML = houseSvg() + '<span class="hq-c" aria-hidden="true"><span class="hq-h">Viltu<br>auglýsa hér?</span>' +
    '<span class="hq-btn">Hafðu samband</span><span class="hq-mail">' + AD_EMAIL + "</span>" +
    (mobile ? "" : '<span class="hq-n">Hjarta Akureyrar</span>') + "</span>";
  return a;
}
function paidHalf(x) {
  var a = el("a", "hq-paid"); a.href = x.tengill; a.target = "_blank"; a.rel = "sponsored noopener"; a.setAttribute("data-ad", x.id || "auglysing");
  var img = el("img"); img.src = x.mynd; img.alt = x.alt || ("Auglýsing frá " + (x.auglysandi || "")); img.decoding = "async";
  if (x.breidd && x.haed) { img.width = x.breidd; img.height = x.haed; }
  a.appendChild(img); return a;
}
function halfFill(box, mobile) {
  box.innerHTML = "";
  if (!half.paid && !half.house) return false;
  box.appendChild(el("p", "spons-l", "Auglýsing"));
  box.appendChild(half.paid ? paidHalf(half.paid) : houseAd(mobile));
  return true;
}
AB.halfAdMobile = function () {
  var b = el("aside", "halft-m"); b.setAttribute("aria-label", "Auglýsing");
  return halfFill(b, true) ? b : null;
};
function halfPaint() {
  document.querySelectorAll(".ad.ad-half").forEach(function (s) { s.classList.toggle("halft", halfFill(s, false)); });
  document.querySelectorAll("[data-halft-m]").forEach(function (m) { m.hidden = !halfFill(m, true); });
  document.querySelectorAll(".halft-m").forEach(function (m) { if (!halfFill(m, true)) m.remove(); });
}
function halfAd(page) {
  half.page = page;
  half.house = HOUSE_PAGES.indexOf(page) >= 0; // teiknuð strax; JSON staðfestir (eða fjarlægir) hana
  if (half.house) halfPaint();
  getJSON("auglysingar.json").then(function (d) {
    var L = (d && d.auglysingar) || [], dag = new Date(nowUTC()).toISOString().slice(0, 10);
    var paid = L.filter(function (x) { return !x.eigin && adOk(x, page, "halft", dag); })[0] || null;
    var h = L.filter(function (x) { return x.eigin && x.id === HOUSE_ID; })[0];
    var house = !!h && adOk(Object.assign({ mynd: "-", tengill: "-" }, h), page, "halft", dag);
    if (paid === half.paid && house === half.house) return;
    half.paid = paid; half.house = house; halfPaint();
  }).catch(function () {});
}

// Sama nafnlausa heimsóknatalning og áður (tilviljanakennt auðkenni í vafranum, engin IP-tala vistuð)
function visit(view) {
  var id = ""; try { id = localStorage.getItem("vid") || ""; if (!id) { id = Math.random().toString(36).slice(2) + Date.now().toString(36); localStorage.setItem("vid", id); } } catch (e) { id = "s" + Math.random().toString(36).slice(2) + Date.now().toString(36); }
  // „Ekki telja þetta tæki“ (fyrir eigin tæki): opna síðuna með ?ekkitelja – ?telja afturkallar. Gildir fyrir þennan vafra.
  var q = location.search, off = false;
  try {
    if (/[?&]ekkitelja\b/.test(q)) { localStorage.setItem("ekkitelja", "1"); navigator.sendBeacon(API + "/ignore", JSON.stringify({ i: id, on: 1 })); alertBar("Þetta tæki er ekki talið í heimsóknatölunum (?telja afturkallar)."); }
    else if (/[?&]telja\b/.test(q)) { localStorage.removeItem("ekkitelja"); navigator.sendBeacon(API + "/ignore", JSON.stringify({ i: id, on: 0 })); alertBar("Þetta tæki er talið aftur."); }
    off = localStorage.getItem("ekkitelja") === "1";
  } catch (e) {}
  if (off) return;
  // Tækjategund (2027-01-02): aðeins s = sími, t = tölva, p = spjaldtölva. iPad segist oft vera Mac → Mac með snertiskjá telst spjaldtölva.
  var ua = navigator.userAgent || "", touch = navigator.maxTouchPoints || 0;
  var dt = /iPad|Tablet|PlayBook|Silk|Kindle/i.test(ua) || (/Android/i.test(ua) && !/Mobile/i.test(ua)) || (/Macintosh/i.test(ua) && touch > 1) ? "p"
    : /Mobi|iPhone|iPod|Android|Windows Phone/i.test(ua) ? "s" : "t";
  function ping() { if (document.hidden) return; try { navigator.sendBeacon(API + "/visit", JSON.stringify({ i: id, v: view, d: dt })); } catch (e) {} }
  ping(); setInterval(ping, 120000); document.addEventListener("visibilitychange", function () { if (!document.hidden) ping(); });
}
function alertBar(msg) {
  var d = document.createElement("div"); d.textContent = msg; d.setAttribute("role", "status");
  d.style.cssText = "position:fixed;left:50%;bottom:calc(16px + env(safe-area-inset-bottom,0px));transform:translateX(-50%);background:#14202b;color:#fff;padding:10px 14px;border-radius:10px;font-size:14px;z-index:9999;max-width:90vw;box-shadow:0 4px 14px rgba(0,0,0,.25)";
  document.body.appendChild(d); setTimeout(function () { d.remove(); }, 6000);
}
// Smellur á frétt telst í „Mest lesið“ (sami teljari og appið)
document.addEventListener("click", function (e) {
  var a = e.target.closest && e.target.closest("a[data-track], a[data-ad]"); if (!a) return;
  try { if (localStorage.getItem("ekkitelja") === "1") return; } catch (x) {}
  try { navigator.sendBeacon(API + "/click", a.hasAttribute("data-ad") ? "ad:" + a.getAttribute("data-ad") : a.href); } catch (x) {}
});

// ================= Liðaval („Mín lið“) =================
var teamsListeners = [];
AB.onTeams = function (fn) { teamsListeners.push(fn); };
function mountTeamsDialog() {
  if ($("teamsDlg")) return;
  var d = el("dialog"); d.id = "teamsDlg"; d.setAttribute("aria-labelledby", "dlgTitle");
  d.innerHTML = '<form method="dialog"><div class="dlg-h"><h2 id="dlgTitle">Mín lið</h2><p>Leikir þinna liða fá merkið „Mitt lið“ og þau eru auðkennd í stöðutöflunni. Valið vistast aðeins í þessum vafra.</p></div>' +
    '<div class="dlg-b" id="dlgBody"></div><div class="dlg-f"><button class="btn" value="cancel" type="submit">Hætta við</button><button class="btn solid" value="save" type="submit">Vista</button></div></form>';
  document.body.appendChild(d);
  d.addEventListener("close", function () {
    if (d.returnValue !== "save") return;
    var v = [].slice.call($("dlgBody").querySelectorAll("input[value]")).filter(function (x) { return x.checked; }).map(function (x) { return x.value; });
    store("myTeams", JSON.stringify(v));
    teamsListeners.forEach(function (fn) { fn(); });
  });
}
AB.openTeams = function () {
  getJSON("events.json").catch(function () { return []; }).then(function (ev) {
    var body = $("dlgBody"), sel = myTeams(); body.innerHTML = "";
    var teams = BASE_TEAMS.slice();
    ev.filter(function (e) { return e.source === "Íþróttir"; }).forEach(function (e) { (e.teams || []).forEach(function (t) { var k = [teamName(t), e.sport, e.gender]; if (e.sport && e.gender && !teams.some(function (x) { return x.join("|") === k.join("|"); })) teams.push(k); }); });
    var CO = ["Þór", "KA", "KA/Þór", "SA"];
    teams.sort(function (a, b) { return (SPORT_ORDER.indexOf(a[1]) - SPORT_ORDER.indexOf(b[1])) || (CO.indexOf(a[0]) - CO.indexOf(b[0])) || (a[2] === "Karlar" ? -1 : 1); });
    body.appendChild(el("h3", "", "Félög"));
    ["Þór", "KA", "SA"].forEach(function (c) {
      var of = teams.filter(function (t) { return t[0] === c || t[0].split("/").indexOf(c) >= 0; });
      var lab = el("label"), cb = el("input"); cb.type = "checkbox";
      cb.checked = of.every(function (t) { return sel.indexOf(t.join("|")) >= 0; });
      cb.addEventListener("change", function () { of.forEach(function (t) { var x = body.querySelector('input[value="' + t.join("|") + '"]'); if (x) x.checked = cb.checked; }); });
      lab.appendChild(cb); lab.appendChild(document.createTextNode(c + " – öll lið")); body.appendChild(lab);
    });
    var cur = "";
    teams.forEach(function (t) {
      if (t[1] !== cur) { cur = t[1]; body.appendChild(el("h3", "", (SPORT_ICON[cur] || "") + " " + cur)); }
      var lab = el("label"), cb = el("input"); cb.type = "checkbox"; cb.value = t.join("|"); cb.checked = sel.indexOf(cb.value) >= 0;
      lab.appendChild(cb); lab.appendChild(document.createTextNode(t[0] + " " + (t[2] === "Konur" ? "kvenna" : "karla"))); body.appendChild(lab);
    });
    $("teamsDlg").showModal();
  });
};

// ================= Fréttir =================
AB.sortNews = function (news) { return news.filter(function (a) { return a.title; }).sort(function (a, b) { return (b.date || "").localeCompare(a.date || ""); }); };
function byline(n) { var b = el("div", "by"); b.appendChild(el("b", "", n.source)); b.appendChild(document.createTextNode(" · " + agoTxt(n.date))); return b; }
// Fyrsta setningin úr útdrætti fréttar (fréttaflipinn sýnir aðeins hana). Punktur telst setningarlok ef stór stafur, tala eða
// gæsalappir koma á eftir og orðið á undan er ekki skammstöfun („kl.“, „t.d.“ …) eða raðtala („2. sæti“ – lágstafur á eftir).
var ABBR = /(^|\s)(kl|t\.d|o\.fl|o\.s\.frv|þ\.e|þ\.á\.m|m\.a|u\.þ\.b|sbr|nr|ca|dr|hr|skv|ath|frh|o\.þ\.h|e\.t\.v|þ\.m\.t)\.$/i;
AB.firstSentence = function (txt) {
  txt = String(txt || "").replace(/\s+/g, " ").trim();
  var re = /[.!?…]+["“”»']?(?=\s+["„“«]?[A-ZÁÐÉÍÓÚÝÞÆÖ0-9])/g, m;
  while ((m = re.exec(txt))) {
    var head = txt.slice(0, m.index + 1);
    if (m[0] === "." && ABBR.test(head)) continue;
    return txt.slice(0, m.index + m[0].length);
  }
  return txt.replace(/\s*(\.\.\.|…)$/, "…");
};
AB.newsLead = function (lead) { // stóra fréttin: mynd, fyrirsögn, miðill og tími – enginn inngangstexti (Hermann 2027-01-02)
  var a = el("a"); a.href = lead.link; a.target = "_blank"; a.rel = "noopener"; a.dataset.track = "1";
  if (lead.image) { var im = el("div", "img"), i = el("img"); i.src = lead.image; i.alt = lead.title; im.appendChild(i); a.appendChild(im); }
  a.appendChild(el("h3", "hl", lead.title));
  a.appendChild(byline(lead));
  return a;
};
AB.newsItem = function (n, withSummary) {
  var it = el("a", "item" + (n.image ? "" : " noimg")); it.href = n.link; it.target = "_blank"; it.rel = "noopener"; it.dataset.track = "1";
  var t = el("div"); t.appendChild(el("h4", "hl", n.title));
  // Útdráttur aðeins ef hann er raunverulegur texti (sumir miðlar setja bara veffangið sitt þar)
  if (withSummary && n.summary && n.summary !== n.title && n.summary.trim().indexOf(" ") > 0) t.appendChild(el("p", "sum", withSummary === "first" ? AB.firstSentence(n.summary) : n.summary));
  t.appendChild(byline(n)); it.appendChild(t);
  if (n.image) { var th = el("div", "th"), ti = el("img"); ti.src = n.image; ti.alt = n.title; ti.loading = "lazy"; th.appendChild(ti); it.appendChild(th); }
  return it;
};
// Mest lesið: tenglar frá teljaranum, paraðir við news.json
// ================= Helst í fréttum (helst.json: sama frétt hjá fleiri en einum miðli) =================
// AB.helst(klasar, {n: fjöldi, open: fyrsti opinn, id: einkvæmt forskeyti}) → <section> eða null ef enginn klasi.
// Hver klasi er hnappur (aria-expanded) sem opnar fellikassa með einni línu (tengli) á hvern miðil. Aðeins einn opinn í einu.
var HELST_SEQ = 0;
function helstDate(iso) { var d = new Date(iso); return isNaN(d) ? "" : d.getUTCDate() + ". " + MONS[d.getUTCMonth()]; }
AB.helst = function (clusters, opt) {
  opt = opt || {};
  var list = (clusters || []).slice(0, opt.n || 3);
  if (!list.length) return null;
  var uid = "helst" + (++HELST_SEQ), sec = el("section", "sec helst" + (opt.cls ? " " + opt.cls : ""));
  sec.setAttribute("aria-labelledby", uid + "-h");
  var head = el("div", "sec-h"), h2 = el("h2", "", "Helst í fréttum"); h2.id = uid + "-h";
  head.appendChild(h2); head.appendChild(el("span", "helst-sub", "Fleiri en einn miðill")); sec.appendChild(head);
  var ol = el("ol", "helst-list"), btns = [];
  list.forEach(function (c, i) {
    var li = el("li"), b = el("button", "helst-q"); b.type = "button";
    var pid = uid + "-" + i, srcs = c.sources || [];
    b.setAttribute("aria-controls", pid);
    b.appendChild(el("span", "helst-n", String(i + 1)));
    var tx = el("span", "helst-t"); tx.appendChild(el("span", "helst-h", c.title));
    tx.appendChild(el("span", "helst-m", srcs.length + " miðlar · " + srcs.map(function (s) { return s.source; }).join(", ")));
    b.appendChild(tx);
    var ar = el("span", "helst-ar"); ar.setAttribute("aria-hidden", "true"); ar.innerHTML = '<svg viewBox="0 0 12 8" width="12" height="8"><path d="M1 1l5 5 5-5" fill="none" stroke="currentColor" stroke-width="1.8"/></svg>';
    b.appendChild(ar);
    var dd = el("div", "helst-drop"); dd.id = pid;
    dd.appendChild(el("p", "helst-lab", "Lesa hjá"));
    var ul = el("ul");
    srcs.forEach(function (s) {
      var a = el("a"); a.href = s.link; a.target = "_blank"; a.rel = "noopener"; a.dataset.track = "1";
      var t = el("span", "helst-st"); t.appendChild(el("b", "", s.source)); t.appendChild(el("small", "", s.title));
      a.appendChild(t); a.appendChild(el("time", "", helstDate(s.date)));
      var go = el("span", "helst-go", "↗"); go.setAttribute("aria-hidden", "true"); a.appendChild(go);
      var row = el("li"); row.appendChild(a); ul.appendChild(row);
    });
    dd.appendChild(ul);
    var set = function (on) { b.setAttribute("aria-expanded", on ? "true" : "false"); dd.hidden = !on; li.classList.toggle("open", on); };
    set(!!opt.open && i === 0);
    b.addEventListener("click", function () {
      var on = b.getAttribute("aria-expanded") !== "true";
      btns.forEach(function (x) { x(false); });
      set(on);
    });
    btns.push(set);
    li.appendChild(b); li.appendChild(dd); ol.appendChild(li);
  });
  sec.appendChild(ol);
  return sec;
};
// Slóðir allra frétta í fyrstu n klösunum (svo þær birtist ekki líka í fréttalista forsíðunnar)
AB.helstLinks = function (clusters, n) { var s = {}; (clusters || []).slice(0, n).forEach(function (c) { (c.sources || []).forEach(function (x) { s[x.link] = 1; }); }); return s; };

AB.renderTop = function (ol, emptyEl, news) {
  return getJSON(API + "/top").then(function (links) {
    var by = {}; news.forEach(function (n) { by[n.link] = n; });
    var items = (links || []).map(function (l) { return by[l]; }).filter(Boolean).slice(0, 5);
    ol.innerHTML = ""; emptyEl.textContent = items.length ? "" : "Ekki nóg af lestri enn til að raða."; emptyEl.hidden = !!items.length;
    items.forEach(function (n) {
      var li = el("li"), a = el("a"); a.href = n.link; a.target = "_blank"; a.rel = "noopener"; a.dataset.track = "1";
      var t = el("div"); t.appendChild(el("h4", "hl", n.title)); t.appendChild(el("div", "by", n.source)); a.appendChild(t); li.appendChild(a); ol.appendChild(li);
    });
  }, function () { emptyEl.hidden = false; emptyEl.textContent = "Mest lesið er ekki tiltækt í augnablikinu."; });
};

// ================= Viðburðir =================
var evDay = AB.evDay = function (e) { var t0 = ymd(nowUTC()), s = e.start.slice(0, 10); return s < t0 ? t0 : s; };
// Komandi viðburðir (ekki íþróttaleikir), raðaðir eftir degi og tíma; liðnir eru ekki með
AB.upcomingEvents = function (evs) {
  var t0 = ymd(nowUTC()), hm = nowUTC().toISOString().slice(11, 16);
  return evs.filter(function (e) {
    if (e.source === "Íþróttir" || e.sport) return false;
    var s = e.start.slice(0, 10), en = (e.end || e.start).slice(0, 10);
    if (en < t0) return false;
    if (s === t0 && en === t0 && e.time && e.time < hm) return false;
    return true;
  }).sort(function (a, b) { return evDay(a).localeCompare(evDay(b)) || (a.time || "").localeCompare(b.time || ""); });
};
// Forsíðureglan: ALLIR viðburðir fyrsta dagsins; ef þeir eru færri en þrír bætast við HEILIR dagar (dagur er aldrei skorinn í miðju)
AB.homeEvents = function (up) {
  var out = [], i = 0;
  while (i < up.length && out.length < 3) {
    var d = evDay(up[i]), same = up.filter(function (e) { return evDay(e) === d; });
    out = out.concat(same); i += same.length;
  }
  return out;
};
AB.eventRow = function (e, big) {
  var t0 = ymd(nowUTC()), a = el("a", "ev" + (big ? " big" : "")); a.href = e.link; a.target = "_blank"; a.rel = "noopener";
  var dd = pd(evDay(e)), dt = el("div", "dt"); dt.appendChild(el("b", "", dd.getUTCDate())); dt.appendChild(el("span", "", MONS[dd.getUTCMonth()])); a.appendChild(dt);
  var pic = el("div", "pic"); if (e.image) { var i = el("img"); i.src = e.image; i.alt = e.title; i.loading = "lazy"; pic.appendChild(i); } a.appendChild(pic);
  var tx = el("div"); tx.appendChild(el("h4", "hl", e.title));
  tx.appendChild(el("div", "where", [ymd(dd) === t0 ? "Í dag" : WDS[dd.getUTCDay()], e.time, e.venue || e.source || ""].filter(Boolean).join(" · ")));
  // Verð aðeins ef það stendur í gögnunum (aldrei giskað); „Ókeypis“ aðeins ef gögnin segja það
  var tags = (e.note || "").split(" · "), sold = tags.indexOf("Uppselt") >= 0, few = tags.indexOf("Fáir miðar") >= 0;
  var price = tags.filter(function (x) { return /kr\.?$|Ókeypis/.test(x); })[0];
  if (sold) tx.appendChild(el("span", "price sold", "Uppselt")); else if (price || few) tx.appendChild(el("span", "price", [few ? "Fáir miðar" : "", price || ""].filter(Boolean).join(" · ")));
  a.appendChild(tx);
  return a;
};

// ================= Leikir =================
var HB = {}, BB = {}, hbT = 0, bbT = {};
var startOf = AB.startOf = function (e) { var t = (e.time || "00:00").split(":"), d = pd(e.start); return Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate(), +t[0] || 0, +t[1] || 0); };
function nk(x) { return teamName(x).toLowerCase().replace(/[ .]/g, ""); }
var sides = AB.sides = function (e) { var p = (e.title || "").split(" – "); return [teamName(p[0] || ""), teamName(p[1] || "")]; };
function fiba(e) { return e.fiba || (((e.live || "").match(/\/u\/KKI\/(\d+)/) || [])[1]) || ""; }
function liveWindow(e) { var ms = startOf(e) - nowUTC().getTime(); return e.time && ms <= 9e5 && ms > -108e5; }
// Bein staða (handbolti: hbstatz gegnum /hb; körfubolti: FIBA gegnum /kki) aðeins fyrir leiki sem eru að hefjast eða í gangi
// Íshokkí í gangi (2027-01-02): engin bein gögn (stats.iihf.com leyfir ekki sjálfvirkan lestur) – leikur telst í gangi frá upphafi í 2,5 klst. ef engin úrslit.
// Aðeins tengill á beina stöðu IIHF (karlar 99, konur 100). Engin markatala sýnd.
// Leiknir íshokkíleikir (lokið) opna líka síðu IIHF (2027-01-02, Hermann); leikir sem eru ekki byrjaðir halda sínum tengli.
var IH_LIVE_MS = 2.5 * 3600e3, IH_URL = { Karlar: "https://stats.iihf.com/ihi/99/index.html", Konur: "https://stats.iihf.com/ihi/100/index.html" }, ihSeen = {};
function ihLive(e) { if (e.sport !== "Íshokkí" || e.res || !e.time) return false; var ms = nowUTC().getTime() - startOf(e); return ms >= 0 && ms < IH_LIVE_MS; }
AB.pollLive = function (games, cb) {
  // íshokkí: teikna aftur þegar leikur byrjar eða 2,5 klst. eru liðnar (spjaldið skiptir um stöðu án endurhleðslu)
  var ihc = false; games.forEach(function (e) { if (e.sport !== "Íshokkí") return; var k = e.start + e.time + e.title, v = ihLive(e) && !/frestað|aflýst/i.test(e.note || ""); if (k in ihSeen && ihSeen[k] !== v) ihc = true; ihSeen[k] = v; });
  if (ihc) cb();
  var need = games.filter(function (e) { return !e.res && liveWindow(e); });
  if (need.some(function (e) { return e.sport === "Handbolti"; }) && Date.now() - hbT > 25000) {
    hbT = Date.now();
    fetch(API + "/hb").then(function (r) { return r.json(); }).then(function (d) { var m = {}; ["upcoming", "finished", "live"].forEach(function (k) { (d[k] || []).forEach(function (g) { m[nk(g.home.name) + "|" + nk(g.away.name)] = { h: g.home.score, a: g.away.score, st: g.status, clock: g.clock }; }); }); HB = m; cb(); }).catch(function () {});
  }
  need.filter(function (e) { return e.sport === "Körfubolti" && fiba(e); }).forEach(function (e) {
    var id = fiba(e); if (Date.now() - (bbT[id] || 0) < 25000) return; bbT[id] = Date.now();
    fetch(API + "/kki?id=" + id).then(function (r) { return r.json(); }).then(function (d) { if (d && d.home) { BB[id] = { h: d.home.score, a: d.away.score, st: d.state, period: d.period, pt: d.periodType, clock: d.clock || "" }; cb(); } }).catch(function () {});
  });
};
var gState = AB.gState = function (e) {
  var s = sides(e), hb = e.sport === "Handbolti" ? HB[nk(s[0]) + "|" + nk(s[1])] : null, bb = e.sport === "Körfubolti" ? BB[fiba(e)] : null;
  var note = (e.note || "").toLowerCase();
  if (/frestað|aflýst/.test(note)) return { k: "post", txt: /aflýst/.test(note) ? "Aflýst" : "Frestað" };
  if (hb && (hb.st === "live" || hb.st === "halftime")) { var m = parseInt((hb.clock || "").split(":")[0], 10); return { k: "live", h: hb.h, a: hb.a, txt: hb.st === "halftime" ? "Hálfleikur" : (isNaN(m) ? "Í gangi" : (m < 30 ? "1." : "2.") + " hálfleikur · " + (m + 1) + "′") }; }
  if (bb && (bb.st === "live" || bb.st === "break")) return { k: "live", h: bb.h, a: bb.a, txt: bb.pt === "OVERTIME" ? "Framlenging " + bb.clock : bb.st === "break" ? (bb.period === 2 ? "Hálfleikur" : "Eftir " + bb.period + ". leikhluta") : bb.period + ". leikhluti · " + bb.clock };
  if (hb && hb.st === "finished") return { k: "fin", h: hb.h, a: hb.a };
  if (bb && bb.st === "finished") return { k: "fin", h: bb.h, a: bb.a };
  if (e.res) { var p = e.res.split("–"); return { k: "fin", h: (p[0] || "").trim(), a: (p[1] || "").trim() }; }
  if (ihLive(e)) return { k: "live", ih: true, txt: "Í gangi" };
  if (liveWindow(e) && startOf(e) <= nowUTC().getTime()) return { k: "next", started: true };
  return { k: "next" };
};
AB.gameRank = { live: 0, next: 1, post: 2, fin: 3 };
// Leikjaspjald: íþrótt og kyn sem merki, lið, staða, deild og völlur
AB.gameCard = function (e, opt) {
  opt = opt || {};
  var t0 = ymd(nowUTC()), g = gState(e), s = sides(e), a = el("a", "game"); a.href = (e.sport === "Íshokkí" && (g.ih || g.k === "fin") && (IH_URL[e.gender] || IH_URL.Karlar)) || e.live || e.link || "ithrottir.html"; a.target = "_blank"; a.rel = "noopener";
  var tags = el("div", "tags");
  tags.appendChild(el("span", "tag", (SPORT_ICON[e.sport] || "") + " " + e.sport));
  if (e.gender) tags.appendChild(el("span", "tag g", e.gender));
  if (gameMine(e)) tags.appendChild(el("span", "tag mine", "Mitt lið"));
  if (g.k === "live") tags.appendChild(el("span", "tag live" + (g.ih ? " ih" : ""), "Í gangi"));
  a.appendChild(tags);
  var tm = el("div", "teams"), win = g.k === "fin" ? (+g.h > +g.a ? 0 : +g.a > +g.h ? 1 : -1) : -1;
  [0, 1].forEach(function (i) {
    var row = el("div", "tm" + (win >= 0 && win !== i ? " lose" : "")); row.appendChild(crest(s[i], e.sport)); row.appendChild(el("span", "", s[i])); tm.appendChild(row);
    tm.appendChild(el("div", "sc" + (g.k === "live" && !g.ih ? " live" : ""), (g.k === "live" && !g.ih) || g.k === "fin" ? String(i ? g.a : g.h) : (i === 0 ? (e.time || "") : ""))); // íshokkí í gangi: upphafstími, engin markatala
  });
  a.appendChild(tm);
  var info = (e.note || "").split(" · ").filter(function (x) { return x && x !== "Heimaleikur" && x !== "Útileikur" && !/frestað|aflýst/i.test(x); }).slice(0, 2).join(" · ");
  var day = e.start.slice(0, 10), dl = day === t0 ? "Í dag" : (opt.withDate ? AB.dayHead(day) : "");
  var st = g.k === "live" ? el("div", "gst live" + (g.ih ? " ih" : ""), g.txt + (g.ih && info ? " · " + info : "")) : g.k === "fin" ? el("div", "gst", "Lokið" + (opt.withDate && day !== t0 ? " " + AB.dayHead(day).toLowerCase() : "") + (info ? " · " + info : ""))
    : g.k === "post" ? el("div", "gst", g.txt + " · nýr tími kemur síðar") : el("div", "gst", [dl, info].filter(Boolean).join(" · "));
  a.appendChild(st);
  if (g.ih) { a.appendChild(el("span", "livebtn", "Í beinni ›")); a.setAttribute("aria-label", s[0] + " – " + s[1] + ", í gangi. Opna beina stöðu á vef IIHF"); }
  return a;
};

// ================= Staðan (ein heil tafla í einu, valin í fellilista) =================
function standKey(g) { return g.sport + "|" + g.gender + "|" + g.comp; }
AB.standings = function (sel, box, stand) {
  function render() {
    var key = sel.value, g = stand.find(function (x) { return standKey(x) === key; });
    box.innerHTML = "";
    if (!g) { box.appendChild(el("p", "empty", "Engar stöðutöflur tiltækar.")); return; }
    var draws = g.rows.some(function (r) { return r.d > 0; }), goals = g.rows.some(function (r) { return r.g; });
    var diff = function (v) { var m = String(v || "").match(/(\d+)\s*[-–:]\s*(\d+)/); if (!m) return ""; var d = +m[1] - +m[2]; return (d > 0 ? "+" : "") + d; };
    // Dálkar: sæti, lið, leikir, unnir, (jafnt), töp, (markamunur), stig. Í mjóum kassa eru U/J/T faldir (CSS), nema enginn markamunur sé til.
    var cls = ["c-n", "c-t", "c-p", "c-w"].concat(draws ? ["c-d"] : []).concat(["c-l"]).concat(goals ? ["c-g"] : []).concat(["c-pts"]);
    var t = el("table", "st" + (goals ? "" : " nog")); t.appendChild(el("caption", "sr", g.comp));
    var th = el("tr"); ["#", "Lið", "L", "U"].concat(draws ? ["J"] : []).concat(["T"]).concat(goals ? ["+/−"] : []).concat(["Stig"]).forEach(function (h, i) { var c = el("th", cls[i], h); c.scope = "col"; th.appendChild(c); });
    var thead = el("thead"); thead.appendChild(th); t.appendChild(thead);
    var tb = el("tbody");
    g.rows.forEach(function (r) {
      var mine = isMine(teamName(r.t), g.sport, g.gender), tr = el("tr", (r.me ? "me" : "") + (mine ? " mine" : ""));
      [r.n, teamName(r.t), r.p, r.w].concat(draws ? [r.d] : []).concat([r.l]).concat(goals ? [diff(r.g)] : []).concat([r.pts]).forEach(function (v, i) {
        var td = el("td", cls[i], v); if (cls[i] === "c-t") td.title = teamName(r.t); tr.appendChild(td);
      });
      tb.appendChild(tr);
    });
    t.appendChild(tb); box.appendChild(t); box.scrollTop = 0;
  }
  sel.innerHTML = "";
  var groups = {};
  stand.slice().sort(function (a, b) { return (SPORT_ORDER.indexOf(a.sport) - SPORT_ORDER.indexOf(b.sport)) || a.gender.localeCompare(b.gender); })
    .forEach(function (g) { (groups[g.sport] = groups[g.sport] || []).push(g); });
  Object.keys(groups).forEach(function (sp) {
    var og = document.createElement("optgroup"); og.label = sp;
    groups[sp].forEach(function (g) { var o = document.createElement("option"); o.value = standKey(g); o.textContent = g.comp; og.appendChild(o); });
    sel.appendChild(og);
  });
  var saved = store("stTable"), keys = stand.map(standKey);
  var mine = stand.find(function (g) { return g.rows.some(function (r) { return isMine(teamName(r.t), g.sport, g.gender); }); });
  sel.value = saved && keys.indexOf(saved) >= 0 ? saved : mine ? standKey(mine) : (keys[0] || "");
  var tq = new URLSearchParams(location.search).get("tafla"); // aðeins til prófunar: ?tafla=3 velur 4. valkost
  if (tq && sel.options[+tq]) sel.selectedIndex = +tq;
  sel.onchange = function () { store("stTable", sel.value); render(); };
  render();
  return render;
};

// ================= Flug =================
var DAYS = ["sun", "mán", "þri", "mið", "fim", "fös", "lau"];
AB.nextDep = function (f) {
  var t = pd(ymd(nowUTC())), from = pd(f.from), until = pd(f.until), d = t < from ? from : t;
  var ex = (f.extra || []).filter(function (e) { return e >= ymd(t); }).sort()[0];
  for (var i = 0; i < 14; i++) { var x = new Date(d.getTime() + i * 864e5); if (x > until) break; if ((f.days || []).indexOf(DAYS[x.getUTCDay()]) >= 0 && (f.skip || []).indexOf(ymd(x)) < 0) return ex && pd(ex) < x ? pd(ex) : x; }
  return ex ? pd(ex) : null;
};
// Ártal fylgir dagsetningu sem er meira en ~2 mánuði (60 daga) frá deginum í dag, svo „19. okt.“ líti ekki út fyrir að vera á næstunni
AB.farYear = function (d) { var t0 = pd(ymd(nowUTC())); return Math.abs((d - t0) / 864e5) > 60 ? " " + d.getUTCFullYear() : ""; };
AB.shortDate = function (d) { return d.getUTCDate() + ". " + MONS[d.getUTCMonth()] + AB.farYear(d); };
// Allar ferðir sem eru ekki liðnar (og ekki uppseldar), raðaðar eftir næstu brottför (forsíðan sýnir 6 efstu).
// - Vikulegt flug: næsti flugdagur. Sama leið með fleiri tímabil (vetur 2026/27 og 2027/28): aðeins það sem flýgur næst.
// - Ferðaröð úr ferdir.json (t.d. Amsterdam á laugardögum, days + last): birtist eins og vikulegt flug, „Næst lau. 30. jan.“
// - Stakar ferðir: sami áfangastaður hjá sama aðila (t.d. Porto hjá Aventura) → aðeins sú næsta.
AB.flightRows = function (list) {
  var t0 = ymd(nowUTC()), rows = [], seen = {};
  list.slice().sort(function (a, b) { return (a.from || a.start || "").localeCompare(b.from || b.start || ""); }).forEach(function (f) {
    if (!f || f.soldout === true) return;
    var dest = f.short || f.to, nx;
    if (f.kind === "weekly" && f.until >= t0) {
      nx = AB.nextDep(f); if (!nx && f.from <= t0) return;
      rows.push({ f: f, kind: "weekly", next: nx, sort: nx ? ymd(nx) : f.from, key: "w|" + f.operator + "|" + dest });
    } else if (f.kind === "trip" && f.days && f.days.length && f.last && f.last >= t0) {
      nx = AB.nextDep({ from: f.start, until: f.last, days: f.days }); if (!nx) return;
      rows.push({ f: f, kind: "weekly", next: nx, sort: ymd(nx), key: "t|" + (f.agency || f.operator) + "|" + dest });
    } else if (f.kind === "trip" && f.start >= t0) {
      rows.push({ f: f, kind: "trip", next: pd(f.start), sort: f.start, key: "t|" + (f.agency || f.operator) + "|" + dest });
    }
  });
  return rows.sort(function (a, b) { return a.sort.localeCompare(b.sort); })
    .filter(function (r) { if (seen[r.key]) return false; seen[r.key] = 1; return true; });
};
// EITT fall sækir flugin fyrir forsíðuna og Flug-flipann: flug.json + flug_nytt.json + ferdir.json (trips; groups = pakkaferðir)
AB.loadFlightData = function () {
  return Promise.all([getJSON("flug.json").catch(function () { return null; }), getJSON("flug_nytt.json").catch(function () { return []; }), getJSON("ferdir.json").catch(function () { return {}; })])
    .then(function (r) { if (!r[0]) throw "flug"; var fd = r[2] || {}; return { flights: r[0].concat(r[1] || [], fd.trips || []), groups: fd.groups || [] }; });
};
AB.loadFlights = function () { return AB.loadFlightData().then(function (d) { return d.flights; }); };
})();
