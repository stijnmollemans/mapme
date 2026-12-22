# Spec: website van MapMe
Status: IN UITVOERING op opdracht van de PO (2026-12-22: "Maak een site aan zoals AXL"). De inhoud en vorm volgen `docs/site-instructies.md`, aangeleverd door de PO. · Gebaseerd op: intent.md (APPROVED) · Datum: 2026-12-22 · Product owner: Stijn

## 1. Requirements
| ID | Requirement |
|---|---|
| W1 | Eén pagina, gericht op ontwikkelaars (opdracht PO, 2026-12-22), in het Nederlands, Engels en Frans, met dezelfde feiten in elke taal. De site spreekt de lezer aan met "u". |
| W2 | Een doorklikbaar voorbeeld bovenaan en een link naar de demo. |
| W3 | Metingen met methode. Elk cijfer uit `site/data/results.json` komt uit `scripts/site_data.py`. |
| W4 | Een deel voor AI: `llms.txt`, het schema van een trace, foutcodes en meetresultaten. |
| W5 | Wat nog niet af is, staat op de pagina. |
| W6 | Links naar code, tests, documentatie en licentie. De PO besliste op 2026-12-22 dat de repository openbaar blijft. |
| W7 | Bruikbaar vanaf 320 pixels, licht en donker, met het toetsenbord. Geen bestanden van andere servers, geen cookies, geen bezoekersmeting. |

## 2. Opbouw
Statische bestanden in `site/`, zonder bouwstap. `site/demo.html` wordt gemaakt met `scripts/build_demo.py` en staat niet in Git (7,7 MB).
Nederlandse teksten staan in `index.html`, Engels en Frans in `text.js`.

## 3. Publicatie
De workflow `site.yml` maakt de demo en zet `site/` op GitHub Pages (https://stijnmollemans.github.io/mapme/) na elke merge naar `main` die de site of de app wijzigt.

## 4. Acceptatie
`tests/test_site.py` controleert dat elke tekst in drie talen bestaat, dat de cijfers overeenkomen met de metingen, dat het schema actueel is en dat lokale links kloppen.
