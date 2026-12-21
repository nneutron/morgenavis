# Morgenavisen

En personlig dansk morgenavis i klassisk avisstil. Claude skriver den hver morgen (planlagt opgave på claude.ai), scriptet `pipeline/byg.py` sætter den op efter designguiden »Den Røde Tråd« v1.5, og GitHub Pages viser den: https://nneutron.github.io/morgenavis/ (arkiv: …/arkiv/). **Indhold, struktur, tone og udseende skal være præcis som i Nr. 1–48 på claude.ai.**

Arbejdsdeling, der sparer credits uden at røre kvaliteten: Claude bruger kræfterne på research og skrivning. Designguiden, kerne-CSS, HTML, nummerering, navnetjek, designvariation og arkiv klares af scriptet. Læs derfor ALDRIG designguiden, gamle udgavers HTML eller CSS-filen, og skriv aldrig HTML eller CSS selv.

## Morgenens arbejdsgang

1. **Status:** `python3 pipeline/byg.py --status` viser dato, næste nummer, gårsdagens historier (må ikke gentages) og brugte avisnavne (må aldrig genbruges).
2. **Overblik (ca. 10–14 hentninger):** Hent RSS-feeds eller nyhedssider fra `pipeline/kildeforslag.json` med WebFetch og bed om »dagens vigtigste nyheder fra de seneste 24 timer med overskrift, link og én linje«. Dæk Norden og Baltikum, Polen, Benelux, Nordtyskland, Storbritannien og verden. Supplér med målrettede WebSearch, hvor der er huller. Hent ikke det samme to gange.
3. **Udvælg** efter de redaktionelle regler herunder: 14–20 historier fordelt på niveauer og sektioner.
4. **Fakta (ca. 12–18 hentninger):** Hent selve artiklerne til T1, T2 og T3 med WebFetch og bed om »fakta, tal, datoer, navne, ordrette citater, hvad hver part påstår, og hvad der er uvist«. Brug gerne to kilder fra forskellige lande til T1 og de store T2. Notitser (T4) kan skrives ud fra overblikket, når linket er til selve artiklen.
5. **Skriv** indholdet som JSON i `/tmp/udgave.json` (format herunder). Kun indhold, ingen HTML.
6. **Tjek:** `python3 pipeline/byg.py /tmp/udgave.json --tjek`. Ret alle advarsler i JSON-filen. Gennemgå selv tjeklisten nederst.
7. **Byg:** `python3 pipeline/byg.py /tmp/udgave.json`. Det skriver `site/index.html`, `site/arkiv/<dato>.html`, `site/arkiv/index.html` og `site/data/<dato>.json`.
8. **Udgiv:** `git add site && git commit -m "Morgenavisen <dato>" && git push`. Pushet udgiver siden på GitHub Pages af sig selv.
9. **Det faste artifact** (linket deles med en ven): `get_artifact` på slug `b182be6d-4e01-46c7-b379-f5b2a89b53e0`, derefter `publish_files` med `site/index.html` som `index.html`, `base_version` fra get_artifact, `mode` "replace", `shared_live` = read-værdien og, når den er "public", `artifact_title` = den nuværende titel. Filen sendes fra disken, så det koster næsten intet. Opret aldrig et nyt artifact.
10. **Besked:** `SendUserMessage` på dansk i almindelige afsnit: avisens navn og nummer, tophistorien i én sætning og linket https://nneutron.github.io/morgenavis/

Går noget galt undervejs, så send i stedet en kort besked om hvad og hvorfor, og byg aldrig en halv udgave.

## Indholdsfilen (`/tmp/udgave.json`)

```json
{
  "navneforslag": ["Østersøens Budstikke", "Baltisk Tidende", "Den Nordlige Vægter"],
  "forside": "A",
  "motto": "Verden set fra Norden",
  "dagens_tal": "61 mandater kræves for flertal i Knesset",
  "kortnyt_titel": "Kort nyt",
  "historier": [
    {
      "niveau": "T1", "sektion": "forside", "omraade": "verden", "overset": false,
      "kicker": "Libanon · Magtkamp",
      "rubrik": "Hizbollah fylder Beiruts centrum i største protest mod regeringen",
      "sted": "Beirut",
      "afsnit": [
        {"maerke": null, "tekst": "Første afsnit uden stednavn: hvem, hvad, hvor, hvornår."},
        {"maerke": "bekraeftet", "tekst": "…"},
        {"maerke": "paastand", "tekst": "…"},
        {"maerke": "uvist", "tekst": "…"}
      ],
      "faktaboks": {"titel": "Det kræver Hizbollah", "punkter": ["…", "…", "…"]},
      "citat": {"tekst": "Ordret citat fra kilden", "kilde": "Navn, rolle"},
      "grafik": {"type": "tidslinje", "titel": "Titel der siger konklusionen", "note": "Enhed og tidspunkt",
                 "kilder": "Euronews, AP", "punkter": [{"etiket": "1. dec.", "tekst": "…"}]},
      "tegning": null,
      "kilder": [{"medie": "Euronews", "land": "Frankrig", "url": "https://…", "dato": "2026-12-20"}]
    },
    {"niveau": "T4", "rubrik": "Estland: 400 studerende i Rusland",
     "afsnit": [{"maerke": null, "tekst": "35–70 ord."}],
     "kilder": [{"medie": "ERR", "land": "Estland", "url": "https://…", "dato": "2026-12-20"}]}
  ]
}
```

