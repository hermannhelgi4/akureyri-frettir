# Akureyri í fréttum – gagnavél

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
