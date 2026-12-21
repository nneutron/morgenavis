# Morgenavisen

En personlig dansk morgenavis, der laves automatisk hver morgen kl. 6 dansk tid af GitHub Actions og vises på GitHub Pages. Den afløser den udgave, Claude lavede hver morgen på claude.ai (Nr. 1–48, oktober–december 2026). **Indhold, struktur, tone og udseende skal være præcis som før.** Denne fil samler alle regler, så intet går tabt.

## Sådan virker det

| Del | Fil | Hvad den gør |
|---|---|---|
| Kilder | `pipeline/kilder.json` | RSS-feeds fra troværdige medier i mange lande, med mediets land |
| Redaktion | `pipeline/prompts/redaktion.md` | Gemini vælger, samler og rangerer dagens historier ud fra feeds |
| Skrivning | `pipeline/prompts/skrivning.md` | Gemini skriver historierne ud fra kilderne (RSS + hentet artikeltekst) |
| Design | `pipeline/design/avis-kerne.css` | Designguidens kerne-CSS v1.5, indsættes uændret i hver udgave |
| Opsætning | `pipeline/render.py` | Bygger HTML efter designguiden med kun kernens klasser |
| Styring | `pipeline/run.py` | Henter feeds, kalder Gemini, vælger dagens design, gemmer filerne |
| Kørsel | `.github/workflows/morgenavis.yml` | Kører kl. 6 dansk tid og udgiver `site/` på GitHub Pages |

Output: `site/index.html` (dagens avis), `site/arkiv/<dato>.html` (alle udgaver), `site/arkiv/index.html` (arkivliste) og `site/data/<dato>.json` (udgavens indhold og designvalg, bruges til nummerering og til at undgå gentagelser). `site/data/navne.json` er tidligere avisnavne fra claude.ai-tiden.

Links kommer altid fra RSS-feedsene, aldrig fra modellen, så alle kildelinks peger på rigtige artikler.

Kør lokalt: `pip install -r pipeline/requirements.txt`, derefter `python pipeline/run.py --mock` (test uden nøgler) eller `GEMINI_API_KEY=… python pipeline/run.py --force`.

Nøgler: `GEMINI_API_KEY` ligger som GitHub secret. Modellen kan skiftes med repo-variablen `GEMINI_MODEL` (standard `gemini-3.1-flash-lite`, med `gemini-2.5-flash` som reserve). Ingen nøgler i koden.

## Redaktionelle regler (fra projektinstruktionerne)

- Avisen findes én gang om dagen og dækker det seneste døgn. Hver historie opsummeres kort og sagligt.
- Målet er et bredere og mere nuanceret billede af verden, end danske medier alene giver. Søg aktivt i internationale og regionale medier frem for danske. Danske medier kun, når historien har særlig betydning for Danmark eller en selvstændig vinkel.
- Særlig vægt på landene omkring Danmark: Norden, Nordtyskland, Baltikum, Polen, Benelux og Storbritannien. Medtag også de vigtigste begivenheder fra resten af verden.
- Brug et bredt udvalg af troværdige kilder fra forskellige dele af verden, gerne medier fra de lande, historien handler om. Vær kildekritisk.
- Prioritér historier med reel og langsigtet betydning. Medtag mindst to (højst fire), som sandsynligvis får lidt eller ingen opmærksomhed i Danmark, markeret »Overset i Danmark«.
- Udelad clickbait, sladder, kendisstof, sportsresultater og mindre opdateringer.
- Skeln tydeligt mellem bekræftede fakta, påstande fra parterne og det, der endnu er uvist. Tag ikke politisk stilling.
- Angiv kilderne ved hver historie med link.
- Dagens avis må ikke indeholde historier fra dagen forinden.
- Avisens navn skal passe til tophistorierne, og et navn må aldrig gå igen.
- Undgå underrubrikker og manchet. Faktaboks kun på de helt store historier. God luft i spalterne. Let forståeligt sprog. Let at læse på både telefon og computer.

## Kilder

