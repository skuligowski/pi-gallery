# Tasks

All work happens on branch `change/docker-image`. The scenarios are proven by the image smoke test, which needs the image, so the script comes first and fails until the image exists.

## 1. Smoke test (tester)

- [x] 1.1 Write `scripts/image-smoke.sh` (design.md, decision 3), with one step per scenario of the `container-image` spec. Verify: with no image called `pi-gallery`, it exits non-zero with a clear message.
- [x] 1.2 The user reads `scripts/image-smoke.sh` in full. Verify: the user says yes in the conversation.

## 2. Image (implementer)

- [x] 2.1 Write `Dockerfile` (design.md, decision 1) and `.dockerignore` (keeps out `.git`, `.env*`, `secrets/`, `node_modules/`, `.venv/`, `frontend/dist/` and test reports). Pin each base image to a fixed version tag. Verify: `docker build -t pi-gallery .` passes on the Mac.
- [x] 2.2 Write `docker-compose.example.yml` (design.md, decision 2). Verify: `scripts/image-smoke.sh` passes on the Mac.
- [x] 2.3 Add the CI job `image` to `.github/workflows/ci.yml` (design.md, decision 4). Verify: the job passes on the PR, and the log shows the image is `linux/arm64`.
- [x] 2.4 Update "Deployment" in `docs/architecture.md`: what the image holds today, port 8000, and how to build and start it. Verify: no sentence says the image holds something it does not.

## 3. Review and PR

- [x] 3.1 Check by hand: open `http://localhost:8000/library/x` with the container running on the Mac. Verify: it shows "Backend connected (version 0.1.0)"; a screenshot goes into the PR.
- [x] 3.2 Run `scripts/check.sh full`, `/opsx:verify` and `/code-review`. Fix what is a bug today; list the rest under "Later". Verify: `full` exits 0.
- [x] 3.3 Open one PR from `change/docker-image` with evidence per scenario. Verify: both CI jobs, `check` and `image`, are green on the PR.

## Workflow follow-up

- After the user merges the PR: `/opsx:archive docker-image`.
- Next: `/opsx:propose launcher`.
