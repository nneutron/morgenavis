# Morgenavisen

En personlig dansk morgenavis i klassisk avisstil på https://nneutron.github.io/morgenavis/ (arkiv: …/arkiv/). Claude skriver indholdet hver morgen; `pipeline/byg.py` sætter det op efter designguiden »Den Røde Tråd« v1.5 og udgiver det. **Indhold, struktur, tone og udseende skal være præcis som i Nr. 1–48 på claude.ai.**

Arbejdsdelingen sparer credits uden at røre kvaliteten: Claude bruger kræfterne på at udvælge og skrive. Nyheder og artikeltekster er hentet på forhånd (GitHub Actions, grenen `nyheder`), og alt om design, HTML, nummer, navnetjek, arkiv og udgivelse klarer scriptet. Læs derfor aldrig designguiden, projektets dokumenter, det gamle artifact, CSS eller HTML, og skriv aldrig HTML eller CSS selv.

## Morgenens arbejdsgang

Få ture: saml uafhængige kald i samme tur. Planlæg kun udvalget i tankerne (id'er, niveau, sektion, vinkel), og skriv selve teksterne direkte i filen, ikke først som udkast i tankerne.

1. **Nyheder:** Morgenopgaven har klonet repoet til `/home/claude/morgenavis` og grenen `nyheder` til `/tmp/nyheder` (ellers: `git clone -q --depth 1 -b nyheder https://github.com/nneutron/morgenavis /tmp/nyheder`). Læs oversigten `/tmp/nyheder/nyheder.md` med Read; lange udskrifter fra Bash bliver afkortet, så brug aldrig `cat` til den. Oversigten viser næste nummer, gårsdagens historier (må ikke gentages), de seneste avisnavne og alle nyheder fra det seneste døgn med id (`n12`); ✓ betyder fuld artikeltekst. Første linje skal have dagens dato (se »Hvis noget går galt«).
2. **Udvælg** 14–20 historier efter reglerne herunder. Foretræk ✓. Giv T1 og de store T2 kilder fra mindst to lande, når det kan lade sig gøre.
3. **Læs kilderne samlet:** `cd /home/claude/morgenavis && python3 pipeline/laes.py n12:5000 n40:5000 n7:3000 n31 n77:900 …` (T1 5000 tegn pr. kilde, T2 3000, T3 standard 2000, T4 900) samler alle valgte tekster i `/tmp/kilder-1.txt` (ved meget stof også `-2`). Læs filerne med Read i næste tur. Højst én runde mere, hvis en kilde viser sig at være tynd. Mangler en vigtig historie en god kilde, må du bruge højst tre WebSearch/WebFetch i alt og angive kilden med en `kilde:`-linje.
4. **Skriv** hele udgaven i `/tmp/udgave.md` med Write i ét hug (formatet herunder).
5. **Udgiv:** `python3 pipeline/byg.py /tmp/udgave.md --udgiv`. Det tjekker, bygger, committer og pusher; siden opdateres af sig selv. `FEJL` og `ADVARSEL` stopper udgivelsen: ret dem alle med Edit og kør igen. Er en advarsel bevidst (fx kun 13 gode historier en stille dag), så tilføj `--trods-advarsler`. `NOTE` er rettelser, scriptet selv har lavet.
6. **Besked:** `SendUserMessage` på dansk i almindelige afsnit uden punktopstilling: avisens navn og nummer, tophistorien i én sætning og linket https://nneutron.github.io/morgenavis/

Du behøver ikke åbne siden bagefter; byg.py har tjekket udgaven.

**Hvis noget går galt:** Er oversigten fra i går, men hentet efter kl. 18, så brug den, søg kun efter nattens største nyheder (højst tre WebSearch), og se gårsdagens historier med `python3 pipeline/byg.py --status`; kør til sidst med `--trods-advarsler`, hvis den eneste advarsel er oversigtens dato. Mangler oversigten eller er den ældre, så find nyhederne med så få WebSearch/WebFetch som muligt og brug `kilde:`-linjer. Kan udgaven ikke udgives, så send en kort besked om hvad og hvorfor. Udgiv aldrig en halv udgave.

## Formatet (`/tmp/udgave.md`)

```
navne: Østersøens Budstikke | Baltisk Tidende | Den Nordlige Vægter
forside: C
dagens tal: 61 mandater kræves for flertal i Knesset

=== T1 verden
kicker: Libanon · Magtkamp
rubrik: Hizbollah fylder Beiruts centrum i største protest mod regeringen
sted: Beirut
kilder: n12 n40
faktaboks: Det kræver Hizbollah
- At de anholdte i sprængstofsagen løslades
- At regeringen omgør forbuddet fra marts
grafik: tidslinje | Fra forbud til gadekamp: sådan er striden vokset | Vigtige skridt i 2026 | Euronews, AP
- Marts | Regeringen forbyder Hizbollahs militære aktiviteter
- 1. dec. | Sprængstofsagen sendes til Retsrådet
- 20. dec. | Største demonstration – skud efter mødet

Titusinder af Hizbollahs tilhængere samledes søndag i Beiruts centrum …

[bekræftet] Hæren siger, at gerningsmanden er anholdt …

[påstand] Hizbollahs leder, Naim Qassem, kalder sendingen …

[uvist] Det er ikke klart, om skyderiet havde forbindelse til demonstrationen …

=== T2 forside europa overset
kicker: Litauen · Energi
…

=== T4
rubrik: Estland: 400 studerende i Rusland
kilder: n77

Notitsen i ét afsnit på 35–70 ord.
```

- **Hovedet** (før første `===`): `navne:` 2–3 forslag; det første, der ikke er brugt før, vælges. `forside:` B den helt store nyhed (krig, valg, katastrofe; skriv så præcis fire notitser), C diplomati og topmøder, F når grafikken bærer historien, A eller D almindelige dage; to T1 giver tvillingforsiden E (også præcis fire notitser). Valgfrit: `sæt: arkiv` på alvorlige dage, `dagens tal:` et tal fra dagens historier til avishovedet, `kort nyt: I korte træk` eller `Også i dag`, `motto:` (standard »Verden set fra Norden«). Scriptet sørger for, at forsiden aldrig er som i går, og vælger avishoved, fraktur, brødtekstsæt, moduler og margen.
- **`=== NIVEAU SEKTION`**: T1 med sit område (norden, europa eller verden). T2 og T3 med norden, europa eller verden. Præcis én T2 skal være forsidens anden historie: `=== T2 forside europa`. T4 behøver ingen sektion. Tilføj `overset` for »Overset i Danmark«.
- **Felter** før teksten, ét pr. linje: `kicker`, `rubrik`, `sted` (byen, vises som stedmærke foran første afsnit; ikke T4), `kilder` (id'er fra oversigten, 1–4, gerne fra forskellige lande). En kilde uden for oversigten: `kilde: Medie | Land på dansk | https://link-til-artiklen | ÅÅÅÅ-MM-DD`.
- **Teksten** kommer efter en tom linje. Afsnit adskilles af tomme linjer. Faktamærke i starten af et afsnit: `[bekræftet]`, `[påstand]` (vises som »Parternes udlægning«) eller `[uvist]`.
- `faktaboks: Titel` med højst fire punkter (`- …`, højst 90 ord): kun på T1 og højst én helt stor T2.
- `citat: Ordret citat fra kilden | Navn, rolle`: højst ét i hele udgaven, kun i T1/T2, og kun når citatet er centralt.
- Kilder, dato efter kildelinjen, »Kilde«/»Kilder«, stedmærke, slutmærke og kolofon laves automatisk.

## Redaktionelle regler

- Avisen dækker det seneste døgn. Hver historie opsummeres kort og sagligt.
- Målet er et bredere og mere nuanceret billede af verden, end danske medier alene giver. Brug internationale og regionale medier frem for danske, gerne medier fra det land, historien handler om. Danske medier kun, når historien har særlig betydning for Danmark eller en selvstændig vinkel.
- Særlig vægt på landene omkring Danmark: Norden, Nordtyskland, Baltikum, Polen, Benelux og Storbritannien. Medtag også de vigtigste begivenheder fra resten af verden.
- Vær kildekritisk; kun veldokumenterede historier fra troværdige kilder.
- Prioritér historier med reel og langsigtet betydning. Mindst to og højst fire historier, der sandsynligvis får lidt eller ingen opmærksomhed i Danmark, markeres `overset`.
- Udelad clickbait, sladder, kendisstof, sport og mindre opdateringer på historier, der ikke har udviklet sig væsentligt.
- Skeln tydeligt mellem bekræftede fakta, parternes påstande og det uvisse. Tag ikke politisk stilling.
- Ingen historier fra gårsdagens avis, medmindre der er sket en stor ny udvikling, og så med den som vinkel.
- Avisens navn passer til tophistorien og må aldrig gå igen: 1–3 ord, højst 22 tegn, efter formlerne »Sted + avisord«, »Emne + avisord« eller »Den/Det + tillægsord + avisord«. Avisord: Tidende, Dagblad, Posten, Budstikken, Kureren, Telegrafen, Herolden, Vægteren, Morgenblad, Avis, Journal. Ingen ordspil, intet der tager stilling.
- Find aldrig på tal, citater, navne eller links. Alt skal stå i kilderne.

| Niveau | Antal | Længde | Særligt |
|---|---|---|---|
| T1 tophistorie | 1 (2 ved forside E) | 350–500 ord | Skal have grafik eller tegning. Faktamærker af alle relevante typer. Evt. faktaboks |
| T2 hovedhistorie | 2–4 | 200–300 ord | Grafik eller tegning, hvis det giver noget. Mærker når relevant |
| T3 standard | 6–10 | 110–180 ord | Mærker når relevant. Under 140 ord giver mulighed for det fire-spaltede modul |
| T4 notits | 4–8 | 35–70 ord | Ingen mærker; skriv »uverificeret« i teksten, hvis noget ikke er bekræftet |

14–20 historier i alt. Norden, Europa og Verden har hver 3–6 (forsidens T2 tæller med i sin sektion, hvis den flyttes). Norden omfatter Baltikum og Grønland. Europa omfatter Nordtyskland, Polen, Benelux, Storbritannien, Ukraine og Rusland. Verden er resten.

**Faktamærker:** bekræftet (flere uafhængige kilder eller officielle dokumenter), påstand (det en part siger), uvist (det man ikke ved eller ikke kan efterprøve). Første afsnit har aldrig mærke. Højst ét pr. afsnit og fire pr. historie, ikke på hvert afsnit.

## Sprog og stil

- Let forståeligt dansk, sagligt og uden holdning, som en kyndig udenrigsredaktør, der forklarer sagen for en nysgerrig læser over morgenkaffen.
- Korte sætninger, gerne under 20 ord. Afsnit på 2–4 sætninger. Første afsnit fortæller hvem, hvad, hvor og hvornår, uden indledende scene og uden stednavn foran (stedmærket sættes på automatisk).
- Forklar fagord og forkortelser første gang: »Perussuomalaiset (Finnernes Parti)«. Tal i sammenhæng: »15,4 procent – det laveste i mere end 30 år«. Ingen værdiladede ord (»skandaløs«, »modig«, »regime«) uden for citater.
- Rubrikker: 6–12 ord (T1, T2), 4–10 (T3), 3–7 (T4). Konkret udsagnsord i nutid, aktør og handling. Ingen spørgsmål, udråbstegn, ordspil eller kolon; kun notitser starter med land og kolon: »Estland: …«. Almindelig sætningsbegyndelse, intet punktum, og rubrikken må ikke love mere, end historien holder.
- Kicker: »Land · Emne«, højst to led og tre ord hver.
- Ingen underrubrik, manchet, mellemrubrikker, byline eller »Læs også«.
- Dansk typografi: »citat«, ›citat i citat‹, tankestreg » – «, 1.500, 15,4 procent, 8. november 2026, kl. 06.00, ugedage og måneder med lille. Scriptet retter "anførselstegn" og - til – .

## Grafik og tegninger

**Grafik** (NYT-stil, kun tal og datoer fra kilderne; titlen siger konklusionen, noten giver enhed og tidspunkt; kreditten »Grafik: Avisen · Kilder: …« laves automatisk). Kun på T1 og T2; på T2 vises den kun i brede felter.

- `grafik: tidslinje | Titel | Note | Kilder` med 3–6 linjer `- dato | kort begivenhed`. Sidste punkt fremhæves.
- `grafik: søjler | Titel | Note | Kilder` med 2–6 linjer `- etiket | værdi` (fx `- Finland | 15,4 %`). `*` foran en etiket fremhæver den; ellers fremhæves den første.
- `grafik: stablet | Titel | Note | Kilder | 61 = Flertal ved 61` med 2–5 linjer `- etiket | værdi`: dele af én helhed (mandater, stemmer, andele). Det femte felt er en valgfri stiplet grænse: tallet før `=`, teksten efter vises ved stregen.
- `grafik: svg | Titel | Note | Kilder | 0 0 600 300 | beskrivelse` efterfulgt af SVG-linjer, når en anden form fortæller historien bedre (kurve, prikker, kort med punkter). Tilladt: `g`, `path`, `circle`, `ellipse`, `rect`, `line`, `polyline`, `polygon`, `text`, `tspan`; farver kun som `style="fill:var(--graf-1)"` (graf-1 blå, graf-2 okker, graf-3 grå, graf-4 lys), `var(--blaek)`, `var(--blaek-svag)` og `var(--linje)`; `class="vaerdi"` giver fed tekst. Tekst er 11 enheder høj, så hold den inden for viewBox.

**Tegninger** (designguidens afsnit 11.3): 0–2 pr. udgave, højst én pr. historie og aldrig i notitser, kun når de giver noget ekstra: en skitse af en ting fra historien (skib, tog, vindmølle, bygning, køretøj), et forenklet omrids af et land eller område, eller en symbolsk illustration. Designfrihed: må gerne have en kant og være lidt provokerende som i en rigtig avis, men aldrig politisk partitagen, ubekræftede hændelser vist som sket, karikaturer af navngivne personer, hån af grupper, ofre, blod, vold eller logoer.

```
tegning: 0 0 300 220 | Tegning af et tankskib på åbent hav | Et tankskib af samme type som det, der blev ramt.
<g class="flader" transform="translate(4 3)"><path class="f-graa" d="…"/><rect class="f-roed" … /></g>
<g class="streg" filter="x"><path d="…"/><path d="…"/></g>
<path class="vand" d="…"/>
```

Flader først i `g.flader` (forskudt 4,3) med `f-graa`, `f-blaa`, `f-roed`, `f-okker`, `f-groen`, `f-moerk`, `f-hvid` (højst tre farver plus mørk og hvid); derefter sorte konturer i `g.streg` med `filter` (det rystede skitsefilter laves automatisk); vand og jord som korte buede strøg med `class="vand"`. Kun figurer, ingen tekst; `style="stroke-width:…"` er tilladt. viewBox `0 0 300 220` til smalle felter, `0 0 640 300` til brede. Hver SVG-linje starter med `<`. Alt andet fjernes af scriptet.

## Selv at tjekke, før du udgiver

byg.py tjekker antal, længder, rubriktegn, kicker, sted, mærker, kilder, navn og grafik. Selv: ingen historier fra gårsdagen, navnet passer til tophistorien, fakta, påstande og det uvisse er holdt adskilt, og alle tal, citater og navne står i kilderne.

Vedligehold af repoet (kilder, design, workflows, test) står i `docs/VEDLIGEHOLD.md`; den skal ikke læses om morgenen.
