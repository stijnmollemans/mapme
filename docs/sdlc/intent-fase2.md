# Intent: MapMe fase 2, de interne werking van het model zichtbaar maken
Status: APPROVED (akkoord product owner 2026-12-21, PR #23) · Opsteller: Claude (voor Stijn) · Product owner: Stijn · Datum: 2026-12-21

## Probleem
Versie 1 toont de **redeneertekst** van een model als graaf. Die tekst is modeluitvoer en hoeft niet overeen te
komen met wat het model intern werkelijk doet; de disclaimer in v1 zegt dat ook. Wie een antwoord wil
verantwoorden (audit, compliance, onderzoek), wil weten welke interne "begrippen" van het model tot een
bepaald woord of getal in het antwoord hebben geleid, en of de redeneertekst daarmee strookt.

## Voor wie
Dezelfde doelgroep als v1, met nadruk op wie een antwoord inhoudelijk moet onderbouwen: onderzoekers,
ontwikkelaars en controleurs die AI-uitvoer moeten verantwoorden.

## Gewenste uitkomst
Bij een vraag aan een ondersteund open-weight model kiest de gebruiker een woord of getal in het antwoord, of
de conclusie van een redeneerstap. MapMe toont daarvoor een **attributiegraaf**: de interne kenmerken (features)
van het model die die uitvoer het sterkst beïnvloedden, met hun onderlinge invloed, doorklikbaar zoals in v1.
Waar mogelijk wordt de graaf **gekoppeld aan de redeneerstappen** van v1. Zo ziet de gebruiker of een stap in de
tekst ook intern een rol speelde. Graaf en koppeling zijn te exporteren, zoals in v1.

Technische basis: de open-source bibliotheek [`circuit-tracer`](https://pypi.org/project/circuit-tracer/)
(MIT-licentie, versie 0.5.5 van 2026-11-25). Die levert transcoders voor o.a. **Qwen3 (0.6B tot 14B)**,
**gpt-oss-20b**, Gemma-2/3 en Llama 3.x, en schrijft grafen als JSON.

## Buiten scope
- Eigen transcoders trainen voor modellen zonder kant-en-klare transcoders, zoals DeepSeek-R1 en Amazon Ergo.
  Die modellen houden in fase 2 alleen de v1-functies.
- Ingrijpen in het model (sturen, features uitschakelen).
- Gesloten modellen.

## Beperkingen
- **Hardware**: attributie vraagt veel rekenkracht. Een Qwen3-0.6B/1.7B moet op een gewone laptop kunnen
  (CPU of Apple-chip, traag mag). Grotere modellen vragen een NVIDIA-GPU met genoeg geheugen.
- **Privacy (GDPR)**: standaard lokaal. Een externe rekenserver mag alleen na expliciete toestemming, net als in v1 (N1).
- **Transparantie (EU AI Act)**: een attributiegraaf beschrijft een *vervangend model* (transcoders) dat het
  echte model benadert. MapMe moet dat en de foutmarge (het deel dat de transcoders niet verklaren) tonen.
- **Security**: geen pickle-bestanden laden. Transcoders en modellen alleen als `safetensors`; graafbestanden als JSON (N8).
- **Licenties**: `circuit-tracer` is MIT, dus compatibel met GPL-3.0. Model- en transcoderlicenties
  (bv. Gemma-voorwaarden) respecteren en tonen. Gewichten worden niet meegeleverd, maar op verzoek gedownload.
- **Installatiegrootte**: PyTorch en de modellen zijn groot. Fase 2 is een **optionele uitbreiding**, zodat de
  v1-installer klein blijft.

## Succescriteria (voorstel)
1. Voor Qwen3-1.7B en een vraag van hoogstens 64 tokens staat de attributiegraaf binnen 5 minuten op een laptop
   zonder NVIDIA-GPU, en binnen 1 minuut met een GPU van 16 GB.
2. Een graaf van `circuit-tracer` die elders gemaakt is (JSON), kan worden ingelezen en getoond zonder model of GPU.
3. Bij elke graaf staan het gebruikte model, de transcoders en de niet-verklaarde fractie. De disclaimer is aangepast.
4. Voor minstens 3 van 5 testvragen koppelt MapMe minstens één redeneerstap aan features in de graaf. Een tester
   beoordeelt die koppeling als zinvol.
5. Zonder fase 2-uitbreiding werkt v1 ongewijzigd, ook offline.

## Beslissingen product owner (2026-12-21)
- **Rekenen**: lokaal en importeren. MapMe draait de attributie lokaal (CPU, Apple-chip of NVIDIA-GPU) met
  kleine Qwen3-modellen, en kan grafen inlezen die elders met `circuit-tracer` of Neuronpedia gemaakt zijn.
  Een eigen GPU-server mag ook, maar alleen na expliciete toestemming van de gebruiker (zoals N1 in v1).
