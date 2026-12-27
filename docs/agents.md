# Gesprekken met een agent nakijken

Een agent werkt in beurten: het model redeneert, roept een tool aan, leest het resultaat en gaat verder. MapMe toont zo'n
gesprek als één trace. U ziet welke tool wanneer is aangeroepen, wat er terugkwam en waar de cijfers in het antwoord vandaan
komen.

## Proberen

```bash
uv run mapme analyse docs/examples/agent-run.json
```

```
docs/examples/agent-run.json: 14 stappen, 4 signalen
  stap 6: De tool gaf een fout terug
  stap 8: Herhaalt stap 4 (1 keer)
  stap 9: De tool gaf een fout terug
  antwoord: Het getal 35 staat niet in de vraag of de redenering
```

Het voorbeeld is zelfgemaakt. In de app plakt u dezelfde tekst onder **Trace importeren**.

## Wat MapMe leest

| Bron | Vorm |
|---|---|
| OpenAI chat, vLLM, llama.cpp, LM Studio | `{"messages": [...]}` met `tool_calls` en de rol `tool` |
| Ollama | `{"messages": [...]}` met `thinking`, `tool_calls` en `tool_name` |
| Anthropic | `{"system": ..., "messages": [...]}` met `thinking`, `tool_use` en `tool_result` |
| OpenAI Responses API | Een antwoord met `output`, of een lijst van `function_call` en `function_call_output` |
| gpt-oss | Harmony-tekst met `to=functions...` en `<\|call\|>` |
| Qwen, Hermes | `<tool_call>`-tags in de tekst van een bericht |

Een kale lijst berichten en één bericht per regel werken ook. Een bestand is één gesprek. Een rol die MapMe niet kent geeft
een fout, zodat er niets stil wegvalt.

## Wat u ziet

- **Beurten**: elke beurt van het model is een groep, die u in de graaf kunt inklappen.
- **Toolaanroep en toolresultaat** zijn eigen stappen. Een resultaat verwijst naar zijn aanroep, ook als het model er meer
  tegelijk deed.
- **Bericht**: een systeemprompt, een vervolgvraag of een tussentijds antwoord.
- **Signalen**: een tool gaf een fout, een aanroep heeft geen resultaat, of dezelfde aanroep gaf nog eens hetzelfde.
- **Herkomst van cijfers**: "uit een toolresultaat", met de stap. Een cijfer dat nergens voorkomt, krijgt een signaal.

## Let op

- MapMe voert nooit een tool uit. Het leest alleen wat er gebeurd is.
- Een toolfout wordt herkend aan `is_error`, aan een veld zoals `"error"` of `"success": false`, of aan een tekst die begint met
  `Error:` of `Traceback`. Een afsluitcode alleen telt niet.
- **Sleutels en persoonsgegevens.** Argumenten en resultaten bevatten die vaak. In samenvattingen vervangt MapMe wat op een
  sleutel of wachtwoord lijkt door `***`, maar dat vangt niet alles. Kijk een export na voor u ze deelt.
- "Wat als", interne invloed en trainingsbestanden werken nog niet voor een gesprek met een agent.
- MapMe beoordeelt niet of het model de juiste tool koos.
- Een export van zo'n gesprek heeft formaat `mapme.trace/5`. MapMe 0.2.0 en ouder kan die niet inlezen.
