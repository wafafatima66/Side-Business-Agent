# Side Business Backstage

A multi-agent content and growth platform that runs four real side businesses: you press a button and it drafts the content; by itself it collects analytics every day and turns a weekly check of each business into a to-do list.

Built with **LangGraph**, **FastAPI**, **OpenRouter** (free cloud models; Ollama, the Claude API and AWS Bedrock are one setting away) and a **Next.js** dashboard. Designed for AWS, runs locally with Docker.

## What it does

| Business | Agent | What happens |
|---|---|---|
| Code Craft Space | Blog | SEO blog draft on request; you review it, press Publish, and it is committed to the site's GitHub repo |
| Product Shelf | Instagram | 1080×1080 infographic + SEO caption on request, in 8 ready-made designs you can switch between (`backend/app/templates.py`) |
| Fun Factory | Video | Short animated MP4s with sound, made by Claude with the animate skill (source in `pieces/`). **Create video** copies the request and opens the Claude chat set as `NEXT_PUBLIC_CLAUDE_CHAT` in `frontend/.env.local` |
| Patchlet | Blog | Blog draft on request, published to the site with a commit when you click **Publish to site** |
| All | Analytics | Automatic, daily: Google Analytics, Search Console, Instagram, Play installs, website health |
| All | Strategy | Reads the numbers and suggests next week's topics |
| All | Business Review | Automatic, weekly: what's broken or missing on each site, blog and Play listing, as a to-do list |

## Architecture

```mermaid
flowchart LR
    UI[Next.js dashboard] --> API[FastAPI]
    SCHED[Scheduler] --> API
    API --> G{LangGraph router}
    G --> IG[Instagram Agent]
    G --> BLOG[Blog Agent]
    G --> VID[Video Agent]
    G --> AN[Analytics Agent]
    G --> ST[Strategy Agent]
    IG & BLOG & VID & AN & ST --> J[LLM judge]
    J --> DB[(Postgres + pgvector)]
```

**Design choices**

- **Skills as system prompts.** Each agent follows a reusable instruction file (`backend/app/skills/*/SKILL.md`), with a small adapter for running headless.
- **Model routing.** Every call goes through a "fast" or "smart" tier. One switch (`LLM_PROVIDER`) moves them all between OpenRouter (free models, the default), Ollama (free, local), the Anthropic API and AWS Bedrock.
- **Prompt caching.** On Claude, the skill text is cached, so repeat runs pay about 5% for it.
- **Cost tracking.** Every run records tokens, latency and USD cost; the dashboard shows monthly spend per agent.
- **Human in the loop.** Content is only made when you press a button, and nothing is published until you approve it.
- **Checks without a model.** Analytics and to-dos come from plain code reading real pages, so they are free and can't be made up. If the laptop was off, due checks run when the backend starts.

## Run it on your laptop

**First: an OpenRouter key** (free, no credits needed). Create one at https://openrouter.ai and put it in `.env` as `OPENROUTER_API_KEY`. Free models allow about 50 requests a day; if the main one is busy, the app tries `OPENROUTER_MODEL_BACKUP`.

**Or run offline with Ollama:** set `LLM_PROVIDER=ollama`. Install it from https://ollama.com/download, then get the model (about 4.7 GB):

```bash
ollama pull qwen2.5:7b
```

Without a GPU, expect an Instagram run to take many minutes. If memory is short, pull `qwen2.5:3b` and set `OLLAMA_MODEL_FAST` and `OLLAMA_MODEL_SMART` to it in `.env`: faster, but weaker drafts.

**Option A: Docker** (Postgres + pgvector, closest to production)

```bash
cp .env.example .env        # then add your OpenRouter key
docker compose up --build
```

**Option B: no Docker** (SQLite)

```bash
cp .env.example .env
cd backend
python -m venv .venv
.venv\Scripts\activate      # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
playwright install chromium
uvicorn app.main:app --reload --port 8000

# in a second terminal
cd frontend
npm install
npm run dev
```

Code Craft Space reads its blog posts and sends contact messages through an API: see `docs/website-api.md`.

Open http://localhost:3000. To fill in the analytics, follow the steps on the Connections page (read-only keys, added once). Search Console uses your own Google sign-in: save the OAuth client as `backend/data/google-oauth-client.json`, then press Sign in with Google. Each to-do has a ready-made prompt to paste into Claude Code. To publish blogs, add `GITHUB_TOKEN` to `.env` (only Patchlet needs it, for the `patchlet-web` repo).

## Roadmap

- [x] **Phase 1:** dashboard, LangGraph orchestrator, Instagram Agent, Blog Agent drafts, cost tracking, daily analytics, weekly to-do list
- [ ] **Phase 2:** Video Agent (animate skill)
- [ ] **Phase 3:** RAG brand memory (pgvector), LLM-as-judge evaluation, quality chart
- [ ] **Phase 4:** AWS (Bedrock, ECS/App Runner, EventBridge, S3), GitHub Actions CI/CD, public demo
