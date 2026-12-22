# Beveiligingsbeleid / Security policy

[Nederlands](#nederlands) · [English](#english)

## Nederlands

### Een kwetsbaarheid melden

Meld een kwetsbaarheid **niet** in een openbare issue. Gebruik het
[privéformulier van GitHub](https://github.com/stijnmollemans/mapme/security/advisories/new). Alleen de beheerder leest mee.

Vermeld de versie of commit, het besturingssysteem, de stappen om het probleem na te doen en het gevolg.
Stuur geen echte persoonsgegevens of API-sleutels mee; een verzonnen voorbeeld volstaat.

### Wat u mag verwachten

- Een eerste antwoord binnen 7 dagen.
- Een beoordeling binnen 14 dagen: aanvaard of niet, en waarom.
- We streven naar een oplossing binnen 90 dagen. Daarna, of eerder in overleg, maken we de kwetsbaarheid bekend.
- Uw naam in de melding, als u dat wilt.

MapMe wordt door één persoon beheerd. Er is geen beloning voor meldingen.

### Ondersteunde versies

Er is nog geen stabiele versie. Oplossingen komen op `main` en in de volgende release.

### Wat hieronder valt

- De Python-kern en de lokale API (`src/mapme`), de webinterface (`ui/`), de desktopapp (`desktop/`) en de website (`site/`).
- Bijvoorbeeld: ruwe redeneertekst die zonder toestemming zichtbaar wordt, gegevens die de computer ongevraagd
  verlaten, of een importbestand dat code uitvoert.

### Bekende beperkingen

- De lokale API heeft geen wachtwoord. Andere programma's op dezelfde computer kunnen ze gebruiken.
- De installers zijn niet ondertekend met een certificaat van Microsoft of Apple.

## English

### Reporting a vulnerability

Please do **not** report a vulnerability in a public issue. Use
[GitHub's private form](https://github.com/stijnmollemans/mapme/security/advisories/new). Only the maintainer can read it.

Include the version or commit, your operating system, the steps to reproduce the problem and its impact.
Do not send real personal data or API keys; a made-up example is enough.

### What to expect

- A first reply within 7 days.
- An assessment within 14 days: accepted or not, and why.
- We aim for a fix within 90 days. After that, or earlier if we agree on it, we disclose the vulnerability.
- Credit in the advisory, if you want it.

MapMe is maintained by one person. There is no bug bounty.

### Supported versions

There is no stable version yet. Fixes land on `main` and in the next release.

### Scope

- The Python core and local API (`src/mapme`), the web interface (`ui/`), the desktop app (`desktop/`) and the website (`site/`).
- For example: raw reasoning text shown without consent, data leaving the computer without being asked for, or an
  imported file that runs code.

### Known limitations

- The local API has no password. Other programs on the same computer can use it.
- The installers are not signed with a Microsoft or Apple certificate.
