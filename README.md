# Energy Daily

Daily global + Africa energy news -> AI editor -> Microsoft Teams cards + public web edition (GitHub Pages).

## 1. Test locally (10 minutes)
```bash
pip install -r requirements.txt
cp .env.example .env          # then fill in the keys below
python main.py --sample --no-teams   # no network, no keys: checks layout + card JSON
python main.py --demo --no-teams     # real feeds, no AI key
python main.py --list-gemini-models  # shows the free model IDs your key can use
python main.py --no-teams            # real feeds + AI summaries, web page only
python main.py                       # everything, posts to Teams
```
Open `docs/index.html` in a browser to see the report. Teams payloads are saved in `out/teams_cards.json`.

## 2. Free AI key (testing)
1. Go to https://aistudio.google.com/apikey and create a key. Put it in `.env` as `GEMINI_API_KEY`.
2. Run `python main.py --list-gemini-models`, pick a Flash / Flash-Lite model, set `GEMINI_MODEL`.
Later, to switch to Claude: set `AI_PROVIDER=claude` and `ANTHROPIC_API_KEY`. Nothing else changes.

## 3. Teams webhook
In Teams: channel -> ... -> Workflows -> "Post to a channel when a webhook request is received" -> choose the
channel -> copy the URL into `TEAMS_WEBHOOK_URL`.

## 4. Deploy on GitHub
1. Push this folder to a GitHub repo (public repo = free GitHub Pages).
2. Settings -> Secrets and variables -> Actions -> Secrets: `GEMINI_API_KEY`, `TEAMS_WEBHOOK_URL` (later `ANTHROPIC_API_KEY`).
   Variables: `AI_PROVIDER`, `GEMINI_MODEL`, `PUBLIC_BASE_URL`.
3. Settings -> Pages -> Deploy from branch -> `main` / `/docs`.
4. Actions -> Energy Daily -> Run workflow (manual test). It then runs daily at 06:00 Lagos time.

## Tuning
Everything editable is in `config.py`: feeds, Africa keywords, number of stories, 24h window.
Feeds that fail are logged and skipped; a failed run posts a warning card to Teams.
# Energy-digest
