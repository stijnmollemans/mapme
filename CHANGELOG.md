# Changelog

Formaat: [Keep a Changelog](https://keepachangelog.com/nl/1.1.0/), versies volgens [SemVer](https://semver.org/lang/nl/).

## [Niet uitgebracht]

## [0.3.0] - 2026-12-28

MapMe vindt meer soorten fouten, legt echte verbanden tussen stappen en leest gesprekken met een agent. U kunt ook
een model op uw eigen computer laten meelezen. Bestanden met meerdere antwoorden worden nu per antwoord nagekeken. Dit is
een pre-release: MapMe is nog niet getest met gebruikers.

### Installeren
- **Windows**: `MapMe_0.3.0_x64-setup.exe`, of `arm64-setup.exe` voor een ARM-processor. Windows waarschuwt omdat de
  installer geen certificaat van Microsoft heeft. Kies "Meer informatie" en dan "Toch uitvoeren".
- **macOS** (Apple silicon): `MapMe_0.3.0_aarch64.dmg`. Weigert macOS de app te openen, ga dan naar Systeeminstellingen,
  Privacy en beveiliging, en kies "Open toch".
- **Linux** (x64): het `.deb`-bestand of de `.AppImage`.
- Zelf nagaan dat een bestand hier gebouwd is: `gh attestation verify <bestand> --repo stijnmollemans/mapme`.

### Toegevoegd
- **Laten nakijken door een model**: een redeneermodel in Ollama op uw eigen computer zoekt de eerste foute stap, ook in
  logica, code en feiten. In de app, en met `mapme analyse --check-model qwen3:4b`. Gemeten op 72 oplossingen uit
  ProcessBench vond Qwen3 4B 26 van 36 foute oplossingen, met een vals alarm bij 4 van 36 juiste. Zonder grafische
  kaart duurt het ongeveer 12 minuten per redenering. Op code, feiten en logica buiten wiskunde is het nog niet gemeten,
  en bij gesprekken met een agent werkt het nog niet. Een bewaarde trace met zo'n oordeel heeft formaat `mapme.trace/6`;
  MapMe 0.2.0 kan die niet inlezen.
- MapMe vindt meer soorten fouten: berekeningen met haakjes, machten, breuken, wortels, `mod`, procenten, eenheden en
  woorden ("16 times 15 is 250"), een opsomming die verkeerd is opgeteld, foute vergelijkingen (9.11 > 9.9), een
  verkeerd opgeloste x, omgewisselde cijfers uit de vraag en een antwoord dat een andere optie kiest dan de conclusie.
- Gemeten op ProcessBench, een openbare testset met wiskundevragen: MapMe vindt nu 120 van 1124 foute oplossingen (eerder 36)
  en geeft een signaal bij 5 van 606 juiste (eerder 1). De workflow **Benchmark** meet dit opnieuw als de regels wijzigen.
- **Echte verbanden tussen stappen**: een stap verwijst nu naar elke eerdere stap waarvan ze een cijfer, een naam of een
  stapnummer overneemt, en dat kunnen er meerdere zijn. Eerder wees bijna elke stap alleen naar de vorige. De app, de
  rapporten en de exports zeggen waarom een relatie er is, en ook wanneer er geen verband gevonden is. Op 31 redeneringen
  die mensen labelden is 47% van de verbanden met een verder gelegen stap juist. MapMe vindt er 3% van, dus de meeste nog
  niet.
- De graaf heeft een tweede weergave, **Verbanden**: elke stap staat onder de stappen waarop ze steunt. Bij een gekozen
  stap licht het hele spoor op.
- **Gesprekken met een agent**: MapMe leest een gesprek met beurten, toolaanroepen en toolresultaten als één trace, in de
  vorm van OpenAI, Ollama, Anthropic en gpt-oss. De app groepeert per beurt. Er zijn signalen voor een tool die een fout
  gaf, een aanroep zonder resultaat en een herhaalde aanroep met hetzelfde resultaat. Bij een cijfer in het antwoord staat of het
  uit een tool komt. Zie [docs/agents.md](docs/agents.md). Zo'n export heeft formaat `mapme.trace/5`; MapMe 0.2.0 kan die
  niet inlezen.
- `mapme analyse` en `mapme dataset` tonen elke redenering uit een reeks als `bestand#nummer`. JSON en CSV hebben ook het
  `id` uit het bestand; in de analyse-export staat het in `run.params.source_id`.
- In de app opent u een reeks in één keer, tot 100 redeneringen. Een melding zegt hoeveel er gelezen zijn en hoeveel niet.
- De opdracht `mapme` is met één regel te installeren, zonder kopie van de broncode:
  `uv tool install git+https://github.com/stijnmollemans/mapme`.
- `mapme --version` toont de versie.
- Engelse documentatie voor ontwikkelaars: beginnen (`docs/getting-started.md`), de export en een model testen.

### Opgelost
- **Reeksen worden per redenering gelezen.** Een bestand met meerdere antwoorden (JSON Lines, een JSON-lijst, meerdere
  `choices` of streams) werd samengevoegd tot één redenering. De batchuitvoer van OpenAI en vLLM gaf zelfs "geen signalen"
  zonder dat er iets was nagekeken. Controleer zulke bestanden opnieuw als u ze met 0.1.0 of 0.2.0 hebt nagekeken.
- Een antwoord zonder redenering en zonder tekst geeft nu een fout (afsluitcode 1) in plaats van "geen signalen".
- `mapme serve` gaf een lege pagina als MapMe zonder webinterface geïnstalleerd was. Het zegt nu wat er ontbreekt.

### Gewijzigd
- `edges.csv` heeft twee kolommen meer (`basis` en `shared`), net als de relaties in GraphML en in de analyse-export.
- Een analyse die eerder bewaard is, houdt haar oude relaties. Lees de uitvoer opnieuw in om de nieuwe te zien.
- `mapme analyse` antwoordt in het Engels, ook in csv en json. Met `--lang nl` krijgt u Nederlands. In een csv staat bij een
  signaal over het antwoord nu `answer` in plaats van `antwoord`.

## [0.2.0] - 2026-12-27

MapMe spreekt nu ook Frans en toont per redeneerstap of ze het antwoord helpt of tegenwerkt. Dit is een pre-release:
MapMe is nog niet getest met gebruikers.

### Installeren
- **Windows**: `MapMe_0.2.0_x64-setup.exe`, of `arm64-setup.exe` voor een ARM-processor. Windows waarschuwt omdat de
  installer geen certificaat van Microsoft heeft. Kies "Meer informatie" en dan "Toch uitvoeren".
- **macOS** (Apple silicon): `MapMe_0.2.0_aarch64.dmg`. Weigert macOS de app te openen, ga dan naar Systeeminstellingen,
  Privacy en beveiliging, en kies "Open toch".
- **Linux** (x64): het `.deb`-bestand of de `.AppImage`.
- Zelf nagaan dat een bestand hier gebouwd is: `gh attestation verify <bestand> --repo stijnmollemans/mapme`.
- Het Python-pakket bevat nu ook de webinterface, zodat `mapme serve` werkt zonder de broncode. Het staat nog niet op PyPI.

### Toegevoegd
- De app is er ook in het **Frans**, met een Frans voorbeeld. MapMe start in de eerste taal van de browser die het kent.
- MapMe herkent redeneerstappen in het Frans ("Attendez", "Vérifions", "Donc"), en Franse getallen in woorden, maanden
  en verwijzingen. Een samenvatting door een model komt bij een Franse stap ook in het Frans.
- **Effect per stap**: per stap staat erbij of ze het antwoord helpt, tegenwerkt of weinig effect heeft, met de kans met
  en zonder die stap. Berekenen vraagt de uitbreiding `mapme[internals]` en kan daarom niet in de desktopapp. Die toont
  het effect wel in een analyse die u inleest.
- De online demo is er in het Nederlands, Engels en Frans. Rapporten (PDF, Markdown) blijven in het Nederlands.

### Gewijzigd
- Interne invloed telt alleen nog wat bij het antwoord uitkomt. Eerder telden alle verbindingen van een stap, waardoor
  een verworpen gok zwaarder kon wegen dan de correctie. Oude analyses blijven leesbaar en vermelden de oude weging.
- Het model krijgt de tekst in zijn eigen gespreksvorm, en MapMe verklaart het begin van het antwoordwoord.
- Een export met het effect per stap heeft formaat `mapme.trace/4`. MapMe 0.1.0 kan die niet inlezen.

### Bekende beperkingen
- Een stap die er niet toe doet, kan toch "werkt tegen" krijgen. Het effect gaat over de tekst zonder die stap en zegt
  niet of de stap waar is.

### Documentatie
- `README.md` is voortaan Engels en toont MapMe in beeld. De Nederlandse versie staat in `README.nl.md`.

## [0.1.0] - 2026-12-22

Eerste versie. MapMe zet de redeneertekst van een open-weight AI-model om in een doorklikbaar diagram, rekent
berekeningen na en wijst stappen aan die een tweede blik verdienen. Alles draait op uw computer. Dit is een pre-release:
MapMe is nog niet getest met gebruikers.

### Installeren
- **Windows**: `MapMe_0.1.0_x64-setup.exe`, of `arm64-setup.exe` voor een ARM-processor. Windows waarschuwt omdat de
  installer geen certificaat van Microsoft heeft. Kies "Meer informatie" en dan "Toch uitvoeren".
- **macOS** (Apple silicon): `MapMe_0.1.0_aarch64.dmg`. Weigert macOS de app te openen, ga dan naar Systeeminstellingen,
  Privacy en beveiliging, en kies "Open toch".
- **Linux** (x64): het `.deb`-bestand of de `.AppImage`.
- Zelf nagaan dat een bestand hier gebouwd is: `gh attestation verify <bestand> --repo stijnmollemans/mapme`.
- Om vragen aan een model te stellen hebt u [Ollama](https://ollama.com) nodig, of een server met de OpenAI-API. Uitvoer
  plakken kan zonder.

### Redeneringen lezen
- Rechtstreeks uit Ollama of een server met de OpenAI-API, of geplakt: `<think>`-tags, Harmony (gpt-oss), JSON van
  Ollama of OpenAI, of een export van MapMe.
- Verdeling in stappen met een type en onderlinge relaties, in het Nederlands, Engels en Chinees. U kunt een type verbeteren
  en notities toevoegen.
- Diagram met de vraag in het midden, of een lijst die met het toetsenbord en een schermlezer werkt. Zoeken en filteren op stappen.

### Controleren
- **Signalen**: rekenfouten, een antwoord dat afwijkt van de laatste conclusie, herziene conclusies, herhaling en een afgebroken
  redenering. Geen signaal betekent niet dat alles klopt.
- **Herkomst van de cijfers**: uit de vraag, berekend en nagerekend, steunend op een foute tussenuitkomst, of nergens vandaan.
- **Wat als**: vervang een stap, of laat een lokaal model vanaf die stap 1 tot 5 keer opnieuw redeneren. Werkt met Qwen3 en
  DeepSeek-R1 in Ollama, niet met gpt-oss.
- Twee traces naast elkaar, of dezelfde vraag tot 5 keer stellen en de antwoorden vergelijken.
- **Beoordeling**: een persoon keurt een analyse goed of af, met naam, datum en opmerking in elke export.
- Attributiegrafen van circuit-tracer inlezen, of lokaal berekenen (niet in de desktopapp; vraagt `mapme[internals]`).

### Exporteren en automatiseren
- **JSON voor code en AI** (`mapme.analysis/1`) met een JSON Schema, zie `docs/export.md`. Ook JSON, CSV, GraphML, Markdown en PDF.
- `mapme analyse` controleert een hele map, met uitvoer als tekst, CSV, JSON of JSON Lines en een afsluitcode voor CI.
- `mapme test` en `mapme dataset` beoordelen runs en schrijven testresultaten en trainingsbestanden voor SFT, KTO en DPO,
  zie `docs/training.md`.

### Privacy en beveiliging
- MapMe luistert alleen op deze computer. Een externe server of een cloudmodel van Ollama werkt pas na uw toestemming.
- Ruwe redeneertekst blijft verborgen en staat in geen enkele export, tenzij u ze aanvinkt.
- Andere websites kunnen de API van MapMe niet aanspreken. Andere programma's op dezelfde computer wel: er is geen wachtwoord.
- Bestanden die code kunnen uitvoeren (pickle, `.pt`) worden geweigerd.
