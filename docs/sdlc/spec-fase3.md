# Spec: MapMe fase 3, signalen en gebruiksgemak
Status: IN UITVOERING op opdracht van de PO (2026-12-22: "herbekijk alles, evalueer, zoek nieuwe functies, implementeer en voer uit"). De keuze van de functies is van Claude; de PO kan ze nog aanpassen of schrappen. · Gebaseerd op: intent.md (APPROVED) · Datum: 2026-12-22 · Product owner: Stijn

## 1. Aanleiding: evaluatie van fase 1 en 2
Alle bestaande tests waren groen. Een praktijktest met een kassabon (6% en 21% btw) toonde toch dit:

| Bevinding | Gevolg | Aanpak |
|---|---|---|
| MapMe toont stappen, maar zegt niet **waar** het misgaat. Een rekenfout en een antwoord dat de eigen correctie negeert, bleven onopgemerkt. | Succescriterium 2 uit `intent.md` steunt volledig op de lezer | H1–H4 |
| Samenvattingen kapten woorden af ("Some" werd "Me"); tussenstappen kregen het type Conclusie | Verkeerde graaf | Hersteld in PR 39 |
| `mapme convert` weigerde eigen exports en crashte op PowerShell-bestanden | Geen automatisering mogelijk | Hersteld in PR 39, uitgebreid met H5 |
| Stapinvloed ontbrak in Markdown en PDF (fase 2, G8) | Onvolledig rapport | Hersteld in PR 39 |
| Plaats in de trace en tokenaantal (F6) ontbraken in het detailpaneel, hoewel het testverslag F6 op ✅ zette | F6 onvolledig | H7 |
| Na herladen van de pagina waren alle traces onbereikbaar | Werk kwijt | H6 |
| Een run was niet te stoppen | Het model blijft rekenen | H8 |
| Model-geassisteerde samenvattingen (`spec.md` §5, modus 2) bestaan in de code, maar zijn nergens te kiezen | Optioneel deel niet bruikbaar | H10 |

## 2. Functionele requirements
| ID | Requirement |
|---|---|
| H1 | **Rekencontrole**: MapMe rekent berekeningen in de redenering na (`+ − × ÷`, procenten, NL- en EN-notatie, afronding) en meldt wat niet klopt, met de verwachte waarde. |
| H2 | **Antwoordcontrole**: een signaal als de uitkomst van de laatste conclusie niet in het antwoord staat, en als een eerdere conclusie na een correctie herzien is. |
| H3 | **Verloop**: een signaal bij herhaalde stappen (lus), een redenering die op een correctie of zijspoor eindigt, en een ontbrekend antwoord. |
| H4 | **Tonen**: signalen staan boven de graaf (klik gaat naar de stap), als ⚠ in graaf en lijst, in het detailpaneel, en in Markdown en PDF. |
| H5 | **Batch**: `mapme analyse <bestanden of mappen>` controleert veel traces tegelijk, met uitvoer als tekst, CSV (Excel) of JSON. `--fail-on-signals` geeft afsluitcode 3 voor scripts. |
| H6 | **Eerdere traces**: traces in het geheugen van de lokale server heropenen of wissen. |
| H7 | **Zoeken en filteren** op tekst, staptype, signaal en notitie; plaats en geschat tokenaantal per stap. |
| H8 | **Stoppen**: een lopende run afbreken sluit ook de verbinding met het model. |
| H9 | **Antwoord narekenen**: H1 geldt ook voor de antwoordtekst, ook als er geen redenering is. Zo'n signaal hoort bij het antwoord en niet bij een stap. |
| H10 | **Samenvattingen door een model**: op verzoek herschrijft een model in Ollama op deze computer de samenvattingen, met voortgang, stopknop en een knop om de standaard terug te zetten. Mislukt een stap, of noemt het model een getal dat niet in de stap staat, dan blijft daar de standaardsamenvatting staan. Een andere server of een cloudmodel van Ollama wordt geweigerd, want de ruwe tekst gaat naar het model (N1, N3). |
| H11 | **Meermaals draaien**: dezelfde vraag 1 tot 5 keer na elkaar stellen. MapMe leest de uitkomst uit elk antwoord en groepeert gelijke uitkomsten. Is een uitkomst niet betrouwbaar te bepalen, dan zegt MapMe dat. |

