# Analytics, comparison, exports and usage

> Synthetic simulation — not a validated prediction of real-world opinion.

All numbers come from the recorded files of a simulation (`<platform>/actions.jsonl`,
`simulation_config.json`). Code: `backend/app/services/analytics/`.

## API

Responses are `{"success": true, "data": ...}`; errors `{"success": false, "error": ...}`.

| Method and path | Purpose |
|---|---|
| `GET /api/simulation/<id>/analytics?method=lexicon` | distribution, evolution, limitations |
| `POST /api/simulation/<id>/analytics?method=llm` | compute the LLM-classified variant (rate limited); `GET` returns it once computed, else 409 |
| `GET /api/simulation/<id>/limitations` | limitations block |
| `GET /api/simulation/compare?ids=sim_a,sim_b` | compare 2 to 5 runs and their parameters |
| `POST /api/simulation/<id>/fork` | new prepared simulation on the same population |
| `GET /api/simulation/<id>/manifest` | reproducibility manifest |
| `GET /api/simulation/<id>/export?format=json\|csv\|zip&what=actions\|posts\|agents\|rounds\|sentiment\|all` | export |
| `GET /api/simulation/<id>/usage`, `GET /api/report/<id>/usage` | tokens, latency, cost |

`POST /api/simulation/start` also accepts `seed` (integer, 0 to 4294967295).

## Sentiment

Scored texts: posts, comments and quote text written during the run. Seed posts (round 0)
are scripted input and are reported separately. Likes and reposts are engagement, not text.
The runner logs each seed post a second time when it first reads the database; analytics
skips that copy (the `actions` export keeps it, flagged `duplicate_seed_record`).

**Lexicon method** (default): each word in a small built-in English lexicon has a weight from
-3 to 3. An intensifier or diminisher up to 2 words before it multiplies the weight; a negator
up to 3 words before it, in the same clause, multiplies it by -0.75. With `s` the sum,
`score = s / sqrt(s^2 + 8)`. Positive above 0.05, negative below -0.05, else neutral.
It does not handle sarcasm, irony, targets, idioms or other languages. Its accuracy has not
been measured.

**LLM method**: the configured model classifies batches of 20 texts (at most 2000). The reply
is validated strictly; a mismatch fails the request. It costs tokens and is not reproducible.

**Stance** (lexicon method) is a heuristic relative to the scenario:
`0.5 * prior + 0.5 * score`, where prior is +1 (supportive), -1 (opposing) or 0. Support above
0.15, oppose below -0.15. It leans heavily on the configured prior, so do not read a stable
stance share as evidence that agents held their position.

## Opinion evolution

* Round 0 is not observed: it is the static priors (`sentiment_bias`, `stance`).
* Per round: mean sentiment and label shares over that round's texts; stance shares over the
  agents who wrote; `active_agents` counts agents with any action.
* Polarization is computed over the whole population. Each agent holds its latest stance score
  (the prior until it writes).
  * `variance`: population variance of those scores.
  * `bimodality_coefficient`: `(g^2 + 1) / (k + 3(n-1)^2 / ((n-2)(n-3)))`, with sample skew `g`
    and excess kurtosis `k`. Above 5/9 suggests two camps. Null for fewer than 4 agents or no
    variance.
  * `text_only_variance`: variance of the latest text sentiment among agents who wrote.
* `shifts`: an agent's sentiment label or stance differs from its previous point.
  `from_static_prior` marks changes relative to the configuration, not observed changes of mind.

## Comparison and forks

`compare` returns per-run actions per round, engagement, evolution, polarization, top agents
(by actions, then reactions received) and `config_diff`, listing only parameters that differ.
Each run is a single sample: a difference may be chance.

`fork` takes only `max_rounds`, `platform` (`twitter`, `reddit`, `parallel`), `initial_posts`
(`[{content, poster_agent_id?}]`, 1 to 20 posts of at most 2000 characters) and `seed`.
Profiles and agent configs are copied unchanged; no run results are copied. `max_rounds` and
`platform` are defaults for the fork: values passed to `start` take precedence. On Twitter each
agent can publish one initial post.

## Reproducibility

The manifest lists app version and git commit, Python and library versions (all as of export
time), model and LLM host (never keys, paths or credentials), whether Zep was used, the full
config, run options and seed, SHA-256 of uploaded files and extracted text, timestamps and a
hash of the source files holding the prompts.

Neither OASIS nor the runner seeded anything before. With a seed, the runner's agent
activation uses a per-platform generator and Python, NumPy and torch global state are seeded.
**LLM outputs remain nondeterministic**, so a seeded rerun is not identical.

## Exports

`csv` returns one table. Text cells beginning with `=`, `+`, `-`, `@`, tab or CR are prefixed
with `'` to stop spreadsheet formula injection. `zip` holds every table, `manifest.json`,
`limitations.md` and, if one exists, the latest `report.md`.

## Usage tracking

Appended to `usage.jsonl` in the project, simulation or report directory. Stages: `ontology`,
`graph_build`, `graph_read`, `profiles`, `config`, `simulation` and `interview` (OASIS agent
calls in the child process), `report`, `chat`, `sentiment`. Simulation totals include its
reports; project-level stages are listed separately. Latency is p50/p95 (nearest rank) and
includes SDK retries for LLM calls.

Cost is `null` unless both `LLM_PRICE_INPUT_PER_MTOK` and `LLM_PRICE_OUTPUT_PER_MTOK` are set.
No prices are built in.

Not tracked: profile generation through `POST /generate-profiles`, the graph tool endpoints,
Zep writes made by the graph memory updater, Zep requests that get no response, and anything
run before this feature.

## Limitations

The block reports sample size, rule-based fallback share, method caveats, a bootstrap 95% CI of
mean sentiment per round (1000 resamples, fixed seed), and warnings. The CI reflects spread
between texts inside one run, which are not independent; it says nothing about run-to-run or
real-world uncertainty. Run several variants before drawing conclusions. The same section is
appended to every newly generated report.
