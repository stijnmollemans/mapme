# Spec: echte verbanden tussen stappen
Status: IN UITVOERING op opdracht van de PO (2026-12-27: "ja en voeg de functionaliteiten toe, waar het meest ontbreekt", als antwoord op onder meer "echte verbanden tussen stappen"). De uitwerking is van Claude; de PO kan ze nog aanpassen of schrappen. · Gebaseerd op: intent.md (APPROVED), spec.md F5, onafhankelijke beoordeling van 0.2.0 · Datum: 2026-12-27 · Product owner: Stijn

## 1. Aanleiding
In de negen echte redeneringen van de beoordeling wezen 210 van de 211 relaties naar de vorige stap. Het diagram was dus
een ketting en voegde weinig toe aan de lijst. Bovendien stond er "volgt uit" waar enkel de volgorde vaststond.

## 2. Functionele requirements
| ID | Requirement |
|---|---|
| V1 | **Verband op basis van bewijs**: een stap verwijst naar elke eerdere stap waarvan ze aantoonbaar iets gebruikt. Bewijs is een overgenomen cijfer, een overgenomen naam (uit code, of een variabele die daar ingevoerd is) of een uitdrukkelijke verwijzing ("stap 2"). Over een grotere afstand telt dat alleen als er één mogelijke bron is, hoogstens 10 stappen terug. |
| V2 | **Meer dan één**: een stap kan op meerdere stappen steunen. Een som van twee tussenuitkomsten verwijst naar allebei. |
| V3 | **Zelfde berekening**: rekent een stap een uitkomst van een eerdere stap na met dezelfde cijfers, dan heet dat "controleert" en niet "volgt uit". |
| V4 | **Eerlijk over volgorde**: is er geen bewijs, dan blijft de link met de vorige stap staan met grond "volgorde" of, als de tekst zelf terugwijst ("dus", "wacht"), "woordkeuze". De app toont een link op basis van volgorde lichter. |
| V5 | **Waarom**: de app, het rapport en de exports vermelden per relatie de grond, en het cijfer of de naam waarop ze steunt. |
| V6 | **Spoor**: kiest de gebruiker een stap, dan licht het hele spoor op van stappen waarop ze steunt. |
| V7 | **Weergave "Verbanden"**: naast het spindiagram, dat de standaard blijft, kan de graaf elke stap onder haar bronnen zetten. Onafhankelijke delen staan dan naast elkaar. |

## 3. Niet-functionele requirements
- **N3**: een cijfer of naam verschijnt alleen als die al zichtbaar is in de vraag, het antwoord of de samenvatting van een
  van beide stappen. Anders vermeldt MapMe enkel de soort grond.
- **Lokaal en snel**: vaste regels, geen model. 3000 stappen blijven binnen de tijdsgrens van N4.
- **Het traceschema wijzigt niet.** De grond wordt telkens opnieuw bepaald uit de ruwe tekst, zoals bij de herkomst van cijfers.
  Zonder ruwe tekst blijven de relaties staan, zonder grond.
- Een oudere analyse houdt de relaties waarmee ze bewaard is.
- **Agentgesprek**: de regels gelden binnen elk stuk redenering tussen twee andere gebeurtenissen. Relaties met berichten,
  toolaanroepen en toolresultaten volgen [spec-agents.md](spec-agents.md) en hebben geen grond.

## 4. Beperkingen
- Een gedeeld cijfer is een aanwijzing, geen bewijs dat het model er intern op steunde.
- Gehele getallen tot en met 12 en cijfers uit de vraag tellen niet als bewijs over een grotere afstand; ze komen te vaak toevallig terug.
- Een verband dat alleen in de betekenis zit, zonder gedeeld cijfer, naam of verwijzing, wordt niet gevonden. In
  redeneringen met weinig berekeningen blijft het diagram dus grotendeels een ketting.
- "Geen verband gevonden" betekent niet dat er geen is: in 60% van die gevallen zagen de mensen er wel een.

## 5. Acceptatiecriteria
1. In de kassabon van DeepSeek steunt het totaal op de twee subtotalen (stap 4 en 8), en niet enkel op de vorige stap.
2. De precisie en volledigheid zijn gemeten op redeneringen die iemand anders met de hand labelde, met de uitkomst in dit document.
3. Alle bestaande tests slagen ongewijzigd.

## 6. Meting (2026-12-27)
Op [ReasoningFlow](https://huggingface.co/datasets/jinulee-v/reasoningflow) (Apache 2.0): 31 redeneringen van
QwQ-32B-Preview over wiskunde, fysica en scheikunde, door mensen gelabeld. Samen 1676 stappen en 2374 verbanden, waarvan
1278 niet met de vorige stap. "Juist" betekent dat de mensen hetzelfde verband legden. "Ook onrechtstreeks" telt een
eerdere stap mee waarop de stap via andere stappen steunt.

| Verbanden | Aantal | Juist | Ook onrechtstreeks | Gevonden |
|---|---|---|---|---|
| MapMe 0.2.0: altijd de vorige stap (benadering) | 1645 | 67% | niet berekend | 46% van alle |
| Met bewijs (cijfer, naam, verwijzing) | 530 | 71% | 75% | 16% van alle |
| Met bewijs, verder dan de vorige stap | 93 | 47% | 70% | 3% van de verre |
| Idem, eerste versie van de regels | 905 | 21% | 59% | 15% van de verre |

- De eerste versie legde te veel verbanden. De regels zijn daarna strenger gemaakt op 240 andere redeneringen uit dezelfde
  reeks, die een model gelabeld heeft. Daar is 59% van de verre verbanden juist.
- De 31 redeneringen zijn tussendoor enkele keren bekeken. De cijfers kunnen dus iets te gunstig zijn.
- MapMe mist nog bijna alle verre verbanden. Gedeelde woorden en formules helpen niet genoeg: die verbanden waren te vaak
  fout. Meer vinden vraagt een taalmodel dat de stappen leest.
- Niet gemeten: Nederlands, Frans, Chinees en redeneringen over code.
- Opnieuw meten: `uv run python scripts/measure_links.py test.jsonl`. Tellingen: `docs/sdlc/data/verbanden-meting.json`.