Se `pipeline/kilder.json`. Norden og Baltikum: Yle, ERR, LSM, LRT, NewsinEnglish.no, The Local (Sverige, Norge), Radio Sweden, RÚV, High North News, The Barents Observer, KNR. Europa: Notes from Poland, NL Times, DutchNews, The Brussels Times, The Local Tyskland, Tagesschau, NDR, DW, BBC, The Guardian, Euronews, France 24, Politico Europe, Kyiv Independent, Meduza, Balkan Insight. Verden: Al Jazeera, BBC World, AP via PBS, NPR, CBC, Arab News, The Times of Israel, The Hindu, South China Morning Post, The Japan Times, ABC News (Australien), AllAfrica, MercoPress. Danmark (kun ved særlig betydning): DR. Et feed, der fejler, springes over og står i loggen; ret eller udskift det i `kilder.json`.

## Opbygning og niveauer

Rækkefølge: forside (sektion A) → Norden (B, inkl. Baltikum og Grønland) → Europa (C, inkl. Nordtyskland, Polen, Benelux, Storbritannien) → Verden (D) → kolofon. En sektion uden historier udelades. 14–20 historier i alt, 3–6 pr. sektion.

| Niveau | Antal | Rubrik | Længde | Billede | Faktamærker | Faktaboks |
|---|---|---|---|---|---|---|
| T1 tophistorie | 1 (forside E: 2) | `rubrik--t1` / `--banner` | 350–500 ord | Skal have grafik (eller tegning) | Alle tre typer, når relevant | Må (én) |
| T2 hovedhistorie | 2–4 | `rubrik--t2` | 200–300 ord | Hvis egnet: grafik eller tegning | Når relevant | Kun ved helt store historier |
| T3 standard | 6–10 | `rubrik--t3` | 110–180 ord | Lille tegning ok | Når relevant | Må ikke |
| T4 notits (Kort nyt) | 4–8 | `rubrik--t4` | 35–70 ord | Aldrig | Skriv »uverificeret« i teksten | Må ikke |

En historie består altid af: kicker (»LAND · EMNE«, evt. »Overset i Danmark«), rubrik, evt. grafik/tegning, brødtekst der starter med stedmærke (»TALLINN – …«), og kildelinje (»KILDER Yle (Finland) · ERR (Estland)«, »Kilde« ved én kilde, dato efter sidste kilde hvis historien ikke er fra i går). Ingen underrubrik, manchet, mellemrubrikker, byline eller »Læs også«.

Faktamærker sættes først i et afsnit: ● Bekræftet (`maerke--bekraeftet`), ◐ Parternes udlægning (`maerke--paastand`), ○ Uvist (`maerke--uvist`). Første afsnit har aldrig et mærke. Højst ét pr. afsnit og fire pr. historie. Citat (`blockquote.citat`) højst ét pr. udgave, kun i T1/T2.

## Sprog

Let forståeligt dansk, sagligt, uden holdning – som en kyndig udenrigsredaktør, der forklarer sagen over morgenkaffen. Korte sætninger (gerne under 20 ord), afsnit på 2–4 sætninger. Første afsnit: hvem, hvad, hvor, hvornår. Forklar fagord første gang. Tal i sammenhæng. Ingen værdiladede ord. Rubrikker: konkret udsagnsord i nutid, aktør og handling, ingen spørgsmål, udråbstegn, ordspil eller kolon (undtagen notitser: »Estland: …«), almindelig sætningsbegyndelse. Dansk typografi: »citat«, ›citat i citat‹, tankestreg » – «, 1.500, 15,4 procent, 8. november 2026, kl. 06.00.

## Design: designguiden »Den Røde Tråd« v1.5

Den fulde guide: https://claude.ai/artifact/RoQcK9qLM4z4f2m3PrmYmu. Kerne-CSS'en ligger i `pipeline/design/avis-kerne.css` og må ikke ændres; variation sker kun gennem de godkendte valg.

**Fast DNA (altid ens):** lyst varmt avispapir og sort tryksværte, nattryk automatisk i mørk tilstand; avishoved med navn → datolinje (tynd og tyk streg) → den røde tråd; Fraunces (»Trådens rubrik«, vægt 700, SOFT 50, WONK 0) til alle rubrikker, sektionsnavne, citater, motto og datoboks; Libre Franklin til al metadata; 12-kolonners gitter med hårstreger og god luft; kicker, stedmærke, faktamærker og kildelinje; sektionshovedet; kolofonen med kilder og lande.

