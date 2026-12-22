# Security policy

## Reporting a vulnerability

Report security vulnerabilities privately through GitHub's private
vulnerability reporting. Open the repository's **Security** tab and choose
**Report a vulnerability**. Please do not open a public issue for a security
problem.

This repository is a research prototype. It ships no trained model weights
and is not operated as a hosted service. Caller numbers are stored only as a
keyed HMAC-SHA256 hash when `SCAMSHIELD_CALLER_KEY` is set, and saved call
records are purged after 30 days. See `docs/STATUS.md` for the current
verified state.
