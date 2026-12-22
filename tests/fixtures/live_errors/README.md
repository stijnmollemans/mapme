Echte trace van `deepseek-r1:1.5b` (MIT) uit de workflow "Live models" van 2026-12-22, met een echte fout. De vraag is
verzonnen. De redenering is juist (25,374 euro), het antwoord niet (25,424 euro, door 7,50 + 0,45 = 8,00).

`deepseek_r1_1.5b_backoff_wrong_answer.json` (zelfde model, workflow en datum): de vraag is hoelang een client in totaal
wacht bij vijf nieuwe pogingen, te beginnen met 200 ms en telkens dubbel. De som 200 + 400 + 800 + 1.600 + 3.200 is 6.200,
maar het model schrijft 5.800, in de redenering en in het antwoord.
