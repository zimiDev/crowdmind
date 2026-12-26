<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./docs/logo-dark.svg">
  <img src="./docs/logo-light.svg" alt="SociMorrow" width="420">
</picture>

**Social + Tomorrow — explore how simulated AI agents might react to a scenario.**

Upload a document, ask a question, and let a crowd of AI agents debate it on simulated social networks.

[![License: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-blue.svg)](./LICENSE)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12-3776ab)
![Vue 3](https://img.shields.io/badge/vue-3-42b883)
![Release](https://img.shields.io/github/v/release/zimiDev/socimorrow)

[Live sandbox](https://zimidev.github.io/socimorrow/) · [Quick start](#-quick-start) · [How it works](#-how-it-works) · [Configuration](#-configuration) · [Troubleshooting](#-troubleshooting)

</div>

---

## ✨ What is SociMorrow?

SociMorrow turns a document into a small simulated society. It is an exploratory research prototype: the personas are not representative samples of real people, and the results are not validated forecasts or evidence of actual public opinion.

**Example:** you upload a news article about a city raising bus fares and ask:

> *"Predict how residents, students and local businesses will react on social media during the first week."*

SociMorrow then:

- finds the people and organizations in the article (the mayor, a student union, a café owner, an environmental group…)
- turns each one into an AI agent with its own personality, opinions and memory
- lets them post, comment, like and argue on a Twitter-like and a Reddit-like platform
- writes a report on who took which side, which arguments spread and how opinion shifted
- lets you chat with any agent afterwards ("Why did you criticize the mayor?")

**Use it for:** testing an announcement before publishing it, anticipating public reaction to a policy or price change, exploring scenarios in a story, or studying how opinions spread.

## Try the interactive sandbox (no API keys)

**[Try the live sandbox](https://zimidev.github.io/socimorrow/)** — no installation or credentials required.

The browser-only sandbox compares two fictional scenarios, displays opinion distributions and lets you inspect eight personas over five rounds. It is a **deterministic rule-based illustration**, not the LLM-powered production simulation or a forecast.

```bash
python -m http.server 8080 --directory frontend/public/demo
# Visit http://localhost:8080
```

The demo can also be opened at `/demo/` while running the app. Maintainers can deploy it through GitHub Pages: configure Pages to use GitHub Actions, then run **Publish interactive demo**. See [launch notes](docs/launch/README.md) and the [32-second screenshot walkthrough](docs/launch/walkthrough.mp4).

## 📸 Screenshots

This screenshot walkthrough is a preview of the workflow, not a hosted live simulation. To run your own simulation, follow Quick start.

<table>
<tr>
<td width="50%"><img src="./docs/screenshots/home.png" alt="Home: upload a document and ask a question"/><br/><sub><b>1. Upload a document and ask a question</b></sub></td>
<td width="50%"><img src="./docs/screenshots/graph.png" alt="Knowledge graph of people and organizations"/><br/><sub><b>2. Knowledge graph of the people and organizations</b></sub></td>
</tr>
<tr>
<td width="50%"><img src="./docs/screenshots/report.png" alt="Prediction report"/><br/><sub><b>3. Prediction report written by the AI analyst</b></sub></td>
<td width="50%"><img src="./docs/screenshots/chat.png" alt="Chat with agents and the report agent"/><br/><sub><b>4. Chat with the analyst or interview any agent</b></sub></td>
</tr>
</table>

## 🚀 Quick start

### 1. Requirements

| Tool | Version |
|------|---------|
| Node.js | 20.19+ or 22.12+ |
| Python | 3.11 or 3.12 |
| [uv](https://docs.astral.sh/uv/) | latest |

### 2. Get the code

```bash
git clone https://github.com/zimiDev/socimorrow.git
cd socimorrow
```

### 3. Add your API keys

```bash
cp .env.example .env
```

Open `.env` and paste two keys (everything else can stay as it is):

- **`LLM_API_KEY`**: the file is already set up for free Google Gemini; get a key at [aistudio.google.com/apikey](https://aistudio.google.com/apikey). Any OpenAI-compatible provider works (see [Configuration](#-configuration)).
- **`ZEP_API_KEY`**: for the agents' memory graph. Free at [app.getzep.com](https://app.getzep.com/).

### 4. Install and run

```bash
npm run setup:all   # installs frontend and backend dependencies
npm run dev         # starts the backend and the frontend
```

Open **http://localhost:3000**.

> 💡 `setup:all` installs the CPU build of PyTorch on Linux and Windows (no multi-GB CUDA download) and pre-downloads the ~1 GB agent model, so the first simulation starts right away.
>
> Port 3000 or 5001 busy? Set `FRONTEND_PORT` / `FLASK_PORT` in `.env`.

### 5. Run your first simulation

Click **Try an example** on the home page, then **Start simulation**. This loads a sample article and a ready-made question.

## 🧠 How it works

| Step | What happens |
|------|--------------|
| **1. Knowledge graph** | The LLM reads your document and extracts people, organizations and how they relate. These are stored in a Zep knowledge graph. |
| **2. Agent setup** | Each entity becomes an agent with a persona (background, opinions, posting style). SociMorrow configures the simulation: how long it runs and when each agent is active. |
| **3. Simulation** | Agents interact on two simulated platforms (Twitter-like and Reddit-like) using the [OASIS](https://github.com/camel-ai/oasis) engine. After each round their actions are saved to memory, so they remember what happened. |
| **4. Report** | A report agent analyzes the simulation, interviews agents and writes a prediction report. |
| **5. Interaction** | Chat with any agent or ask the report agent follow-up questions. |

```
Browser (Vue 3) ──HTTP──▶ Backend (Flask)
                             ├── LLM (any OpenAI-compatible API)
                             ├── Zep Cloud (knowledge graph + agent memory)
                             └── OASIS (Twitter / Reddit simulation)
```

## ⚙️ Configuration

All settings are in `.env`.

| Key | Required | Description |
|-----|:--------:|-------------|
| `LLM_API_KEY` | ✅ | API key of your LLM provider |
| `LLM_BASE_URL` | ✅ | OpenAI-compatible endpoint of that provider |
| `LLM_MODEL_NAME` | ✅ | Model name |
| `ZEP_API_KEY` | ✅ | Zep Cloud API key |
| `LLM_BOOST_API_KEY`, `LLM_BOOST_BASE_URL`, `LLM_BOOST_MODEL_NAME` | | Optional second (faster) LLM. Delete these lines if unused. |

<details>
<summary><b>Google Gemini (free tier)</b></summary>

Get a key at [aistudio.google.com/apikey](https://aistudio.google.com/apikey).

```env
LLM_API_KEY=your-gemini-key
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_MODEL_NAME=gemini-2.5-flash
```
</details>

<details>
<summary><b>OpenAI</b></summary>

```env
LLM_API_KEY=sk-...
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL_NAME=gpt-4o-mini
```
</details>

<details>
<summary><b>Anthropic Claude</b></summary>

```env
LLM_API_KEY=sk-ant-...
LLM_BASE_URL=https://api.anthropic.com/v1/
LLM_MODEL_NAME=claude-sonnet-5-6
```
</details>

<details>
<summary><b>Ollama (local)</b></summary>

Needs a machine with enough RAM or a GPU; simulations are slow on CPU.

```env
LLM_API_KEY=ollama
LLM_BASE_URL=http://localhost:11434/v1
LLM_MODEL_NAME=llama3.1
```
</details>

> ⚠️ Simulations make many LLM calls. Start with a short document and **5–10 rounds**, especially on a free tier.

## 🐳 Docker

```bash
cp .env.example .env   # fill in your keys
docker compose up -d --build
```

The production container serves the built frontend and API from the same origin on port `3000`, bound to localhost by default. Set both `SOCIMORROW_USERNAME` and `SOCIMORROW_PASSWORD` in `.env`. For remote use, place it behind HTTPS. It is a single-operator app, not a multi-tenant service.

## 🛠 Troubleshooting

| Problem | Fix |
|---------|-----|
| Backend exits with `LLM_API_KEY is not configured` | Fill in `.env` (see [Configuration](#-configuration)). |
| Simulation fails with `cannot import name 'FastMCP'` | Reinstall dependencies: `cd backend && uv sync` (requires `mcp<2`). |
| First simulation is stuck at round 0 | `npm run setup:all` pre-downloads the ~1 GB model (`Twitter/twhin-bert-base`). If you skipped it, run `npm run setup:model`. |
| Port 3000 or 5001 is already in use | Set `FRONTEND_PORT=3001` and/or `FLASK_PORT=5002` in `.env`, then `npm run dev` again. |
| `429` / rate-limit errors | Free-tier limit reached. Use fewer rounds or wait a minute. |
| `503` model overloaded (Gemini) | Switch `LLM_MODEL_NAME` to another model, e.g. `gemini-2.5-flash`. |

## 📁 Project structure

```
socimorrow/
├── backend/        Flask API, simulation services, report agent
│   ├── app/        routes, services, models, utils
│   ├── scripts/    OASIS simulation runners
│   └── tests/      pytest suite
├── frontend/       Vue 3 + Vite web app
├── locales/        UI text
├── Dockerfile
└── docker-compose.yml
```

## 🧪 Testing

```bash
(cd backend && uv run --no-sync python -m pytest tests -q)
(cd frontend && npm test && npm run build)
```

### Sandbox benchmark

```bash
node frontend/tests/benchmark.mjs 1000
```

Reports local runtime for the tiny deterministic comparison only; it does not measure OASIS, Zep or LLM latency or forecasting accuracy.

## Security and responsible use

- Keep the development service on loopback. The Docker deployment uses an authenticated single-process WSGI server.
- Use a strong operator password, HTTPS for remote access, and a trusted reverse proxy with rate limits.
- Uploaded material and generated agent interactions may be processed by configured LLM and Zep providers. Do not upload sensitive material without authorization.
- Avoid presenting synthetic opinions as evidence of actual public sentiment.

See [CONTRIBUTING.md](CONTRIBUTING.md) for test and contribution guidance.

## 👤 Author

Maintained by **[zimiDev (Azimjon Yusupov)](https://github.com/zimiDev)** · [Portfolio](https://zimi.uz/). SociMorrow builds on the upstream MiroFish and OASIS projects credited below. See [CHANGELOG.md](./CHANGELOG.md) for release notes.

## 📄 License

SociMorrow modifications © 2026 [zimiDev](https://github.com/zimiDev). Original work © the MiroFish Team. Licensed under the [GNU AGPL-3.0](./LICENSE); see [NOTICE](./NOTICE) for attribution.

SociMorrow is based on [MiroFish](https://github.com/666ghj/MiroFish). Its simulation engine is [OASIS](https://github.com/camel-ai/oasis) by CAMEL-AI.
