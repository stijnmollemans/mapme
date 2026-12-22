# Changelog

Formaat: [Keep a Changelog](https://keepachangelog.com/nl/1.1.0/), versies volgens [SemVer](https://semver.org/lang/nl/).

## [Niet uitgebracht]

### Toegevoegd
- **Testresultaten en trainingsdata**: `mapme test` stelt een bestand met vragen aan een lokaal model en beoordeelt elke run.
  `mapme dataset` doet dat met bestaande traces, en in de app staat het onder Eerdere traces. Met ruwe tekst ook bestanden
  voor SFT, KTO en DPO. Zie `docs/training.md`.
- **JSON voor code en AI** (`mapme.analysis/1`): stappen, signalen, herkomst van cijfers en beoordeling in één bestand dat
  zichzelf uitlegt, met een JSON Schema. In het exportmenu, met `mapme convert --format analysis`, en voor veel traces
  tegelijk met `mapme analyse --format jsonl`. Zie `docs/export.md`.
- `mapme schema` toont het JSON Schema van die export.
- **Beoordeling**: een persoon keurt een analyse goed of af, met naam, datum en opmerking in de app en in elke export.
  Wijzigt een stap daarna, dan staat dat erbij. Zo'n JSON-export (`mapme.trace/3`) is niet leesbaar in oudere versies.
- **Herkomst van de cijfers**: MapMe toont voor elk cijfer in het antwoord of het uit de vraag komt, berekend en
  nagerekend is, op een foute tussenuitkomst steunt of nergens vandaan komt. Ook in de rapporten en als `figures.csv`.
- **Wat als**: vervang een stap door eigen tekst, of laat een lokaal model vanaf die stap 1 tot 5 keer opnieuw
  redeneren, en zie of het antwoord verandert. Werkt met Qwen3 en DeepSeek-R1 in Ollama.
- Cijfers uit de vraag die het model niet gebruikt, worden opgesomd.
- **Signalen**: MapMe rekent berekeningen na en wijst stappen aan die een tweede blik verdienen: rekenfouten,
  een antwoord dat afwijkt van de laatste conclusie, herziene conclusies, herhaling en een afgebroken redenering.
- Rekenfouten in het antwoord zelf krijgen een signaal, ook zonder redenering.
- Samenvattingen op verzoek laten herschrijven door een lokaal model in Ollama.
- Dezelfde vraag tot 5 keer na elkaar draaien en zien of de antwoorden overeenkomen.
- `mapme analyse`: veel traces tegelijk controleren, met uitvoer als tekst, CSV of JSON.
- Zoeken en filteren op stappen; plaats en geschat tokenaantal per stap.
- Eerdere traces heropenen na herladen, of wissen.
- Knop om een run te stoppen; de verbinding met het model wordt dan ook gesloten.
- Fase 2: attributiegrafen inlezen, lokaal berekenen en exporteren, stapinvloed en Neuronpedia-labels.

### Gewijzigd
- Startscherm, ingebouwd voorbeeld en README richten zich op ontwikkelaars.
- **Nieuwe interface**: vraag, antwoord, signalen, diagram en gekozen stap staan samen op één scherm. De invoer klapt
  dicht zodra een analyse open is, en de exports staan in één menu.
- Het logo staat als vaag watermerk achter de applicatie, de demo en het opstartscherm van de desktopapp.
- Startscherm met een ingebouwd voorbeeld; technische instellingen staan onder "Meer opties".
- Legenda die op staptype filtert, zoomknoppen, en vorige en volgende stap.
- Een gekozen stap in een lange trace komt leesbaar dichtbij.

### Hersteld
- Cijfers uit een berekening met eenheden in LaTeX (`24 \text{ uur} \times 60`) of een breuk kregen ten onrechte het
  signaal dat ze nergens vandaan komen. Getallen als `5,\!800` werden niet als één getal gelezen.
- Een berekening na een vetgedrukt label ("**Totaal:** 8 + 17 = 26") werd niet nagerekend.
- Samenvattingen kapten woorden af die op een marker lijken ("Some" werd "Me").
- Tussenstappen zoals "So far…" en "Dus eerst…" kregen het type Conclusie.
- `mapme convert` leest nu ook MapMe-exports en UTF-16-bestanden van Windows PowerShell.
- Samenvattingen slaan nietszeggende openingszinnen over ("Let's see.").
- Lange traces passen nu volledig in de graaf; de buitenste stappen vielen buiten beeld.
- Halve formules na een LaTeX-commando of een woord als "maal" gaven een vals rekenalarm.
- Cloudmodellen van Ollama (`…:cloud`) vragen nu toestemming en krijgen het label "extern"; ze draaien niet lokaal.
- Berekeningen in vetgedrukte tekst werden niet nagerekend.
- De stapinvloed staat nu ook in Markdown- en PDF-rapporten.
- Ruwe redenering kon in het antwoord belanden bij afgebroken, dubbele of geneste `<think>`-tags, een afgebroken
  stream, SSE met commentaarregels en Harmony binnen JSON (spec N3).
- Juiste berekeningen met een vaste spatie (1 200), LaTeX (`1{,}200`, `10\%`), een minteken vooraan of een dubbele
  punt gaven een vals rekenalarm.
- Samenvattingen veranderden cijfers: "Dus -250" werd "250" en "2*3" werd "23".
- Misvormde import, een halve emoji en een ongeldig serveradres geven een duidelijke melding in plaats van een crash.
- GraphML met stuurtekens is weer geldige XML; attributiegrafen met onmogelijke waarden worden geweigerd.
- Een serveradres zonder `http://` (`localhost:11434`) werkt en geldt niet langer als extern.
- De pagina past op een scherm van 320 pixels en bij 400% zoom (WCAG 1.4.10).

### Beveiliging
- Elke release krijgt een ondertekend bewijs van herkomst: `gh attestation verify <bestand> --repo stijnmollemans/mapme`.
- CodeQL en OpenSSF Scorecard controleren de code en de repository; Dependabot stelt updates voor.
- Een kwetsbaarheid is privé te melden, zie [SECURITY.md](SECURITY.md).
- Een doorverwijzing van een modelserver wordt geweigerd; ze gaf de API-sleutel door aan een andere server.
- Vragen aan een lokaal model lopen nooit meer via een ingestelde proxy.
- Andere websites en andere lokale webapps kunnen de API van MapMe niet aanspreken en de app niet inkaderen.
- Foutmeldingen tonen geen API-sleutel en geen ruwe redeneertekst meer.
- De browser bewaart geen antwoorden van de API op schijf; de app laadt niets meer van een extern CDN.
- Grafen zonder ruwe tekst bevatten ook geen token-id's meer, want die zijn terug te rekenen naar tekst.
- Een geïmporteerde trace kan geen afbeeldingen of links meer in het Markdown-rapport smokkelen.
- Toestemming voor een externe server vervalt zodra het adres wijzigt.
- Controle op bekende kwetsbaarheden in CI; bouwstappen vastgezet op een vaste versie.

## [0.1.0] - 2026-12-21

Eerste versie (v1 uit `docs/sdlc/spec.md`). Pre-release: de acceptatietests door de product owner
(live modellen, gebruikerstest, Windows offline) staan nog open, zie `docs/sdlc/acceptance-report.md`.

### Toegevoegd
- Redeneertekst ophalen via Ollama en OpenAI-compatibele servers (gestreamd), of importeren:
  `<think>`-tags, Harmony (gpt-oss), Ollama/OpenAI-JSON en MapMe-JSON.
- Heuristische segmentatie in stappen (NL, EN, ZH) met zeven staptypen en vijf relaties,
  waaronder *corrigeert*, *verwerpt* en *alternatief voor*.
- Spindiagram met de vraag in het midden, fasen in- en uitklappen, lijstweergave met toetsenbord,
  detailpaneel, annotaties en typecorrectie.
- Twee traces naast elkaar vergelijken.
- Export naar JSON (verliesloos, herlaadbaar), CSV, GraphML, Markdown en PDF.
- Ruwe redeneertekst standaard verborgen; alleen na expliciete opt-in met waarschuwing (spec N3).
- Alleen lokaal (127.0.0.1); een externe server pas na toestemming, zichtbaar gemarkeerd.
- Desktopapp (Tauri) voor Windows x64/ARM64, Linux en macOS. De installers zijn niet gesigneerd.
