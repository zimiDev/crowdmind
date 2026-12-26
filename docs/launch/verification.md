# Verification snapshot — 2026-12-25

Local environment: Python 3.12.16, Node 24.24.0, CPU torch 2.9.1, pytest. Dependencies installed in a fresh environment.

- Backend: 131 tests passed (including authentication, CORS and internal-error redaction).
- Frontend: 3 sandbox model tests passed; Vite production build succeeded.
- Waitress HTTP smoke: health and no-key sandbox return 200; unauthenticated app and API return 401; authenticated app and project-list endpoint return 200.
- Sandbox benchmark: 1,000 two-variant comparisons, 8 personas per variant, 5 rounds; 41.74 ms total in one local run. This is a tiny synthetic model, not LLM/OASIS performance.
- Screenshot walkthrough: 32 seconds, silent, based on existing repo images. File decoded without errors.

## Update — 2026-12-26 (after the SociMorrow rename was merged)

Environment: Python 3.11, Node 22, torch 2.9.1.

- Backend: 131 tests passed. Frontend: 3 tests passed; production build succeeded.
- Production server smoke check repeated: `/health` and `/demo/` return 200; `/` and the project-list API return 401 without credentials and 200 with them.
- Chromium check at 1280 px and 390 px: home page and sandbox load without script errors or horizontal overflow; the sandbox comparison runs on mobile width.
- Walkthrough video rebuilt from the current SociMorrow screenshots.

Not verified: remote CI (GitHub does not start jobs while the account has a billing lock), Docker image build, authorized live LLM/Zep/OASIS run, GitHub Pages publication. No real-world predictive accuracy claims.
