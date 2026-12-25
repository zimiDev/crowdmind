<div align="center">

<img src="./frontend/src/assets/logo/crowdmind-logo.svg" alt="CrowdMind Logo" width="420"/>

<em>A swarm intelligence engine for social simulation and scenario forecasting</em>

<p>
<a href="https://github.com/zimiDev/crowdmind/actions/workflows/ci.yml"><img src="https://github.com/zimiDev/crowdmind/actions/workflows/ci.yml/badge.svg" alt="CI"/></a>
<a href="./LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0-blue.svg" alt="License: AGPL-3.0"/></a>
<img src="https://img.shields.io/badge/python-3.11%20%7C%203.12-blue" alt="Python"/>
<img src="https://img.shields.io/badge/vue-3-42b883" alt="Vue 3"/>
</p>


</div>

## Overview

CrowdMind is a multi-agent social simulation tool. You upload seed material (reports, news, policy drafts, stories) and describe in natural language what you want to predict. CrowdMind builds a knowledge graph from the material, generates agent personas with their own memory and behavior, simulates their interactions on Twitter-like and Reddit-like platforms, and produces a prediction report. You can then chat with any simulated agent or with the report agent.

## Workflow

1. **Graph Building**: seed extraction, memory injection and GraphRAG construction
2. **Environment Setup**: entity relationship extraction, persona generation and agent configuration
3. **Simulation**: parallel dual-platform simulation with temporal memory updates
4. **Report Generation**: ReportAgent analyzes the post-simulation environment
5. **Deep Interaction**: chat with agents in the simulated world or with ReportAgent

Default simulation schedules use a generic daily activity pattern in UTC. The LLM adjusts it when the source material points to a particular audience or region.

## Setup

### Prerequisites

| Tool | Version | Check |
|------|---------|-------|
| Node.js | 18+ | `node -v` |
| Python | 3.11 or 3.12 | `python --version` |
| uv | latest | `uv --version` |

### Configure `.env`

```bash
cp .env.example .env
```

| Key | Required | Description |
|-----|----------|-------------|
| `LLM_API_KEY` | yes | API key for any LLM service compatible with the OpenAI SDK |
| `LLM_BASE_URL` | yes | Base URL of that service |
| `LLM_MODEL_NAME` | yes | Model name |
| `ZEP_API_KEY` | yes | Zep Cloud key for the memory graph ([app.getzep.com](https://app.getzep.com/)) |
| `LLM_BOOST_API_KEY`, `LLM_BOOST_BASE_URL`, `LLM_BOOST_MODEL_NAME` | no | Optional second LLM for acceleration. Remove these lines from `.env` if unused |

Token usage can be high. Start with a simulation of fewer than 40 rounds.

## Local run

```bash
npm run setup:all   # install root, frontend and backend dependencies
npm run dev         # start backend and frontend
```

- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:5001`

To start them individually, use `npm run backend` or `npm run frontend`.

## Docker

```bash
cp .env.example .env   # then fill in your keys
docker compose up -d --build
```

The container reads `.env` from the project root and exposes ports 3000 (frontend) and 5001 (backend).

## Project structure

```
crowdmind/
├── backend/            # Flask API, simulation services, Zep memory graph, report agent
│   ├── app/            # API routes, services, models, utils
│   ├── scripts/        # OASIS simulation runners (Twitter / Reddit)
│   └── tests/          # pytest suite
├── frontend/           # Vue 3 + Vite web app
├── locales/            # UI and API strings (en)
├── Dockerfile
└── docker-compose.yml
```

## Testing

```bash
cd backend && uv run python -m pytest tests -q   # backend tests
cd frontend && npm run build                     # frontend build check
```

> On Linux without a GPU, install the CPU build of PyTorch first to avoid a multi-GB download:
> `uv pip install torch --index-url https://download.pytorch.org/whl/cpu`

## Author

CrowdMind is developed and maintained by **zimi**.

See [CHANGELOG.md](./CHANGELOG.md) for the full list of changes and improvements.

## License

Copyright (C) 2026 zimi.

CrowdMind is licensed under the GNU Affero General Public License v3.0 (AGPL-3.0). See [LICENSE](./LICENSE).

CrowdMind is based on [MiroFish](https://github.com/666ghj/MiroFish). Its simulation engine is [OASIS](https://github.com/camel-ai/oasis) by CAMEL-AI.
