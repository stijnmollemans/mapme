# Spec: MapMe fase 4, herkomst van cijfers en "wat als"
Status: IN UITVOERING op opdracht van de PO (2026-12-22: "zoek online naar vergelijkbare toepassingen, zoek uit wat ze niet hebben, wat praktische usecases kunnen zijn en implementeer, test, verbeter, test opnieuw, commit zonder mijn akkoord"). De keuze van de functies is van Claude; de PO kan ze nog aanpassen of schrappen. · Gebaseerd op: intent.md (APPROVED) · Datum: 2026-12-22 · Product owner: Stijn

## 1. Vergelijkbare toepassingen
Bekeken op 2026-12-22, op basis van de publicatie of documentatie. Geen van deze toepassingen is zelf uitgeprobeerd.
"Niet vermeld" betekent dat de gelezen bron er niets over zegt, niet dat het zeker ontbreekt.

| Toepassing | Wat ze doet | Wat ze niet doet of niet vermeldt |
|---|---|---|
| [Hippo (Interactive Reasoning)](https://arxiv.org/pdf/2506.23678) | Redenering als boom; stappen wijzigen, wissen en opnieuw laten genereren | Draait via OpenAI en together.ai, dus niet lokaal; export en controle van de uitkomst niet vermeld |
| [Landscape of Thoughts](https://github.com/tmlr-group/landscape-of-thoughts) | Kaart van redeneerpaden over een hele dataset | Werkt met meerkeuzevragen en log-kansen; geen scherm om één redenering door te klikken |
| [Thought Anchors](https://arxiv.org/html/2506.19143v4) | Meet welke zin telt, door het vervolg 100 keer opnieuw te genereren | Onderzoeksopzet met zware rekentijd; eigen vragen niet vermeld |
| [LangSmith, Langfuse, Phoenix, Potato](https://www.potatoannotator.com/docs/guides/agent-evaluation-tools-compared) | Logboek en labels per stap van een AI-toepassing | Automatische controle van de redenering zelf niet vermeld (vergelijking geschreven door de makers van Potato) |

**Wat in geen van deze bronnen staat:** een lokale toepassing die voor elk cijfer in het antwoord aanwijst waar het
vandaan komt, en die een niet-technische gebruiker laat proberen wat er gebeurt als één stap anders was.

## 2. Praktische usecases
| Usecase | Voorbeeld | Functie |
|---|---|---|
| Cijfers verantwoorden aan een klant of controleur | Welk bedrag in het btw-antwoord is berekend, en welk bracht het model zelf aan? | J1, J3 |
| Een fout terugvoeren naar haar oorsprong | Het totaal klopt rekenkundig, maar steunt op een foute btw | J1 |
| Een vergeten regel vinden | De kassabon noemt 12 blikjes; de redenering gebruikt ze niet | J2 |
| Een model corrigeren en kijken of het antwoord volgt | "Op brood is het tarief 6%": komt het model dan wel juist uit? | J4 |
| Nagaan hoe stabiel een antwoord is | Vanaf stap 4 drie keer opnieuw laten redeneren | J5 |

Menselijk toezicht en logboeken worden voor hoogrisicosystemen onder bijlage III van de AI-verordening verplicht vanaf
2 december 2027 (na [Verordening (EU) 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj), gelezen via een
[samenvatting](https://dotwork.com/post/eu-ai-act-deployer-obligations), niet in het Publicatieblad zelf). MapMe kan dat
toezicht ondersteunen, maar maakt een toepassing niet conform.

## 3. Functionele requirements
| ID | Requirement |
|---|---|
| J1 | **Herkomst**: elk cijfer in het antwoord krijgt een herkomst: uit de vraag, berekend en nagerekend (in welke stap), uit een berekening die niet klopt, berekend met een foute tussenuitkomst, genoemd zonder controleerbare berekening, of alleen in het antwoord. |
| J2 | **Ongebruikt**: cijfers uit de vraag die nergens terugkomen, worden opgesomd. Dat is informatie, geen signaal. |
| J3 | **Tonen**: in de app met een link naar de stap, in Markdown en PDF, en als `figures.csv` in de CSV-export. Een cijfer dat nergens vandaan komt, geeft ook een signaal, dus ook in `mapme analyse`. |
| J4 | **Stap vervangen**: de gebruiker vervangt een stap door eigen tekst; een model in Ollama op deze computer redeneert vanaf daar verder. |
| J5 | **Opnieuw vanaf hier**: hetzelfde zonder eigen tekst, 1 tot 5 keer, om te zien of de uitkomst stabiel is. |
| J6 | **Resultaat**: elke variant is een gewone trace. MapMe toont naast de oorspronkelijke uitkomst welke uitkomsten de varianten geven. |

## 4. Niet-functionele requirements
- **Precisie boven volledigheid** (zoals fase 3): datums, wetsartikelen, nummeringen, jaartallen en kleine aantallen geven geen
  signaal, en een cijfer dat in één bewerking uit twee bekende cijfers volgt ook niet.
- **Geen oordeel**: een bekende herkomst betekent niet dat het juiste cijfer gebruikt is. De app zegt dat erbij.
- **N1**: varianten draaien alleen op Ollama op deze computer; cloudmodellen worden geweigerd, want de ruwe redenering gaat mee.
- **N3**: J1–J3 tonen alleen getallen en stapnummers. Zonder ruwe tekst is er geen herkomst.
- Het traceschema wijzigt niet. De herkomst wordt telkens opnieuw berekend.

## 5. Acceptatiecriteria
1. In de echte foute trace van DeepSeek (`tests/fixtures/live_errors/`) leidt het antwoord 25,424 terug naar de foute som 8,00.
2. Op de vier echte, met de hand nagekeken traces in `tests/fixtures/live/` is er geen vals alarm.
3. Een variant werkt met een echt Qwen3- en DeepSeek-R1-model (workflow **Live models**).

### Resultaat (2026-12-22)
Workflow **Live models**, met Qwen3 1.7B en DeepSeek-R1 1.5B in Ollama 0.40, op de kassabon uit `tests/fixtures/live/`.
Stap 7 werd vervangen door een bewust foute "correctie": 6% btw op frisdrank, terwijl de vraag 21% zegt.

| Model | Wat gebeurde er in de redenering? | Antwoord |
|---|---|---|
| Qwen3 1.7B, eerste run | Verwierp de foute correctie ("No!") en kwam op 25,37 | 25,37, juist |
| Qwen3 1.7B, tweede run | Nam de foute correctie over en kwam op 23,21 | 23,37, volgt niet uit de eigen redenering |
| DeepSeek-R1 1.5B | Nam de foute correctie over | Rekende opnieuw met 21% tot 25,374, maar gaf 23,21 |

- Eén variant zegt dus weinig; daarom kan de gebruiker er tot 5 laten draaien. Dit zijn enkele runs, geen meting.
- De tests met echte modellen vonden twee fouten die de nagebootste server niet toonde: nieuwere Ollama-versies geven
  voor DeepSeek-R1 een ander sjabloon terug, en stappen vóór de wijziging verloren hun aangepaste type en samenvatting.

## 6. Open voorstellen
- Beoordeling door een persoon (goedgekeurd of afgekeurd, naam en datum) in het rapport vastleggen: goedgekeurd door de PO en uitgewerkt in `spec-fase5.md`.
- Varianten voor gpt-oss: het Harmony-formaat vraagt een eigen aanpak en een groter model om te testen.
