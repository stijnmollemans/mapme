import type { Lang } from "./i18n";

/** Built-in example: a receipt whose reasoning corrects a mistake that the answer then ignores. */
export const SAMPLE: Record<Lang, { prompt: string; text: string }> = {
  nl: {
    prompt: "Wat is het totaal van deze kassabon, met 6% en 21% btw?",
    text: `<think>
De gebruiker vraagt het totaal van een kassabon met 6% en 21% btw.

Eerst de voeding: 3 × 2,50 = 7,50 euro. De btw daarop is 7,50 × 0,06 = 0,45 euro.

Dan de frisdrank: 12 × 1,20 = 14,40 euro. De btw is 14,40 * 0,21 = 3,24 euro.

Dus het totaal is 21,90 + 0,45 + 3,24 = 25,59 euro.

Wacht, ik moet de btw op frisdrank nakijken. 14,40 × 0,21 = 3,02 euro.

Dus het totaal is 21,90 + 0,45 + 3,02 = 25,37 euro.
</think>
Het totaal is 25,59 euro.`,
  },
  en: {
    prompt: "What is the total of this receipt, with 6% and 21% VAT?",
    text: `<think>
The user wants the total of a receipt with 6% and 21% VAT.

First the food: 3 × 2.50 = 7.50 euros. The VAT on that is 7.50 × 0.06 = 0.45 euros.

Then the soft drinks: 12 × 1.20 = 14.40 euros. The VAT is 14.40 * 0.21 = 3.24 euros.

So the total is 21.90 + 0.45 + 3.24 = 25.59 euros.

Wait, I need to check the VAT on the soft drinks. 14.40 × 0.21 = 3.02 euros.

So the total is 21.90 + 0.45 + 3.02 = 25.37 euros.
</think>
The total is 25.59 euros.`,
  },
};
