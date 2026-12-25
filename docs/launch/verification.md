# Verification snapshot — 2026-12-25

Local environment: Python 3.12.16, Node 24.24.0, CPU torch 2.9.1, pytest. Dependencies installed in a fresh environment.

- Backend: 131 tests passed (including authentication, CORS and internal-error redaction).
- Frontend: 3 sandbox model tests passed; Vite production build succeeded.
- Waitress HTTP smoke: health and no-key sandbox return 200; unauthenticated app and API return 401; authenticated app and project-list endpoint return 200.
- Sandbox benchmark: 1,000 two-variant comparisons, 8 personas per variant, 5 rounds; 41.74 ms total in one local run. This is a tiny synthetic model, not LLM/OASIS performance.
- Screenshot walkthrough: 32 seconds, silent, based on existing repo images. File decoded without errors.

Not verified: new remote CI result, Docker image build, visual browser/mobile check (Chromium unavailable), authorized live LLM/Zep/OASIS run, GitHub Pages publication. No real-world predictive accuracy claims.
