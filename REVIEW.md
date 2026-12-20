# REVIEW.md

Reviewbeleid voor elke PR. Claude reviewt en wordt gereviewd; **alleen een menselijke code owner keurt goed en merget.**

## Risiconiveau (vermeld in de PR-beschrijving)
| Niveau | Voorbeelden | Menselijke review |
|---|---|---|
| Exploratie | prototypes, spikes, docs | steekproef |
| Routine | features binnen een goedgekeurde spec | volledige PR-review |
| Kritiek | export van gebruikersdata, model-downloads, security, CI/CD | volledige review + tweede reviewer of expliciete sign-off |

## Reviewpasses
1. **Correctheid**: doet de code wat `spec.md`/`plan.md` vraagt? Tests dekken het gedrag?
2. **Security**: geen secrets, geen onveilige deserialisatie van modelbestanden (bv. pickle), invoer gevalideerd.
3. **Privacy/compliance**: GDPR (dataminimalisatie, lokale verwerking, geen ongevraagde telemetrie);
   transparantie in lijn met de EU AI Act waar relevant.
4. **Traceerbaarheid**: PR verwijst naar intent/spec; commits volgen Conventional Commits.

## Niet goedkeuren als
- `/verify` niet groen is.
- Een bestaande test is aangepast om een fix te laten slagen.
- De wijziging buiten de scope van de gekoppelde spec valt.