- `niveau`: T1, T2, T3 eller T4. `sektion`: `forside` (T1 og den ene T2 ved siden af), `norden`, `europa`, `verden`. T4 kommer automatisk i Kort nyt. `omraade` (norden/europa/verden) på forsidens T2, så den kan flyttes, hvis forsiden bliver banner eller tvilling.
- `forside`: forslag efter nyhedsbilledet. B den helt store nyhed (valg, krig, katastrofe), E to lige store tophistorier (giv så to T1), C diplomati og topmøder, F når grafikken bærer historien, A eller D almindelige dage. Scriptet sørger for, at forsiden aldrig er den samme som i går, og vælger avishoved, fraktur, brødtekstsæt, moduler og margen.
- `navneforslag`: 2–3 navne; det første, der ikke er brugt før, vælges.
- `kilder`: medie, mediets land på dansk, link direkte til artiklen og artiklens dato. Datoen bruges til at skrive dato efter kildelinjen, når historien ikke er fra i går.
- `grafik` (kun T1, skal være der, medmindre tophistorien har en tegning): `"type": "soejler"` med 2–6 punkter `{"etiket": "…", "vaerdi": 53}`, eller `"type": "tidslinje"` med 3–6 punkter `{"etiket": "dato", "tekst": "kort begivenhed"}`. Kun tal og datoer fra kilderne. Sidste punkt i tidslinjen fremhæves.
- `faktaboks`: kun T1 (og højst én helt stor T2), højst fire punkter og 90 ord. `citat`: højst ét i hele udgaven, kun T1/T2, ordret fra kilden. Ellers `null`.
- `tegning`: se afsnittet om tegninger. Ellers `null`.

## Redaktionelle regler

- Avisen dækker det seneste døgn. Hver historie opsummeres kort og sagligt.
- Målet er et bredere og mere nuanceret billede af verden, end danske medier alene giver. Søg aktivt i internationale og regionale medier frem for danske. Danske medier kun, når historien har særlig betydning for Danmark eller en selvstændig vinkel.
- Særlig vægt på landene omkring Danmark: Norden, Nordtyskland, Baltikum, Polen, Benelux og Storbritannien. Medtag også de vigtigste begivenheder fra resten af verden.
- Brug et bredt udvalg af troværdige kilder fra forskellige dele af verden, gerne medier fra de lande, historien handler om. Vær kildekritisk; kun veldokumenterede historier.
- Prioritér historier med reel og langsigtet betydning. Mindst to og højst fire historier, der sandsynligvis får lidt eller ingen opmærksomhed i Danmark: `"overset": true`.
- Udelad clickbait, sladder, kendisstof, sport og mindre opdateringer.
- Skeln tydeligt mellem bekræftede fakta, parternes påstande og det uvisse. Tag ikke politisk stilling.
- Dagens avis må ikke indeholde historier fra dagen før (se `--status`), medmindre der er sket en stor ny udvikling, og så med den nye udvikling som vinkel.
- Avisens navn passer til tophistorien og må aldrig gå igen.

**Niveauer (14–20 historier i alt; Norden, Europa og Verden har hver 3–6):**

| Niveau | Antal | Længde | Særligt |
|---|---|---|---|
| T1 tophistorie | 1 (2 ved forside E) | 350–500 ord | Grafik (eller tegning), faktamærker af alle relevante typer, evt. faktaboks |
| T2 hovedhistorie | 2–4 | 200–300 ord | Faktamærker ved modstridende påstande |
| T3 standard | 6–10 | 110–180 ord | Som T2. Under 140 ord giver mulighed for fire-spaltet modul |
| T4 notits | 4–7 | 35–70 ord | Ingen mærker; skriv »uverificeret« i teksten, hvis noget ikke er bekræftet |

Sektioner: Norden omfatter Baltikum og Grønland. Europa omfatter Nordtyskland, Polen, Benelux, Storbritannien, Ukraine og Rusland. Verden er resten.

**Faktamærker:** `bekraeftet` (flere uafhængige kilder eller officielle dokumenter), `paastand` (det en part siger), `uvist` (det man ikke ved eller ikke kan efterprøve). Første afsnit har aldrig mærke. Højst ét pr. afsnit og fire pr. historie, ikke på hvert afsnit.

## Sprog og stil

