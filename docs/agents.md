# Checking agent runs

An agent works in turns: the model reasons, calls a tool, reads the result and goes on. MapMe shows such a conversation as
one trace. You see which tool was called when, what came back, and where the figures in the answer come from.

## Try it

From a copy of the source code:

```bash
mapme analyse docs/examples/agent-run.json
```

```
docs/examples/agent-run.json: 14 stappen, 4 signalen
  stap 6: De tool gaf een fout terug
  stap 8: Herhaalt stap 4 (1 keer)
  stap 9: De tool gaf een fout terug
  antwoord: Het getal 35 staat niet in de vraag of de redenering
```

The command line answers in Dutch for now: step 6 and 9 say that a tool gave an error, step 8 repeats step 4, and the
figure 35 in the answer is not in the question, the reasoning or a tool result. The example is made up. In the app, paste the
same text under **Import trace**.

## What MapMe reads

| Source | Form |
|---|---|
| OpenAI chat, vLLM, llama.cpp, LM Studio | `{"messages": [...]}` with `tool_calls` and the role `tool` |
| Ollama | `{"messages": [...]}` with `thinking`, `tool_calls` and `tool_name` |
| Anthropic | `{"system": ..., "messages": [...]}` with `thinking`, `tool_use` and `tool_result` |
| OpenAI Responses API | A response with `output`, or a list of `function_call` and `function_call_output` |
| gpt-oss | Harmony text with `to=functions...` and `<\|call\|>` |
| Qwen, Hermes | `<tool_call>` tags in the text of a message |

A bare list of messages works too, and so does one message per line. A file can hold several conversations, for example one
per line or a batch file from OpenAI. MapMe checks each one on its own and shows it as `file.jsonl#2`. A role that MapMe does not know gives an error, so that
nothing disappears silently. These forms were built from the documentation of each provider. If a conversation of yours is
refused or looks wrong, please open an [issue](https://github.com/stijnmollemans/mapme/issues).

## What you see

- **Turns**: each turn of the model is a group that you can collapse in the graph.
- **Tool call and tool result** are steps of their own. A result points to its call, also when the model made several at once.
- **Message**: a system prompt, a follow-up question, or a reply halfway.
- **Signals**: a tool gave an error, a call has no result, or the same call gave the same result again.
- **Origin of figures**: "from a tool result", with the step. A figure that is nowhere to be found gets a signal.

## Watch out

- MapMe never runs a tool. It only reads what happened.
- A failed tool is recognised by `is_error`, by a field such as `"error"` or `"success": false`, or by text that starts with
  `Error:` or `Traceback`. An exit code alone does not count.
- **Keys and personal data.** Arguments and results often contain them. In summaries MapMe replaces what looks like a key or
  password with `***`, but that does not catch everything. Check an export before you share it.
- What if, internal influence and training files do not work for agent runs yet.
- MapMe does not judge whether the model chose the right tool.
- An export of such a run has format `mapme.trace/5`. MapMe 0.2.0 and older cannot read it.
