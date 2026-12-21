# Vedligehold af Morgenavisen

Denne fil er til vedligehold. Morgenens arbejdsgang står i `CLAUDE.md` og skal ikke bruge noget herfra.

## Sådan hænger det sammen

| Tid (dansk vintertid) | Hvem | Hvad |
|---|---|---|
| 2.47, 3.47 og 4.47 | GitHub Actions »Hent nyheder« (gratis) | `pipeline/nyheder.py` henter RSS fra `pipeline/kilder.json` og artikeltekster og lægger dem på grenen `nyheder` |
| 5.35 | Planlagt opgave på claude.ai (»Morgenavisen – daglig udgave«) | Claude læser oversigten og de valgte tekster, skriver `udgave.md` og kører `byg.py --udgiv` |
| straks efter | GitHub Actions »Udgiv morgenavisen« | Udgiver `site/` på GitHub Pages ved hvert push til `site/` |

Credits bruges kun på det, der kræver Claude: udvælgelse og skrivning. Nyhedshentning, design, HTML, nummer, navnetjek, arkiv og udgivelse koster ingen credits.

## Filerne

| Fil | Indhold |
|---|---|
| `CLAUDE.md` | Morgenens arbejdsgang, formatet og de redaktionelle regler (læses hver morgen; hold den stram) |
| `pipeline/nyheder.py` | Henter feeds og tekster (Actions). Vindue 26 timer, højst 15 pr. feed, gårsdagens links udelades |
| `pipeline/kilder.json` | Feeds med medie, land på dansk og område (norden, europa, verden, danmark) |
| `pipeline/laes.py` | Viser de valgte artikeltekster i ét kald |
| `pipeline/udgaveformat.py` | Læser `udgave.md` |
| `pipeline/byg.py` | Slår kilder op, retter typografi, tjekker reglerne, vælger design, bygger og udgiver |
| `pipeline/render.py` | HTML efter designguiden med kun kernens klasser; grafik og rensning af SVG |
| `pipeline/design/avis-kerne.css` | Designguidens kerne-CSS v1.5. Må ikke ændres |
| `pipeline/skrifter.py` | Henter skrifterne fra Google Fonts til `site/fonts` (Actions »Hent skrifter«, kun ved ændring eller klik) |
| `pipeline/testdata/` | `mock.md` og `nyheder.json` til `python3 pipeline/byg.py --mock` |
| `site/` | Det, GitHub Pages viser: `index.html`, `arkiv/`, `data/<dato>.json` (indhold og design), `fonts/` |

## Designet

Designguiden »Den Røde Tråd« v1.5 (https://claude.ai/artifact/RoQcK9qLM4z4f2m3PrmYmu) er indbygget i `avis-kerne.css` og `render.py`, så Claude aldrig skal læse den om morgenen. Fast DNA: lyst avispapir og sort tryksværte, nattryk i mørk tilstand, avishoved med frakturnavn, datolinje og den røde tråd, Fraunces (vægt 700, SOFT 50, WONK 0) til rubrikker, Libre Franklin til metadata, 12-kolonners gitter, kicker, stedmærke, faktamærker, kildelinje og kolofon. Den røde tråd bruges kun seks steder.

Variationen vælges af `byg.py` (designguidens afsnit 14): forside A–F (aldrig som i går; B kun når Claude foreslår den, E ved to tophistorier), avishoved H1–H4 (aldrig som i går; H1 ikke ved navne over 18 tegn; B foretrækker H4), fraktur Maguntia eller Cook (skifter hver dag), brødtekstsæt (redaktion og caslon på hverdage, søndag i weekenden, arkiv på Claudes forslag; aldrig som i går), moduler M1–M6 (to sektioner i træk starter aldrig med samme modul, M6 højst én gang, M5 kun med korte T3) og margen.

Grafik i `render.py`: søjler, tidslinje, stablet bjælke og fri SVG (renset til sikre former og grafikfarverne). Tegninger renses til flader, streger og vand med det rystede skitsefilter. Læseoplevelsen (blød hop til sektioner, ingen sidelæns rokken, større trykflader på touchskærme, skrifter forudindlæst fra siden selv) ligger i en lille blok efter kernen og ændrer ikke udseendet.

Ændres designguiden, opdateres `avis-kerne.css` og `render.py`, og reglerne i `CLAUDE.md` tilsvarende.

## Typiske ændringer

- **Kilder:** ret `pipeline/kilder.json`. Et push starter »Hent nyheder«, og loggen viser, hvilke feeds der virker (»Kilder med problemer i dag« står også nederst i oversigten; et feed, der fejler, erstattes af forrige kørsels nyheder fra samme feed).
- **Regler, tone og format:** ret `CLAUDE.md` (og tjekkene i `byg.py`, hvis det er noget, der kan tjekkes).
- **Test uden at udgive:** `python3 pipeline/byg.py --mock` skriver en testudgave til `/tmp/morgenavis-test/index.html`.
- **Ny udgave med det samme:** kør den planlagte opgave på claude.ai. Samme dato erstatter dagens udgave og beholder nummeret.
- **Nye skrifter:** Actions → »Hent skrifter« → Run workflow.

Det gamle artifact (Nr. 1–48) bliver stående som det er og opdateres ikke længere.
