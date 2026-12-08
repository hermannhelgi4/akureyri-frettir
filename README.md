# Akureyrarblaðið – gagnavél

`frettir.py` safnar fréttum, viðburðum, leikjum o.fl. og býr til `news.json`, `events.json` o.s.frv.
GitHub Actions („Uppfæra fréttir“) keyrir hana sjálfkrafa.

## Frétt sem á ALLTAF eða ALDREI að vera inni

Sían velur sjálf hvaða fréttir landsmiðla (RÚV, mbl.is, Vísir) fjalla um Akureyri. Ef hún gerir mistök
geturðu ráðið því sjálfur með tveimur skrám:

| Skrá | Hvað gerist |
|---|---|
| `alltaf.json` | Fréttin er **alltaf** sett inn, hvað sem sían segir. Ef hún er ekki lengur í RSS-veitu miðilsins er hún sótt beint af síðunni. |
| `aldrei.json` | Fréttin er **aldrei** sýnd, frá hvaða miðli sem er (líka staðbundnum). |

### Svona bætirðu við slóð

1. Opnaðu fréttina í vafra og afritaðu slóðina úr veffangastikunni.
2. Á GitHub: opnaðu `alltaf.json` (eða `aldrei.json`) og smelltu á blýantinn (**Edit**).
3. Settu slóðina innan gæsalappa í listann, með kommu á milli lína:

   ```json
   [
     "https://www.ruv.is/frettir/innlent/2026-11-25-engan-ferdamann-ad-saekja-til-tenerife-til-thess-ad-koma-hingad-nordur-493678/",
     "https://www.mbl.is/frettir/innlent/2026/12/05/ny_frett/"
   ]
   ```

   Engin komma á eftir síðustu slóðinni. Skástrik aftast skiptir ekki máli.
4. Smelltu á **Commit changes**. Breytingin gildir í næstu keyrslu (innan 10 mín.).

Til að taka slóð út: eyddu línunni (og kommunni á undan ef hún var síðust) og vistaðu.
Ef skráin verður ógild (t.d. komma vantar) er hún hunsuð og villa sést í logganum: `X  alltaf.json: ógild skrá`.

## Staða miðla (`midlar.json`)

Í hverri keyrslu er skrifað í `midlar.json` hvenær hver staðbundinn miðill birti síðast frétt og hvort straumurinn virkar.
Ef miðill hefur ekki birt frétt í meira en 3 daga sést í logganum:

```
VIÐVÖRUN Kaffið: engin ný frétt í 15 daga (síðast 2026-11-20) – STRAUMUR BILAÐUR (HTTP Error 404 ...)
VIÐVÖRUN Visit Akureyri: engin ný frétt í 82 daga (síðast 2026-09-14) – straumurinn virkar – miðillinn birtir líklega sjaldan
```

„STRAUMUR BILAÐUR“ þarf að laga (slóðin hefur oftast breyst). „birtir líklega sjaldan“ er yfirleitt í lagi.

## Matur-síðan (`matur.html`)

Listinn og opnunartímarnir eru í `matur.json`. Keyrslan **„Uppfæra mat“** (`matur.py`) uppfærir þá sjálf einu sinni á dag, kl. 05:23.
Aðeins tvær heimildir gilda fyrir opnunartíma. Ef þær stangast á gildir sú efri:

1. heimasíða staðarins (lesin sjálfvirkt),
2. Google-skráning staðarins (aðeins handvirkt, sjá „Handvirkar skráningar“ hér fyrir neðan; keyrslan les Google aldrei).

Visit Akureyri (listinn, síður staðanna og PDF-listinn), Wolt og ferðasíður eru aldrei notaðar fyrir opnunartíma.
Visit Akureyri er aðeins notað til að finna nýja staði og staði sem gætu hafa lokað.
Staður sem hefur hvoruga heimildina sýnir „Opnunartími óstaðfestur / Hringdu til að athuga“, en er samt á lukkuhjólinu.
Ef heimasíðan svarar ekki einn daginn haldast síðustu tímar hennar.
Í `matur.json` sést hvaða heimild var notuð fyrir hvern stað (`src`, `srcUrl`) og hvenær hún var lesin (`lesid`).

Staður sem hefur ekki verið staðfestur í 120 daga sýnir „Opnunartími óstaðfestur“ á vefnum.
Þú getur breytt tölunni 120 með `"ostadfest_dagar"` efst í `matur.json`.

### Handvirkar skráningar (reiturinn `"handvirkt"` í `matur.json`)

Dæmi: `"handvirkt": {"h": "Mán-Fös 9-21, Lau-Sun 10-21", "src": "google", "heimild": "Google-skráning", "dags": "2026-12-06"}`

- `src` er heimildin: `vefur` (heimasíða) eða `google`.
- Keyrslan skrifar aldrei yfir þessa tíma, nema heimasíða staðarins sýni aðra tíma.
- Tímarnir teljast staðfestir frá `dags` og verða „óstaðfestir“ eftir 120 daga. Uppfærðu þá `h` og `dags`.

