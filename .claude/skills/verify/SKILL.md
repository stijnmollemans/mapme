---
name: verify
description: Run build, tests and lint for MapMe and report the exact result before calling any work done.
---

# /verify

1. Lees in `CLAUDE.md` welke commando's voor build, tests en lint gelden.
2. Draai ze in die volgorde. Stop bij de eerste fout en toon de relevante uitvoer.
3. Meld het resultaat letterlijk: aantal tests geslaagd/gefaald, lintfouten, buildstatus.
4. Controleer dat `intent.md` en `spec.md` een `Status:`-regel hebben en meld welke stap van `plan.md` actief is.

Meld werk nooit als klaar zonder groene run.
