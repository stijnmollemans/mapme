# Instructies voor het bouwen en herschrijven van de site

## Doel

- Een bezoeker begrijpt binnen tien seconden wat het is, voor wie en wat hij ermee kan.
- Schrijf voor twee lezers: de investeerder (is dit de moeite waard?) en de ontwikkelaar (werkt het, en hoe begin ik?).

## Taal

- Schrijf zoals je het aan iemand aan tafel zou uitleggen. Recht toe recht aan.
- Eén gedachte per zin. Gewone werkwoorden: "is", "heeft", "doet".
- Titels zijn kort en zeggen waar het over gaat.
  - Fout: "Wat AXL voor u doet, in gewone woorden"
  - Goed: "Wat AXL kan betekenen"
- Kondig niet aan dat iets eenvoudig of duidelijk is. Schrijf het gewoon eenvoudig.
- Leg een vakterm uit bij het eerste gebruik, of laat hem weg.
- Kies "je" of "u" en houd dat overal vol.
- Schrijf elke taal apart, zoals een moedertaalspreker. Vertaal niet woord voor woord. De feiten zijn in alle talen dezelfde.

## Vermijd AI-taal

Zie ook Wikipedia, "Signs of AI writing".

- Reclamewoorden: baanbrekend, naadloos, krachtig, revolutionair, cruciaal, moeiteloos, "in een wereld waarin".
- "Niet alleen X, maar ook Y" en "Het is geen X, het is Y".
- Telkens drie dingen op een rij omdat het mooi klinkt.
- Zinnen die eindigen op een vage les: "...en benadrukt zo het belang van...".
- Vage bronnen: "experts zeggen", "studies tonen aan".
- Een samenvatting of slogan aan het einde van elk blok.
- Veel gedachtestreepjes, vetgedrukte woorden, emoji's en Elk Woord Met Een Hoofdletter.
- Steeds een ander woord voor hetzelfde ding.

## Voor de investeerder

- Welk probleem, voor wie, en wat het in tijd of geld scheelt.
- Wat er vandaag werkt, met gemeten cijfers en hoe ze gemeten zijn.
- Waarin het verschilt van wat al bestaat.
- Wat nog niet af is. Zeg dat eerlijk, met de volgende stap.
- Verzin nooit klanten, citaten, cijfers of partners.

## Voor de ontwikkelaar

- Een werkend voorbeeld van enkele regels, bovenaan en te kopiëren.
- Links naar code, documentatie, tests, licentie en bekende beperkingen.

## Vormgeving

- Eén boodschap per blok, veel witruimte, leesbare letters, weinig kleuren.
- Toon echte schermen, voorbeelden en grafieken. Geen stockfoto's of decoratieve iconen.
- Vermijd het standaard AI-uiterlijk: paarse kleurovergangen, rijen identieke kaartjes, een icoon boven elke titel.
- Eén duidelijke knop per blok. Snel, goed op een telefoon, licht en donker, bruikbaar met het toetsenbord.

## Onderhoud

- Verandert het product, pas dan in dezelfde ronde de site aan, in alle talen.
- Haal weg wat niet meer klopt. Kijk elk cijfer en elke link na.

## Controle voor publicatie

1. Lees elke zin hardop. Zou je het zo zeggen? Zo niet, herschrijf.
2. Kan een zin weg zonder dat er iets verloren gaat? Schrap hem.
3. Klopt elke bewering, en staat de bron erbij?
4. Vergelijk alle talen en bekijk de pagina op telefoon en computer.

## Voorbeeld: het project AXL

Bekijk hoe dit project zijn site opdeelt: één deel voor mensen, en aparte bestanden die een AI rechtstreeks kan lezen. De teksten op de AXL-site werden op 22 december 2026 nog herschreven. Gebruik dus vooral de opbouw als voorbeeld.

Voor mensen:

- Site (NL, EN, FR): https://stijnmollemans.github.io/axl/?lang=nl
- Code: https://github.com/stijnmollemans/axl
- Snel beginnen: https://github.com/stijnmollemans/axl/blob/main/docs/quickstart.md

Voor AI:

- Overzicht: https://stijnmollemans.github.io/axl/llms.txt
- Volledige tekst: https://stijnmollemans.github.io/axl/llms-full.txt
- Korte uitleg die een model de taal leert: https://stijnmollemans.github.io/axl/primer.txt
- Formaat van een bericht: https://stijnmollemans.github.io/axl/axl.schema.json
- Foutcodes en wat je dan doet: https://stijnmollemans.github.io/axl/errors.json

Bewijs en cijfers:

- Metingen: https://stijnmollemans.github.io/axl/results.json
- Geteste scenario's: https://stijnmollemans.github.io/axl/scenarios.json
- Resultaten per AI-model: https://stijnmollemans.github.io/axl/models.json

Afspraken in de code:

- Werkregels voor AI: https://github.com/stijnmollemans/axl/blob/main/AGENTS.md

## Opdracht

Werk op dezelfde domeinen verder met je eigen site en project:

1. Site voor mensen: herschrijf en ontwerp ze volgens de instructies hierboven.
2. Deel voor AI: maak een llms.txt met wat het project is, wat het kan, wat het niet kan en links naar de rest. Voeg een schema en foutcodes toe als je project die heeft.
3. Bewijs: publiceer je eigen metingen en tests, met de methode erbij.
4. Werkregels: zet deze instructies in CLAUDE.md of AGENTS.md van je eigen project, zodat elke volgende sessie ze volgt.
5. Onderhoud: pas de site en de AI-bestanden aan bij elke verdere ontwikkeling.

Neem de opbouw over, niet de teksten, cijfers of beweringen van AXL. Gebruik alleen feiten uit je eigen project. Verander niets aan de AXL-site of de AXL-code.