**Den røde tråd** (`--traad`) kun seks steder: under datolinjen, foran sektionsnavnet, øverst i faktaboksen, slutmærket efter tophistorien, »Overset i Danmark« og kolofonen. Blå kun i kildelinjen. `--graf-*` kun i grafik, `--tegn-*` kun i tegninger.

**Frie valg (varieres hver dag, mindst tre af fem skiftes, forsiden altid ny):**
1. Avishoved: H1 med ører (`hoved--oerer`: motto + »Dagens tal« eller »I dag«), H2 rent (`hoved--rent`, motto under navnet), H3 venstrestillet med datoboks (`hoved--venstre`), H4 kompakt (`hoved--kompakt`, godt med banner B). Navne over 18 tegn: ikke H1.
2. Frakturskrift til navnet: kun `fraktur-maguntia` eller `fraktur-cook` (Pirata One, Grenze Gotisch og Texturina må ikke bruges).
3. Brødtekstsæt: `saet-redaktion` (Source Serif 4), `saet-caslon` (Newsreader), `saet-arkiv` (Libre Baskerville, alvorlige dage), `saet-soendag` (EB Garamond, weekend).
4. Forside: A klassisk, B banner (den helt store dag), C midterakse (diplomati), D spejlet, E tvilling (to lige store historier), F bredformat (stor grafik). HTML-rækkefølge altid top → top2 → side → rail. B og E: Kort nyt som vandret bånd med præcis fire notitser; F: Kort nyt i to spalter.
5. Sektionsmoduler: M1 8+4, M2 4+4+4, M3 6+6, M4 6+6 stablet, M5 3+3+3+3 (kun korte T3), M6 12 bred med tre spalter (højst én gang). To sektioner i træk starter aldrig med samme modul. Plus evt. `margen-lige`.

Hver udgave har en `DESIGNLOG`-kommentar øverst og titlen »Navn – Nr. X – ugedag d. måned åååå«. Avisens navn: 1–3 ord, højst 22 tegn, formlerne »Sted + avisord«, »Emne + avisord« eller »Den/Det + tillægsord + avisord«; avisord: Tidende, Dagblad, Posten, Budstikken, Kureren, Telegrafen, Herolden, Vægteren, Morgenblad, Avis, Journal. Ingen ordspil, intet der tager stilling.

**Billeder:** avisen bruger ikke fotos (som på claude.ai). Tophistorien får en egen SVG-grafik i NYT-stil (søjler eller tidslinje, tal direkte på grafen, titel der siger konklusionen, note og kredit »Grafik: Avisen · Kilder: …«).

**Tegninger (afsnit 11.3):** 0–2 pr. udgave, højst én pr. historie, kun når de giver noget ekstra: skitse af en ting fra historien, omrids af et land eller område, eller en symbolsk illustration. Tusch og flade farver: flader i `<g class="flader" transform="translate(4 3)">` med `f-graa/f-blaa/f-roed/f-okker/f-groen/f-moerk/f-hvid`, konturer i `<g class="streg">` med det rystede skitsefilter, vand som `class="vand"`. Designfrihed, gerne med en kant og lidt provokerende som i en rigtig avis, men aldrig politisk partitagen, ubekræftede hændelser vist som sket, karikaturer af navngivne personer, ofre, blod eller logoer. Kredit »Tegning: Avisen«. Modellens SVG renses i `render.py`, så kun sikre former og klasser kommer med.

## Når noget skal ændres

- Indhold og tone: ret `pipeline/prompts/*.md` og reglerne her.
- Kilder: ret `pipeline/kilder.json`.
- Udseende: kun via designguiden. Ændres guiden, opdateres `avis-kerne.css` og `render.py` tilsvarende, og denne fil.
- Ny udgave med det samme: Actions → Morgenavisen → Run workflow (sæt flueben i »force« for at erstatte dagens).