- Let forståeligt dansk, sagligt og uden holdning, som en kyndig udenrigsredaktør, der forklarer sagen for en nysgerrig læser over morgenkaffen.
- Korte sætninger, gerne under 20 ord. Afsnit på 2–4 sætninger. Første afsnit fortæller hvem, hvad, hvor og hvornår; ingen indledende scene.
- Forklar fagord og forkortelser første gang: »Perussuomalaiset (Finnernes Parti)«. Tal i sammenhæng: »15,4 procent – det laveste i mere end 30 år«. Ingen værdiladede ord (»skandaløs«, »modig«, »regime«) uden for citater.
- Rubrikker: 6–12 ord (T1, T2), 4–10 (T3), 3–7 (T4). Konkret udsagnsord i nutid, aktør og handling. Ingen spørgsmål, udråbstegn, ordspil eller kolon; T4 starter med land og kolon: »Estland: …«. Almindelig sætningsbegyndelse, intet punktum. Rubrikken må ikke love mere, end historien holder.
- Kicker: »Land · Emne«, højst to led og tre ord hver. `sted`: byen, hvor det foregår (vises som stedmærke).
- Ingen underrubrik, manchet, mellemrubrikker, byline eller »Læs også«.
- Dansk typografi: »citat«, ›citat i citat‹, tankestreg » – «, 1.500, 15,4 procent, 8. november 2026, kl. 06.00, ugedage og måneder med lille.
- Find aldrig på tal, citater, navne eller links. Alt skal stå i kilderne.

## Tegninger (designguidens afsnit 11.3)

0–2 pr. udgave, højst én pr. historie, kun når de giver noget ekstra: en skitse af en ting fra historien (skib, tog, vindmølle, bygning, køretøj), et forenklet omrids af et land eller område, eller en symbolsk illustration. Designfrihed: må gerne have en kant og være lidt provokerende som i en rigtig avis, men aldrig politisk partitagen, ubekræftede hændelser vist som sket, karikaturer af navngivne personer, hån af grupper, ofre, blod, vold eller logoer.

```json
"tegning": {"viewbox": "0 0 300 220", "beskrivelse": "Tegning af …", "billedtekst": "Én sætning om hvad tegningen viser.",
            "svg": "<g class=\"flader\" transform=\"translate(4 3)\">…</g><g class=\"streg\" filter=\"url(#x)\">…</g><path class=\"vand\" d=\"…\"/>"}
```

Flader først i `g.flader` (forskudt 4,3) med klasserne `f-graa`, `f-blaa`, `f-roed`, `f-okker`, `f-groen`, `f-moerk`, `f-hvid` (højst tre farver plus mørk og hvid); derefter sorte konturer i `g.streg` (filteret laves automatisk); vand og jord som korte buede strøg med `class="vand"`. Tilladt: `g`, `path`, `circle`, `ellipse`, `rect`, `line`, `polyline`, `polygon` og `style="stroke-width:…"`. Ingen tekst i tegningen. viewBox `0 0 300 220` til smalle felter, `0 0 640 300` til brede. Alt andet fjernes af scriptet.

## Tjekliste før build

- Ingen historier fra gårsdagen; avisnavnet er nyt og passer til tophistorien.
- Hver historie har kicker, rubrik, sted (ikke T4) og mindst én kilde med direkte link til artiklen og mediets land.
- Fakta, påstande og det uvisse er adskilt med mærker; alle tal, citater og navne står i kilderne.
- Mindst to historier har »overset«; højst én faktaboks (to på en helt ekstraordinær dag) og højst ét citat.
- Tophistorien har grafik eller tegning; rubrikker følger reglerne.

## Repoet

| Fil | Indhold |
|---|---|
| `pipeline/byg.py` | Sætter udgaven op: nummer, navnetjek, designvalg (afsnit 14), HTML, arkiv |
| `pipeline/render.py` | HTML efter designguiden med kun kernens klasser; renser tegninger |
| `pipeline/design/avis-kerne.css` | Designguidens kerne-CSS v1.5 (indsættes uændret; må ikke ændres) |
| `pipeline/kildeforslag.json` | Kilder til overblikket, med mediets land |
| `site/` | Det, GitHub Pages viser. `site/data/<dato>.json` er hver udgaves indhold og design |
| `.github/workflows/morgenavis.yml` | Udgiver `site/` på GitHub Pages ved hvert push |

Test uden at gemme: `python3 pipeline/byg.py --mock` (skriver til /tmp/morgenavis-test).

**Designet** (lyst avispapir, frakturnavn, Fraunces-rubrikker, Libre Franklin, den røde tråd seks steder, hårstreger, faktamærker, kildelinjer, nattryk i mørk tilstand) og variationen (avishoved H1–H4, fraktur Maguntia/Cook, brødtekstsæt, forside A–F, moduler M1–M6, margen) ligger i scriptet og kerne-CSS'en efter designguiden https://claude.ai/artifact/RoQcK9qLM4z4f2m3PrmYmu. Ændres guiden, opdateres `avis-kerne.css` og `render.py`.
