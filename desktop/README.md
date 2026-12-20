# MapMe desktop

Tauri 2-app die de Python-kern als *sidecar* meelevert. Bij het starten kiest de app een vrije
poort op `127.0.0.1`, start `mapme-server serve` en toont de UI in een eigen venster. De sidecar
stopt mee met de app, ook bij een crash (`--exit-with-parent`).

## Lokaal bouwen

```bash
cd ui && npm ci && npm run build && cd ..
uv run --with pyinstaller python desktop/scripts/build_sidecar.py
cd desktop && npm ci && npx tauri build
```
Linux heeft eerst `libwebkit2gtk-4.1-dev libgtk-3-dev librsvg2-dev patchelf` nodig;
Windows heeft WebView2 (standaard in Windows 11) en de Visual Studio Build Tools nodig.

## Installers via CI

Workflow **Desktop** (`.github/workflows/desktop.yml`) bouwt Windows x64, Windows ARM64,
Linux x64 en macOS (Apple silicon). Starten via *Actions → Desktop → Run workflow*, of door
een tag `v*` te pushen. De installers staan als artefacten bij de run.

Windows ARM64: de app zelf is native ARM64; de meegeleverde Python-kern is de x64-versie en
draait via de x64-emulatie van Windows 11. Een native ARM64-kern volgt zodra er ARM64-runners
beschikbaar zijn voor deze repository.

Installers zijn nog **niet ondertekend**: Windows SmartScreen en macOS Gatekeeper tonen een
waarschuwing. Ondertekenen vraagt certificaten en is een aparte stap.
