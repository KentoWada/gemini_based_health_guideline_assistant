# Gemini-based Health Guideline Assistant

Student prototype (decision support only, not for patient care). It answers questions from the Uganda Clinical Guidelines 2023 (UCG) and can scan a simulated patient description for red-flag danger signs, showing the guideline quote/source.

## Project structure

- Backend (Flask, repo root): `server.py`, `core.py`, `answer.py`, `check.py`, `retrieval.py`, `ingest.py`, `chunker.py`, `embed.py`
- Frontend (Vite + TypeScript): `web_front/`

The frontend calls the backend API at `http://127.0.0.1:5000`.

## Backend setup (required for full testing)

Prereqs: Python 3.12+, a Gemini API key, and the built guideline data.

```bash
python -m venv .venv
source .venv/bin/activate        # fish: source .venv/bin/activate.fish
pip install -r requirements.txt
```

Build the local data artifacts once (requires `data/uganda_clinical_guidelines_2023.pdf`):

```bash
python ingest.py
python chunker.py
python embed.py
```

Set the Gemini API key in the same terminal where you run Flask (backend only; do **not** put it in frontend code):

```bash
export GEMINI_API_KEY=your_key_here
# fish: set -x GEMINI_API_KEY "your_key_here"
```

Start the backend:

```bash
flask --app server run
```

Backend runs on `http://127.0.0.1:5000`.

Quick check:

```bash
curl http://127.0.0.1:5000/ping
```

## Frontend setup (what to run)

Prereqs: Node.js + npm.

In a separate terminal:

```bash
cd web_front
npm install
npm run dev
```

Open the URL shown by Vite: `http://localhost:5173`.

### Frontend notes

- Use `http://localhost:5173` (port `5173` is required because backend CORS allows only `http://localhost:5173` and `http://127.0.0.1:5173`).
- The backend must be running for Ask/Red-flag API calls to work.
- If the backend is down or slow, the frontend shows an error/loading state (backend responses can take a while).
- Red-flag check is for **simulated descriptions only**. Do not enter real patient names or identifiable information.

## What to test

- **Ask** page (`/`): ask a UCG question, confirm answer + quote + citation/source are shown; try an empty submit and a refused/out-of-scope question.
- **Red-flag check** (`/check.html`): paste a simulated description, confirm flagged signs/highlights/sections searched are shown; try an empty submit.
- **About** page (`/about.html`): static info page.

## Useful frontend commands

```bash
cd web_front
npm run dev      # start dev server (port 5173)
npm run build    # typecheck + production build
npm run preview  # preview production build
```
