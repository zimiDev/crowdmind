# Changelog

All notable changes to SociMorrow are documented here.

## [Unreleased]

Work towards v0.2.0. Not released yet; remote CI has not run (GitHub Actions unavailable on this account).

### Security
- Strict id validation and contained paths everywhere; recursive error redaction (no tracebacks or raw exception text in responses, tasks or state files); escaping markdown renderer and CSP against stored XSS; Host allowlist (`TRUSTED_HOSTS`) against DNS rebinding; rate limits for expensive endpoints and failed logins; parameter bounds; graph reads limited to local projects; report chat history filtering; upload checks (PDF magic bytes, size, page and text caps); LLM client timeouts.
- Dependencies: OSV advisory entries in the lockfile reduced from 564 (34 packages) to 27 (6 packages held back by camel-oasis, documented in `.github/pip-audit-ignore.txt`).

### Fixed
- Opening or refreshing the simulation page no longer force-restarts a running or finished simulation; restarting ends the previous process.
- Startup reconciliation of runs, preparations, reports and tasks left over from a crash or restart (stale items are marked failed or stopped).
- Single-platform runs now complete; COMPLETED only when every requested platform finished; atomic state writes; concurrent prepare/report guarded; tasks persisted; bad input returns 400 instead of 500.

### Added
- Analytics API: lexicon sentiment and stance, opinion evolution by round, polarization, scenario comparison, fork a simulation with overrides, reproducibility manifest, JSON/CSV/zip exports, token/latency usage tracking (cost only when prices are configured), limitations block with bootstrap confidence intervals. See `docs/features/analytics.md`. The UI for these is not built yet.
- `DELETE /api/simulation/<id>`; optional `seed` on start.
- Frontend: error states with Retry, responsive header, faster graph rendering, keyboard and screen-reader fixes, 404 page, upload rejection reasons, lazy-loaded routes, Playwright E2E suite (32 tests, mocked API).
- CI: Python/Node matrix, dependency audits, Docker build smoke test, E2E job, CodeQL, Dependabot.

### Changed
- New SociMorrow logo (orbit "S" mark) everywhere: favicon, app header, README logos, social preview, screenshots and the sandbox demo header. The previous mark is no longer used.
- Docker installs from `uv.lock`, has a HEALTHCHECK and is amd64-only for now; `requirements*.txt` removed.
- The Flask reloader is opt-in (`FLASK_USE_RELOADER=true`).
- Generated reports end with a Limitations section.

## [0.1.2] - 2026-12-26

### Security
- Fixed a critical path traversal: `DELETE /api/report/..` (or `.`) could delete the whole `uploads/` folder, and ids sent in request bodies (e.g. `simulation_id: "../../x"`) could create or read directories outside `uploads/`. Every project, simulation, report and task id is now checked to be a single safe path segment, both on incoming requests (400 on invalid ids) and in the storage path helpers, which refuse any path that leaves its base directory.
- Regression tests in `backend/tests/test_path_traversal.py`.

Upgrade recommended for everyone running v0.1.0 or v0.1.1, especially on a network-reachable host.

## [0.1.1] - 2026-12-26

### Added
- `NOTICE` file crediting the original MiroFish authors.
- API-key-free deterministic browser sandbox with scenario comparison, opinion distributions, agent inspection, round history and a reproducible micro-benchmark.
- Single-operator authentication, configurable CORS allowlist, API error redaction, production same-origin WSGI serving and security tests.
- Launch materials, a separate opt-in Pages demo workflow and contributor instructions.
- Home page: "Try an example" button with a sample document and question, guidance text for uploads and questions, example question chips, and an inline warning for unclear questions.
- README rewritten with a plain-language overview, quick start, provider examples (Gemini, OpenAI, Claude, Ollama) and troubleshooting. The logo now adapts to GitHub's dark theme.

### Changed
- Easier setup: `npm run setup:all` now installs the CPU build of PyTorch on Linux and Windows straight from the lock file (no multi-GB NVIDIA CUDA download, no separate CPU script) and pre-downloads the agent model (`npm run setup:model`).
- `.env.example` is ready for free Google Gemini; only two keys need to be pasted. Optional settings are commented out.
- Ports are configurable with `FLASK_PORT` / `FRONTEND_PORT` in `.env`; the dev proxy and the allowed origins follow them.
- Aligned Node.js requirements with Vite 7; CI uses Node 22 and an explicit CPU torch install.
- Docker builds static frontend assets and serves them with Waitress instead of development servers.
- Clarified the exploratory nature of simulation outputs and upstream attribution.
- Renamed the project (formerly CrowdMind) to SociMorrow (Social + Tomorrow): new name, orbit logo and icon.
- New dark SociMorrow theme across the whole app.
- Home page copy rewritten in plain language; removed unverified claims.

### Fixed
- Report agent lost tool parameters when the model (e.g. Gemini) returned a flat tool call (`{"name": ..., "query": ...}`), so searches ran empty ("Zep search query must not be empty"). All common tool-call shapes are now normalized.
- Server shutdown left a completed simulation's process (kept alive for interviews) running and logged "did not complete cleanup safely". It is now terminated cleanly.
- Frontend dependencies updated (Vite, axios, vue-i18n and others); `npm audit` reports 0 vulnerabilities.
- Simulations never reached "completed", so reports could not be generated. The runner now publishes completion while keeping the environment alive for interviews.
- Short simulations produced no agent activity because the simulated clock started at midnight. It now starts at 08:00, and at least one agent acts per round.
- Simulations failed with `cannot import name 'FastMCP'`: pinned `mcp<2`, required by camel-ai.

## [0.1.0] - 2026-12-25

First SociMorrow release, by zimiDev.

### Changed
- Rebranded the project as **SociMorrow**, with a new name, logo, icon and README.
- Translated the whole codebase to English: UI, API messages, logs, comments and every LLM prompt.
- Rewrote the LLM prompts as English prompts, and updated the report and interview parsers to match.
- Made English the default and only locale. Removed the Chinese locale, fonts and docs.
- Made simulations region-neutral: a generic UTC daily activity pattern replaces the hard-coded China (UTC+8) schedule, and agent countries are inferred from the source material.
- Made the LLM configuration provider-neutral, so it works with any OpenAI-compatible API.
- `docker-compose.yml` now builds the image locally.

### Removed
- Upstream promotional material, sponsor branding, demo media and GitHub star-history tooling.
