import type { Lang } from "./i18n";

/** Built-in example: the cost of API calls, where the reasoning corrects a mistake that the answer then ignores. */
export const SAMPLE: Record<Lang, { prompt: string; text: string }> = {
  nl: {
    prompt: "Wat kosten 40.000 API-aanroepen met elk 1.500 tokens invoer en 400 tokens uitvoer, aan 3 en 15 euro per miljoen tokens?",
    text: `<think>
De gebruiker vraagt wat 40.000 API-aanroepen kosten.

Eerst de invoer: 40.000 × 1.500 = 60.000.000 tokens, dus 60 × 3 = 180 euro.

Dan de uitvoer: 40.000 × 400 = 16.000.000 tokens, dus 16 × 15 = 250 euro.

Dus het totaal is 180 + 250 = 430 euro.

Wacht, ik moet de uitvoer nakijken. 16 × 15 = 240 euro.

Dus het totaal is 180 + 240 = 420 euro.
</think>
De aanroepen kosten 430 euro.`,
  },
  en: {
    prompt: "What do 40,000 API calls cost with 1,500 input tokens and 400 output tokens each, at 3 and 15 euros per million tokens?",
    text: `<think>
The user asks what 40,000 API calls cost.

First the input: 40,000 × 1,500 = 60,000,000 tokens, so 60 × 3 = 180 euros.

Then the output: 40,000 × 400 = 16,000,000 tokens, so 16 × 15 = 250 euros.

So the total is 180 + 250 = 430 euros.

Wait, I need to check the output again. 16 × 15 = 240 euros.

So the total is 180 + 240 = 420 euros.
</think>
The calls cost 430 euros.`,
  },
  fr: {
    prompt: "Combien coûtent 40 000 appels d'API avec chacun 1 500 tokens en entrée et 400 tokens en sortie, à 3 et 15 euros par million de tokens ?",
    text: `<think>
L'utilisateur demande ce que coûtent 40 000 appels d'API.

D'abord l'entrée : 40 000 × 1 500 = 60 000 000 tokens, donc 60 × 3 = 180 euros.

Ensuite la sortie : 40 000 × 400 = 16 000 000 tokens, donc 16 × 15 = 250 euros.

Donc le total est 180 + 250 = 430 euros.

Attendez, je dois vérifier la sortie. 16 × 15 = 240 euros.

Donc le total est 180 + 240 = 420 euros.
</think>
Les appels coûtent 430 euros.`,
  },
};
