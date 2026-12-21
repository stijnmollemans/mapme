# Changelog

Formaat: [Keep a Changelog](https://keepachangelog.com/nl/1.1.0/), versies volgens [SemVer](https://semver.org/lang/nl/).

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