### Skýrslan

`matur_skyrsla.md` sýnir þetta eftir hverja keyrslu:
- hve margir staðir eru staðfestir,
- hvað breyttist,
- hvaða staði tókst ekki að lesa,
- hvaða tillögur bíða.

Sama skýrsla sést í keyrslunni sjálfri: Actions → Uppfæra mat → nýjasta keyrslan.

### Tillögur sem bíða samþykkis (`matur_tillogur.json`)

Ekkert nýtt birtist á vefnum fyrr en þú samþykkir það. Þetta fer í tillögur:
- nýir staðir á lista Visit Akureyri,
- staðir sem gætu hafa lokað,
- stórar breytingar á opnunartíma (t.d. úr daglegu opnu í aðeins helgar),
- hátíðartímar sem fundust á heimasíðum eða í fréttum.

1. Opnaðu `matur_tillogur.json` á GitHub og smelltu á blýantinn (**Edit**).
2. Finndu tillöguna og breyttu `"svar": ""` í `"svar": "já"` (samþykkja) eða `"svar": "nei"` (hafna).
3. Smelltu á **Commit changes**. Næsta keyrsla framkvæmir svarið.

Tillaga sem er afgreidd (já eða nei) kemur ekki aftur.
Ef nýr staður fær lýsingu á ensku skaltu þýða hana í `"drog"` → `"d"` áður en þú svarar já.

### Sérstakir opnunartímar (`matur_sersok.json`)

Á hátíðisdögum (jól, áramót, páskar, 17. júní o.fl.) birtist borði efst á síðunni.
Staðir sem hafa ekki skráða tíma fyrir daginn sýna þá „Óvíst í dag“.
Svona skráirðu tíma fyrir ákveðinn dag:

```json
{
  "2026-12-24": {"bautinn": "11:30-14", "greifinn": "lokað"},
  "2026-12-31": {"rub23": "17-22"}
}
```

- Auðkenni staða (`id`) eru í `matur.json`.
- Tvö tímabil sama dag eru skrifuð `"11:30-14&17-21"`.
- Lína sem byrjar á `_` er hunsuð.
- Vika fyrir jól, áramót og páska segir skýrslan hve marga staði vantar hátíðartíma.

## Fasteignir-síðan (`fasteignir.html`)

Eignir til sölu á Akureyri (póstnúmer 600–607) úr söluskrám **Byggðar**, **Kasa**, **FS fasteigna**, **Eignavers** og **Kaupa** (áður Hvammur). Ekkert annað er notað (ekki Vísir eða mbl.is).
Keyrslan **„Uppfæra fasteignir“** (`fasteignir.py`) uppfærir `fasteignir.json` tvisvar á dag, kl. 06:41 og 16:41.

- Sama eign hjá fleiri en einni sölu birtist einu sinni, með merki fyrir hverja sölu.
- Eign sem er horfin úr söluskránni dettur út (seld eða tekin úr sölu).
- Ef einn vefur bilar, eða skilar færri en helmingi eigna miðað við síðast, haldast fyrri eignir hans og villa birtist í keyrslunni
  (Actions → Uppfæra fasteignir → nýjasta keyrslan). Ef allir vefir bila er skráin ekki uppfærð.
- Myndirnar eru ekki afritaðar. Vefurinn sýnir þær beint af vef fasteignasölunnar.

**Slökkva á myndum:** opnaðu `fasteignir.html` og breyttu `var SHOW_IMAGES = true;` í `var SHOW_IMAGES = false;`.
Þá sést grár rammi með húsatákni í stað myndar.

## Störf-síðan (`storf.html`)

Laus störf á Akureyri (póstnúmer 600–607) af **Alfreð** (alfred.is). Keyrslan **„Uppfæra störf“** (`storf.py`) uppfærir `storf.json` tvisvar á dag, kl. 06:53 og 16:53.

- robots.txt hjá Alfreð bannar síun í slóð (t.d. `?zips=`) og `/api/`, svo keyrslan notar aðeins lista Alfreðs yfir öll störf
  (`sitemap-jobs.xml`) og síðu hvers starfs. Aðeins ný eða breytt störf eru skoðuð.
- Störf sem hverfa af lista Alfreðs, eða þar sem umsóknarfresturinn er liðinn, detta út. „Almennar umsóknir“ eru ekki sýndar.
- Störf sem hafa enga staðsetningu hjá Alfreð sjást ekki (ekki er hægt að vita hvort þau eru á Akureyri).
- Ef listinn næst ekki er ekkert uppfært.

**Slökkva á merkjum fyrirtækja:** opnaðu `storf.html` og breyttu `var SHOW_LOGOS = true;` í `var SHOW_LOGOS = false;`.
