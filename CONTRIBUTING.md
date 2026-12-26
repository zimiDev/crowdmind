# Contributing

SociMorrow is maintained by zimiDev and adapted from MiroFish; the simulation engine is OASIS. Preserve upstream attribution and the AGPL-3.0 license.

- Open an issue describing the problem, expected behavior, reproduction and versions.
- Use Node 20.19+ or 22.12+, Python 3.11/3.12 and uv.
- Never commit credentials, uploaded documents, generated logs or private data.
- Run backend pytest and frontend tests/build before opening a pull request.
- For provider or simulation changes, include a mocked test and describe the live test setup separately.
- Do not advertise synthetic results as verified predictions.
- Discuss larger features (local memory, distributed scheduling, benchmark datasets) before implementing.
