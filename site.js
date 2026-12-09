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
AB.NAV = [["index", "Forsíða"], ["frettir", "Fréttir"], ["vidburdir", "Viðburðir"], ["ithrottir", "Íþróttir"], ["flug", "Flug"], ["matur", "Matur"], ["fasteignir", "Fasteignir"], ["storf", "Störf"], ["meira", "Meira"]];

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
AB.HOME = ["Þór", "KA", "KA/Þór"];
var SPORT_ORDER = AB.SPORT_ORDER = ["Handbolti", "Fótbolti", "Körfubolti", "Blak", "Íshokkí"];
var SPORT_ICON = AB.SPORT_ICON = { "Fótbolti": "⚽", "Handbolti": "🤾", "Körfubolti": "🏀", "Blak": "🏐", "Íshokkí": "🏒" };
var BASE_TEAMS = [["Þór","Handbolti","Karlar"],["KA","Handbolti","Karlar"],["KA/Þór","Handbolti","Konur"],["Þór","Fótbolti","Karlar"],["KA","Fótbolti","Karlar"],["Þór","Fótbolti","Konur"],["KA","Fótbolti","Konur"],["Þór","Körfubolti","Karlar"],["Þór","Körfubolti","Konur"],["KA","Blak","Karlar"],["KA","Blak","Konur"],["SA","Íshokkí","Karlar"],["SA","Íshokkí","Konur"]];
var myTeams = AB.myTeams = function () { try { return JSON.parse(store("myTeams") || "[]"); } catch (e) { return []; } };
var isMine = AB.isMine = function (club, sport, gender) { return myTeams().indexOf(club + "|" + sport + "|" + gender) >= 0; };
var gameMine = AB.gameMine = function (e) { return (e.teams || []).some(function (t) { return isMine(teamName(t), e.sport, e.gender); }); };

