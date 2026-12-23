# Tasks

## 1. Web command
- [x] 1.1 Replace launcher tests with Web integration scenarios; demonstrate failure before implementation.
- [x] 1.2 Implement minimal CLI and direct Uvicorn entrypoint, remove launcher package and update packaging; pass startup, signal, bind failure and reload tests.

## 2. Callers and verification
- [x] 2.1 Update Docker, Compose, smoke test, development script, Playwright and usage docs; preserve independent local development and ARM64 CI.
- [x] 2.2 Run full checks, strict OpenSpec validation and review the diff; attempt image smoke verification if Docker is available and record limitations.

## Verification
- [x] Add the requested Indexer greeting skeleton, verify its command and packaging, and rerun required checks.
- After adding the skeleton, `fast` and `all` passed (14 backend tests, 2 frontend tests). Running the built wheel printed the greeting without importing Web. Browser and Docker tests were not rerun for this addition.
- `scripts/check.sh full` passed, including Web integration tests and Chromium/WebKit browser tests.
- Strict OpenSpec validation, Compose configuration validation and `git diff --check` passed.
- Docker image build/smoke tests could not run locally because the daemon socket was unavailable. Both CI jobs passed on PR #18, including the ARM64 image build and smoke test.
- OpenSpec archives are unchanged.

## Workflow follow-up
- User committed the changes; PR #18 merged on 2026-12-21. Archived on 2026-12-23 after syncing the implemented behavior to current specs.
