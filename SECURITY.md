# Security

Report suspected vulnerabilities privately to the repository maintainer using GitHub private vulnerability reporting if available. Do not post secrets or private documents in public issues.

SociMorrow is designed for a trusted single operator. Use local development on loopback or configure production operator credentials and an HTTPS reverse proxy. A shared password is not tenant isolation. Apply external rate limiting, backups, resource budgets and monitoring before opening any service to remote users.

The public static sandbox needs no credentials, sends no documents, and does not invoke the backend.
