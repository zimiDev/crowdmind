# SociMorrow launch kit

## Release gate

- [ ] Verify new CI run is green (backend and frontend).
- [ ] Run a live document → graph → OASIS simulation → report → interview with authorized LLM and Zep credentials.
- [ ] Record real engine demo and include its actual agent/round counts.
- [ ] Enable GitHub Pages (Actions source), manually run Publish interactive demo, then verify the public URL.
- [ ] Check GitHub social preview is set to docs/social-preview.png and update repo description/topics.
  - Suggested topics: multi-agent, llm, ai-agents, simulation, knowledge-graph, oasis, python, vue, open-source.
- [ ] Review channel rules, publish each message separately and respond to feedback.

[32-second screenshot walkthrough (MP4)](walkthrough.mp4) — an edited sequence of existing application screenshots, not a live engine recording.

The static sandbox exercises a deterministic model, not the OASIS engine. The existing README screenshots illustrate the full workflow but are not a substitute for current live testing.

## Messaging

**One-line description:** SociMorrow is an open-source multi-agent social simulation app for exploring how fictional personas might react to a document or scenario.

**Repository:** https://github.com/zimiDev/socimorrow

**Attribution:** Adapted from MiroFish, powered by CAMEL-AI OASIS, with Zep graph memory. AGPL-3.0.

### X — suggested launch copy

I've been working on SociMorrow, an open-source multi-agent simulation app adapted from MiroFish. Upload a document, build a knowledge graph, and explore how AI personas discuss a scenario on simulated social platforms. It is exploratory, not a real-world forecast. Feedback welcome: https://github.com/zimiDev/socimorrow

### LinkedIn — suggested launch copy

I'm sharing SociMorrow, my adaptation of the open-source MiroFish project. It explores reactions to a document through knowledge graphs, LLM personas and simulated social interactions.

My focus is engineering: clearer onboarding, provider compatibility, simulation lifecycle fixes and safer deployment. The new browser sandbox allows a deterministic comparison without credentials, while the full OASIS workflow uses LLM and Zep services.

I'd love feedback on reproducibility, evaluation, and multi-agent systems. Simulated opinions should not be treated as verified human sentiment.

GitHub: https://github.com/zimiDev/socimorrow

### Telegram (Uzbek)

SociMorrow — hujjat asosida sun'iy agentlar va simulyatsiya qilingan ijtimoiy tarmoqlar orqali ssenariylarni o'rganish uchun open-source loyiha. MiroFish asosida moslashtirilgan; natijalar haqiqiy odamlarning tasdiqlangan fikri emas. Texnik fikr-mulohazalaringizni kutaman: https://github.com/zimiDev/socimorrow

### Reddit / Hacker News

Use a channel-specific, human-written technical walkthrough with real evidence, disclose upstream, mention the limitations, and ask a specific engineering question. Do not solicit votes. Wait until the live workflow and public sandbox are verified; check each community's rules. Suggested HN title: Show HN: SociMorrow – explore multi-agent social simulations from documents.

### Product Hunt

Launch only after stable release and accessible demo. Prepare product description, authentic screenshots, a demo capture, an attribution note and a limitations section. Do not ask for coordinated votes.

## 30-day rollout

| Window | Deliverable |
|---|---|
| Days 1–2 | CI, security, accessible sandbox, live engine check |
| Days 3–4 | X and LinkedIn launch + Uzbek Telegram announcement |
| Days 5–7 | Channel-appropriate Reddit technical posts and responses |
| Days 8–14 | Show HN (if eligible), technical article and demo video |
| Days 15–21 | Triage issues, publish verified fixes and benchmarks |
| Days 22–30 | Product Hunt if ready; retrospective |

Track real stars, forks, unique visitors, issues, contributors and qualified feedback. Do not fabricate or buy engagement.
