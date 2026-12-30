# BESS Market Hub (v2.1)

Automated global utility-scale & C&I BESS deal tracker, regulatory radar, European day-ahead spread monitor, financial benchmark tool, and article drafter.

## Quick Setup (New GitHub Repository)

1. **Create a new GitHub repo** (e.g., `BESS-Hub-v2`). Keep it **Public** if you want unlimited free GitHub Actions minutes and free GitHub Pages hosting.
2. **Push these files** (make sure the hidden `.github/workflows/daily_bess.yml` file is included):
   ```bash
   git init -b main
   git add .
   git commit -m "Initial BESS Market Hub v2"
   git remote add origin https://github.com/<YOUR_USERNAME>/<YOUR_REPO>.git
   git push -u origin main
   ```
3. **Add GitHub Secrets** (`Settings -> Secrets and variables -> Actions -> Secrets`):
   - `GEMINI_API_KEY` — from Google AI Studio (`aistudio.google.com`, no billing project)
   - `OPENROUTER_API_KEY` — from OpenRouter (`openrouter.ai/keys`) — uses **`:free` models only**
   - `GROQ_API_KEY` *(optional)* — only used if you also set the repo Variable `ENABLE_GROQ=1`
4. **Optional GitHub Variables** (`Settings -> Secrets and variables -> Actions -> Variables`):
   - `ENABLE_GROQ` (`0` default; set `1` only if you want Groq enabled)
   - `BACKFILL_BATCHES` (`2` default)
   - `BACKFILL_SIZE` (`25` default)
5. **Enable GitHub Pages** (`Settings -> Pages -> Source`): select **GitHub Actions**.
6. **Run your first scan** (`Actions -> Daily BESS scan -> Run workflow`).

Your live dashboard will appear at: `https://<YOUR_USERNAME>.github.io/<YOUR_REPO>/`

## Local Testing & Article Drafting

```bash
pip install -r requirements.txt
cp .env.example .env      # fill in GEMINI_API_KEY and OPENROUTER_API_KEY
python -m unittest discover -s tests
python src/dedupe.py      # clean & regenerate Excel tracker
python src/main.py        # run daily scan
python src/write.py "Italy"   # draft a .docx market article into ./articles
python -m http.server -d docs # preview dashboard at http://localhost:8000
```

## Key Data & Reliability Safeguards in v2
- **Free-tier safety:** OpenRouter fallback enforces `:free`-only slugs (`openrouter/free` + vetted `:free` list) so paid credits are never billed unexpectedly. Check `https://openrouter.ai/collections/free-models` periodically if a slug rotates out.
- **Unit-bug protection:** Auto-catches and divides by 1,000 when `mwh >= 1,000,000` (or `mwh / mw >= 500`), preventing GWh-to-kWh 1,000x KPI inflation.
- **Scope separation:** Distinguishes `Single Project` from `Portfolio / Auction Total` so national targets and auction aggregates don't skew KPI cards or developer charts (toggle available in UI).
- **Non-blocking CI:** Every workflow stage runs with `continue-on-error: true` and `git pull --rebase --autostash` so a single API quota hiccup never kills the commit or Pages deploy.
- **Cache-safe dashboard:** `docs/sw.js` (v21) purges old caches and fetches `data/*.json` with `cache: "no-store"`.