var LOGOS = {};
AB.loadLogos = function () { return getJSON("logos.json").then(function (l) { LOGOS = l || {}; }, function () {}); };
function logoFor(n) { n = teamName(n); return LOGOS[n] || LOGOS[n === "Þór" ? "Þór Ak." : n] || ""; }
var crest = AB.crest = function (n) {
  var u = logoFor(n);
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
    lt.appendChild(el("b", "", "Hjarta")); lt.appendChild(el("small", "", "AKUREYRAR"));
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
    var cols = el("div", "cols"), about = el("div");
    about.appendChild(el("h2", "", "Um vefinn"));
    about.appendChild(el("p", "", AB.NAME + " safnar fréttum, viðburðum, íþróttaleikjum og flugi á Akureyri á einn stað. Efnið kemur frá miðlunum og félögunum sjálfum og við vísum á það, en afritum það ekki."));
    cols.appendChild(about);
    var fn = el("nav"); fn.setAttribute("aria-label", "Annað");
    [["personuvernd.html", "Persónuvernd"], ["meira.html#samband", "Hafa samband"], ["meira.html#auglysa", "Auglýsa á vefnum"], ["meira.html", "Um Hjarta Akureyrar"]].forEach(function (x) { var a = el("a", "", x[1]); a.href = x[0]; fn.appendChild(a); });
    if (APP_STORE_URL) { var al = el("a", "", "Sækja appið"); al.href = APP_STORE_URL; fn.appendChild(al); }
    cols.appendChild(fn); ft.appendChild(cols); f.replaceWith(ft);
  }
  mountTeamsDialog();
  visit(opt.view || "news");
  sponsor(page);
};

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
function sponsor(page) {
  var slot = document.querySelector("#adside .ad-mrec") || document.querySelector(".side .ad-mrec");
  if (!slot) return;
  getJSON("auglysingar.json").then(function (d) {
    var dag = new Date(nowUTC()).toISOString().slice(0, 10);
    var a = ((d && d.auglysingar) || []).filter(function (x) {
      if (!x || !x.mynd || !x.tengill || (x.fra && x.fra > dag) || (x.til && dag > x.til)) return false;
      var st = x.stadur || "allt";
      return st === "allt" || st === page || (st === "forsida" && page === "index") || (Array.isArray(st) && st.indexOf(page) >= 0);
    })[0];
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

// Sama nafnlausa heimsóknatalning og áður (tilviljanakennt auðkenni í vafranum, engin IP-tala vistuð)
function visit(view) {
  var id = ""; try { id = localStorage.getItem("vid") || ""; if (!id) { id = Math.random().toString(36).slice(2) + Date.now().toString(36); localStorage.setItem("vid", id); } } catch (e) { id = "s" + Math.random().toString(36).slice(2) + Date.now().toString(36); }
  function ping() { if (document.hidden) return; try { navigator.sendBeacon(API + "/visit", JSON.stringify({ i: id, v: view })); } catch (e) {} }
  ping(); setInterval(ping, 120000); document.addEventListener("visibilitychange", function () { if (!document.hidden) ping(); });
}
// Smellur á frétt telst í „Mest lesið“ (sami teljari og appið)
document.addEventListener("click", function (e) {
  var a = e.target.closest && e.target.closest("a[data-track]"); if (!a) return;
  try { navigator.sendBeacon(API + "/click", a.href); } catch (x) {}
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
AB.newsLead = function (lead, oneSentence) {
  var a = el("a"); a.href = lead.link; a.target = "_blank"; a.rel = "noopener"; a.dataset.track = "1";
  if (lead.image) { var im = el("div", "img"), i = el("img"); i.src = lead.image; i.alt = lead.title; im.appendChild(i); a.appendChild(im); }
  a.appendChild(el("h3", "hl", lead.title));
  if (lead.summary) a.appendChild(el("p", "", oneSentence ? AB.firstSentence(lead.summary) : lead.summary));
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
// Forsíðureglan: allir viðburðir fyrsta dagsins, fyllt upp í þrjá, mest átta
AB.homeEvents = function (up) { var n = up.length ? up.filter(function (e) { return evDay(e) === evDay(up[0]); }).length : 0; return up.slice(0, Math.min(8, Math.max(n, 3))); };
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
AB.pollLive = function (games, cb) {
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
  if (liveWindow(e) && startOf(e) <= nowUTC().getTime()) return { k: "next", started: true };
  return { k: "next" };
};
AB.gameRank = { live: 0, next: 1, post: 2, fin: 3 };
// Leikjaspjald: íþrótt og kyn sem merki, lið, staða, deild og völlur
AB.gameCard = function (e, opt) {
  opt = opt || {};
  var t0 = ymd(nowUTC()), g = gState(e), s = sides(e), a = el("a", "game"); a.href = e.live || e.link || "ithrottir.html"; a.target = "_blank"; a.rel = "noopener";
  var tags = el("div", "tags");
  tags.appendChild(el("span", "tag", (SPORT_ICON[e.sport] || "") + " " + e.sport));
  if (e.gender) tags.appendChild(el("span", "tag g", e.gender));
  if (gameMine(e)) tags.appendChild(el("span", "tag mine", "Mitt lið"));
  if (g.k === "live") tags.appendChild(el("span", "tag live", "Í gangi"));
  a.appendChild(tags);
  var tm = el("div", "teams"), win = g.k === "fin" ? (+g.h > +g.a ? 0 : +g.a > +g.h ? 1 : -1) : -1;
  [0, 1].forEach(function (i) {
    var row = el("div", "tm" + (win >= 0 && win !== i ? " lose" : "")); row.appendChild(crest(s[i])); row.appendChild(el("span", "", s[i])); tm.appendChild(row);
    tm.appendChild(el("div", "sc" + (g.k === "live" ? " live" : ""), g.k === "live" || g.k === "fin" ? String(i ? g.a : g.h) : (i === 0 ? (e.time || "") : "")));
  });
  a.appendChild(tm);
  var info = (e.note || "").split(" · ").filter(function (x) { return x && x !== "Heimaleikur" && x !== "Útileikur" && !/frestað|aflýst/i.test(x); }).slice(0, 2).join(" · ");
  var day = e.start.slice(0, 10), dl = day === t0 ? "Í dag" : (opt.withDate ? AB.dayHead(day) : "");
  var st = g.k === "live" ? el("div", "gst live", g.txt) : g.k === "fin" ? el("div", "gst", "Lokið" + (opt.withDate && day !== t0 ? " " + AB.dayHead(day).toLowerCase() : "") + (info ? " · " + info : ""))
    : g.k === "post" ? el("div", "gst", g.txt + " · nýr tími kemur síðar") : el("div", "gst", [dl, info].filter(Boolean).join(" · "));
  a.appendChild(st);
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
    var t = el("table", "st"); t.appendChild(el("caption", "sr", g.comp));
    var th = el("tr"); ["#", "Lið", "L", "U"].concat(draws ? ["J"] : []).concat(["T"]).concat(goals ? ["+/−"] : []).concat(["Stig"]).forEach(function (h) { var c = el("th", "", h); c.scope = "col"; th.appendChild(c); });
    var thead = el("thead"); thead.appendChild(th); t.appendChild(thead);
    var tb = el("tbody");
    g.rows.forEach(function (r) {
      var mine = isMine(teamName(r.t), g.sport, g.gender), tr = el("tr", (r.me ? "me" : "") + (mine ? " mine" : ""));
      [r.n, teamName(r.t), r.p, r.w].concat(draws ? [r.d] : []).concat([r.l]).concat(goals ? [diff(r.g)] : []).concat([r.pts]).forEach(function (v) { tr.appendChild(el("td", "", v)); });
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
AB.shortDate = function (d) { return d.getUTCDate() + ". " + MONS[d.getUTCMonth()] + (d.getUTCFullYear() !== nowUTC().getUTCFullYear() ? " " + d.getUTCFullYear() : ""); };
// Allar skráðar ferðir sem eru ekki liðnar, raðaðar eftir næstu ferð
AB.flightRows = function (list) {
  var t0 = ymd(nowUTC()), rows = [];
  var seen = {}; // sama leið með fleiri tímabil (t.d. vetur 2026/27 og 2027/28): aðeins sú sem flýgur næst
  list.slice().sort(function (a, b) { return (a.from || "").localeCompare(b.from || ""); }).forEach(function (f) {
    if (f.kind === "weekly" && f.until >= t0) {
      var key = f.operator + "|" + (f.short || f.to); if (seen[key]) return; seen[key] = 1;
      var nx = AB.nextDep(f); rows.push({ f: f, kind: "weekly", next: nx, sort: nx ? ymd(nx) : f.from });
    }
    else if (f.kind === "trip" && f.start >= t0) rows.push({ f: f, kind: "trip", next: pd(f.start), sort: f.start });
  });
  return rows.sort(function (a, b) { return a.sort.localeCompare(b.sort); });
};
AB.loadFlights = function () { return Promise.all([getJSON("flug.json").catch(function () { return null; }), getJSON("flug_nytt.json").catch(function () { return []; })]).then(function (r) { if (!r[0]) throw "flug"; return r[0].concat(r[1] || []); }); };
})();
