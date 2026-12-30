# Transformer Design Studio

This workspace contains the original Windows desktop calculator and a static web version in `web/`. The web version runs its calculations in the browser and follows the desktop layout: blue title bar, scrollable inputs on the left, and calculation tabs on the right. It can be deployed as a static Vercel project.

## Run the website locally

From the repository root, start any static file server. For example:

```powershell
python -m http.server 4173 --directory web
```

Then open `http://localhost:4173`.

## Deploy to Vercel

1. Import this repository into Vercel.
2. Leave the project root directory as the repository root.
3. The included `vercel.json` sets `web/` as the static output directory. No build command, server, environment variable, or API key is needed for the web calculator.
4. Deploy.

The website saves its input values in the current browser's local storage. It does not send design inputs to a server. “Export summary” opens the browser print dialog so a PDF can be saved.

## Desktop app

The desktop version remains in `main.py` and can be launched on Windows with `run.bat` or `python main.py` after installing `requirements.txt`.

## Scope and engineering note

The website provides input-driven electrical estimates, core and winding dimensions, losses, efficiency curves, and schematic drawings. The diagrams are conceptual and are not manufacturing drawings. Validate calculations and all electrical, thermal, insulation, mechanical, and applicable standard requirements with a qualified transformer engineer before manufacture.

## Repository hygiene

Local API credentials, the local model, generated files, and the supplied reference PDF are excluded by `.gitignore`. Configure any future online AI integration with deployment environment variables; never commit private keys.