## 3. Niet-functionele requirements
- **Precisie boven volledigheid**: bij twijfel geen signaal. Een berekening wordt alleen gemeld als geen enkele lezing van de getallen klopt (`1.200` is 1200 of 1,2). Berekeningen met haakjes, onbekenden, machten of eenheden worden overgeslagen.
- **Geen oordeel**: MapMe vermeldt overal dat geen signaal niet betekent dat alles klopt.
- **N3**: een signaal bevat alleen stapnummers en berekeningen die uit getallen en operatoren zijn opgebouwd, nooit zinnen uit de ruwe tekst. Zoeken werkt op samenvattingen en notities.
- **N1 en GDPR**: alles lokaal en zonder model. Eerdere traces staan alleen in het geheugen; wissen verwijdert ook de ruwe tekst en gekoppelde grafen.
- **Robuust**: vaste regels zonder `eval`; vijandige invoer van 200.000 tekens blijft binnen seconden.

## 4. Datamodel
Het traceschema wijzigt niet. Signalen worden telkens opnieuw berekend, ook na een typecorrectie. Bij een import zonder ruwe tekst zijn alleen de samenvattingen te controleren; MapMe zegt dat erbij.

## 5. Acceptatiecriteria
1. De kassabontest wijst de foute stap en het afwijkende antwoord aan; dezelfde trace zonder fout geeft geen signaal.
2. Bestaande tests blijven ongewijzigd groen.
3. Een run met echte modellen via Ollama (workflow **Live models**) levert traces op waarvan elk rekensignaal met de hand is nagekeken.

### Resultaat (2026-12-22)
Workflow **Live models** op een GitHub-runner zonder GPU, 4 vragen per model:

| Model | Stappen per vraag | Duur per vraag | Rekensignalen |
|---|---|---|---|
| DeepSeek-R1 1.5B | 6–9 | 5–25 s | 0, terecht |
| Qwen3 1.7B | 13–72 | 14–102 s | 0, terecht |

- MapMe rekende 74 berekeningen na. Alle antwoorden waren juist en er was geen vals rekenalarm.
- Het signaal "later herzien" gaf eerst 17 keer vals alarm, bij opgaven met meerdere deeluitkomsten. De regel vergelijkt
  nu alleen conclusies over hetzelfde onderwerp, en negeert een uitkomst die na de correctie nog gebruikt wordt (gevonden
  in een tweede run). Vier van deze traces staan als vaste test in `tests/fixtures/live/`.
- Een fout die in een echte trace wordt ingeplant, wordt gevonden (test).
- Beperking: met 8 traces is dit een eerste indicatie, geen meting van hoe vaak MapMe een fout mist.

- In een latere run redeneerde DeepSeek juist (25,374 euro), maar antwoordde het 25,424 euro door 7,50 + 0,45 = 8,00.
  De antwoordcontrole (H2) zag het verschil, maar niet de oorzaak. Daarom is H9 toegevoegd. De trace staat als vaste
  test in `tests/fixtures/live_errors/`.
- **Samenvattingen door een model (H10)**: Qwen3 1.7B herschreef de 13 teststappen vlot (30 s) en grotendeels juist.
  DeepSeek-R1 1.5B was traag (4,5 minuten) en draaide de betekenis soms om ("subtracting the tax" waar de stap de btw
  optelt). De controle op verzonnen bedragen vangt dat niet. Daarom blijft de standaardsamenvatting de standaard en
  waarschuwt de app voor kleine modellen.

## 6. Open voorstellen
- De meerderheid van meerdere runs automatisch als antwoord voorstellen (nu bewust niet: een meerderheid kan fout zijn).
