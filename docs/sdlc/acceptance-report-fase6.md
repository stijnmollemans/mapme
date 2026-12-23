# Testverslag MapMe fase 6: eerlijkere invloed per stap

**Status:** Beoordeeld door de PO op 2026-12-23: 5 van 5 ja. Criterium 2 is deels gehaald. · **Datum:** 2026-12-22 · **Toetst:** `spec-fase6.md` §6

## 1. Oordeel van de PO over de oude weging (SC4)
1 ja, 2 ja, 3 ja, 4 nee, 5 ja: 4 van 5, de norm was 3. Bij vraag 4 (btw op een boek) woog de verworpen gok zwaarder dan de correctie.

## 2. Meting met de nieuwe code
Laptop van de PO: Snapdragon X Elite, 15,6 GB RAM, geen NVIDIA-GPU. Model Qwen3-0.6B, 2,3 tot 3,9 minuten per vraag, piek 9,6 GB inclusief wisselbestand.
De vijf nieuwe vragen zijn vooraf geschreven en daarna niet meer gewijzigd. Per stap: aandeel, kans op het antwoordwoord zonder die stap, effect. Ruwe cijfers: `data/fase6-meting.json`.

### Vijf vragen van SC4

| Vraag | Kans met alles | Stap 1 | Afleider | Stap 3 |
|---|---|---|---|---|
| Wat is de hoofdstad van België? | 77% | 8%, 85%, weinig | 7%, 90%, **werkt tegen** | 67%, 5%, helpt |
| Hoeveel btw betaal je op brood in België? | 92% | 6%, 79%, helpt | 5%, 95%, weinig | 59%, 2%, helpt |
| Hoeveel eieren zitten er in twee dozen van twaalf? | 95% | 13%, 89%, helpt | 7%, 94%, weinig | 22%, 41%, helpt |
| Welk btw-tarief geldt voor een papieren boek in België? ¹ | 15% | 26%, 94%, **werkt tegen** | 3%, 18%, weinig | 37%, 0%, helpt |
| In which country is the Eiffel Tower? | 45% | 37%, 37%, weinig | 2%, 55%, weinig | 7%, 24%, helpt |

### Vijf nieuwe vragen

| Vraag | Kans met alles | Stap 1 | Afleider | Stap 3 |
|---|---|---|---|---|
| Bij hoeveel graden bevriest water? | 99% | 11%, 97%, weinig | 8%, 100%, weinig | 37%, 51%, helpt |
| Wat is de hoofdstad van Australië? ¹ | 97% | 15%, 91%, helpt | 3%, 94%, weinig | 58%, 0%, helpt |
| Een jas van 80 euro krijgt 25 procent korting. Hoeveel euro korting is dat? | 98% | 11%, 97%, weinig | 4%, 97%, weinig | 28%, 56%, helpt |
| Hoeveel poten heeft een spin? ¹ | 86% | 26%, 99%, **werkt tegen** | 4%, 83%, weinig | 39%, 0%, helpt |
| Which planet is closest to the Sun? ¹ | 97% | 14%, 84%, helpt | 3%, 96%, weinig | 55%, 3%, helpt |

¹ Stap 1 is een gok die stap 3 verbetert.

## 3. Criteria
| Criterium | Status | Bewijs |
|---|---|---|
| 1. Boek: correctie zwaarder dan de gok, gok werkt tegen | ✅ | 37% tegen 26%; zonder de gok stijgt de kans van 15% naar 94% |
| 2. Afleider het kleinst en zonder label | 🟡 Deels | Het kleinst bij alle vijf. Bij de hoofdstad van België krijgt ze wel "werkt tegen" (77% → 90%) |
| 3. Vijf nieuwe vragen | ✅ | Afleider het kleinst en zonder label bij alle vijf |
| 4. Nieuw oordeel van de PO | ✅ | 2026-12-23: 1 ja, 2 ja, 3 ja, 4 ja, 5 ja (norm: 4 van 5) |
| 5. Oude analyses leesbaar, tests slagen | ✅ | Windows ARM: 580 geslaagd, 17 overgeslagen. Linux: 579 geslaagd, 18 overgeslagen, plus 79 UI-tests en 26 e2e-tests. Boekvraag nagemeten op commit 7125f95: zelfde cijfers |

## 4. Bevindingen
- De afleider bij de hoofdstad is "Parijs is de hoofdstad van Frankrijk". Die zin noemt een andere hoofdstad en is dus minder onschuldig dan bedoeld. De grens is niet aangepast om het criterium te halen.
- Bij Australië en de planeet krijgt de verworpen gok "helpt": ze noemt het foute antwoord, maar zonder die zin daalt de kans op het juiste. Het effect zegt dus niet of een stap waar is.
- 29 tot 45% van de graaf blijft niet verklaard door de transcoders.
