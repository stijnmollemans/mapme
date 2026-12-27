# Spec: echte verbanden tussen stappen
Status: IN UITVOERING op opdracht van de PO (2026-12-27: "ja en voeg de functionaliteiten toe, waar het meest ontbreekt", als antwoord op onder meer "echte verbanden tussen stappen"). De uitwerking is van Claude; de PO kan ze nog aanpassen of schrappen. · Gebaseerd op: intent.md (APPROVED), spec.md F5, onafhankelijke beoordeling van 0.2.0 · Datum: 2026-12-27 · Product owner: Stijn

## 1. Aanleiding
In de negen echte redeneringen van de beoordeling wezen 210 van de 211 relaties naar de vorige stap. Het diagram was dus
een ketting en voegde weinig toe aan de lijst. Bovendien stond er "volgt uit" waar enkel de volgorde vaststond.

## 2. Functionele requirements
| ID | Requirement |
|---|---|
| V1 | **Verband op basis van bewijs**: een stap verwijst naar elke eerdere stap waarvan ze aantoonbaar iets gebruikt. Bewijs is een overgenomen cijfer, een overgenomen naam (variabele of code) of een uitdrukkelijke verwijzing ("stap 2"). |
| V2 | **Meer dan één**: een stap kan op meerdere stappen steunen. Een som van twee tussenuitkomsten verwijst naar allebei. |
| V3 | **Zelfde uitkomst**: berekent een stap opnieuw een uitkomst van een eerdere stap, dan heet dat "controleert" en niet "volgt uit". |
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

## 4. Beperkingen
- Een gedeeld cijfer is een sterke aanwijzing, geen bewijs dat het model er intern op steunde.
- Gehele getallen tot en met 12 en cijfers uit de vraag tellen niet als bewijs over een grotere afstand; ze komen te vaak toevallig terug.
- Een verband dat alleen in de betekenis zit, zonder gedeeld cijfer, naam of verwijzing, wordt niet gevonden.

## 5. Acceptatiecriteria
1. In de kassabon van DeepSeek steunt het totaal op de twee subtotalen (stap 4 en 8), en niet enkel op de vorige stap.
2. De precisie en volledigheid zijn gemeten op redeneringen die iemand anders met de hand labelde, met de uitkomst in dit document.
3. Alle bestaande tests slagen ongewijzigd.
