# Spec: MapMe, herwerkte interface
Status: IN UITVOERING op opdracht van de PO (2026-12-22: "herwerk de interface, maak die meer gebruiksvriendelijk en visueel aantrekkelijk en overzichtelijk"). De ontwerpkeuzes zijn van Claude; de PO kan ze nog aanpassen. · Gebaseerd op: intent.md (APPROVED) · Datum: 2026-12-22 · Product owner: Stijn

## 1. Aanleiding
| Bevinding in de vorige interface | Aanpak |
|---|---|
| Vraag, meldingen, graaf en antwoord staan onder elkaar. Het antwoord staat onder de graaf, buiten beeld. | U1, U2 |
| De invoerformulieren blijven na het inlezen de bovenste helft van het scherm vullen. | U3 |
| Een nieuwe gebruiker ziet zeven technische velden en geen voorbeeld. | U4, U5 |
| De kleuren van de staptypes worden nergens uitgelegd. | U6 |
| In- en uitzoomen kan alleen met het muiswiel. | U7 |
| Vijf exportlinks en een selectievakje staan altijd in beeld. | U8 |
| Knoppen en velden hebben de standaardstijl van de browser. | U9 |

## 2. Functionele requirements
| ID | Requirement |
|---|---|
| U1 | **Werkruimte in drie kolommen**: links het antwoord, de signalen en de vergelijking van runs; in het midden de graaf of lijst; rechts de gekozen stap. Op smallere schermen schuiven de kolommen onder elkaar. |
| U2 | De **vraag** is de titel van de analyse, met het model en het aantal stappen eronder. |
| U3 | De invoer klapt dicht zodra een analyse open is. **Nieuwe analyse** opent ze weer. Bij meerdere runs blijft ze open tot de laatste run klaar is, zodat stoppen mogelijk blijft. |
| U4 | Het startscherm toont alleen de vraag en het model. Server, bron, redeneren en aantal keer staan onder **Meer opties**. Een waarschuwing over een externe server staat altijd in beeld (N1). |
| U5 | **Voorbeeld bekijken** opent een ingebouwd voorbeeld met een rekenfout (sinds spec-export.md: de kost van API-aanroepen), zonder model. |
| U6 | De **legenda** toont elk aanwezig staptype met kleur, naam en aantal. Een klik filtert op dat type. |
| U7 | Knoppen voor **inzoomen, uitzoomen en passend maken**; **vorige en volgende stap** in het detailpaneel. |
| U8 | De exports staan in één menu, samen met de keuze om ruwe tekst mee te nemen en de waarschuwing daarbij. |
| U9 | Eén vormentaal voor knoppen, velden, panelen en kleuren, zonder externe lettertypes of bestanden. |
| U10 | In een lange trace komt een gekozen stap **leesbaar dichtbij**. Een notitie toevoegen verandert het beeld niet meer. |
| U11 | Het **logo van de PO staat als vaag watermerk** achter de applicatie, de demo en het opstartscherm van de desktopapp, zoals op de site (opdracht PO, 2026-12-22). Het ligt achter de inhoud, vangt geen klikken op en wordt niet afgedrukt. |

## 3. Wat niet verandert
- N1 en N3: dezelfde toestemmingen en waarschuwingen; ruwe tekst blijft standaard verborgen.
- De disclaimer blijft zichtbaar, voortaan alleen in de gekozen taal.
- Het spindiagram (PO-beslissing), de API, het datamodel en de exports.
- N5: alles blijft met het toetsenbord bedienbaar en past op 320 px.

## 4. Acceptatiecriteria
1. Op een scherm van 1440 × 900 zijn vraag, antwoord, signalen, graaf en gekozen stap samen zichtbaar zonder te scrollen.
2. Alle bestaande controles blijven gelden. In bestaande tests verandert alleen de weg naar een knop (een menu of
   paneel eerst openen), nooit wat ze controleren.
3. Tekst en bediening halen een contrast van minstens 4,5:1.
