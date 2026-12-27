# Spec: MapMe, eenvoudige installatie en Engelse documentatie
Status: IN UITVOERING op opdracht van de PO (2026-12-27: "ja en voeg de functionaliteiten toe, waar het meest ontbreekt", op de beoordeling van 0.2.0). De uitwerking is van Claude; de PO kan ze nog aanpassen. · Gebaseerd op: intent.md (APPROVED) · Datum: 2026-12-27 · Product owner: Stijn

## 1. Wat ontbrak
| Bevinding | Aanpak |
|---|---|
| De opdrachtregel vroeg een kopie van de broncode en `uv run` in die map. | I1 |
| `mapme serve` gaf na een installatie uit de broncode een lege 404-pagina, zonder uitleg. | I2 |
| Het Python-pakket met de webinterface stond klaar, maar werd alleen bij het publiceren getest. | I3, I4 |
| De uitleg over de export en het trainen was alleen in het Nederlands. | I5 |

## 2. Functionele requirements
| ID | Requirement |
|---|---|
| I1 | **Eén opdracht** installeert `mapme` op Windows, macOS en Linux, zonder Node.js en zonder kopie van de code. |
| I2 | `mapme --version` toont de versie. `mapme serve` zegt het als de webinterface ontbreekt. |
| I3 | Het pakket voor **PyPI** bevat de webinterface en wordt gebouwd uit de tag van de gepubliceerde versie, zodat PyPI en GitHub dezelfde code hebben. |
| I4 | **CI** installeert MapMe bij elke PR zoals een gebruiker dat doet: het pakket op Linux, de broncode op Windows. |
| I5 | **Engelse documentatie** voor ontwikkelaars: beginnen, de export en een model testen. De Nederlandse versie van de laatste twee blijft in `*.nl.md`. |
| I6 | **`mapme analyse` antwoordt in het Engels**, zoals de rest van de opdrachtregel. Met `--lang nl` antwoordt het in het Nederlands, ook in csv en json. |

## 3. Buiten deze spec
- Publiceren op PyPI. Dat is openbaar en niet terug te draaien, dus dat doet de PO (zie 4).

## 4. Publiceren op PyPI
1. Eenmalig, op https://pypi.org/manage/account/publishing/: voeg een "pending publisher" voor GitHub toe met project
   `mapme`, owner `stijnmollemans`, repository `mapme`, workflow `publish.yml` en environment `pypi`. Er is geen wachtwoord of
   token nodig. PyPI reserveert de naam pas bij de eerste publicatie.
2. Per versie, na de release op GitHub: start
   [Publish on PyPI](https://github.com/stijnmollemans/mapme/actions/workflows/publish.yml) op `main` en typ de versie.
3. Vervang na de eerste publicatie `git+https://github.com/stijnmollemans/mapme` door `mapme` in de README's,
   `docs/getting-started.md`, de site en `llms.txt`. `mapme serve` werkt dan ook zonder Node.js.

## 5. Acceptatiecriteria
1. Op een computer met alleen uv en Git geven de opdrachten uit "Quick start" het signaal "expected 240".
2. Het pakket opent de webinterface na installatie buiten de map met de code.
