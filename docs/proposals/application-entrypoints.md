# Application entrypoints

## Goal

Start Web and the Indexer skeleton independently through one installed command, with simple local development commands.

## What to implement

- Install `pi-gallery` as the entrypoint for top-level `backend/main.py`. Dispatch `web` and `indexer`, importing only the selected application.
- `pi-gallery web` runs Uvicorn directly. Use `PI_GALLERY_HOST` and `PI_GALLERY_PORT`, defaulting to `0.0.0.0` and `8000`. Set `PI_GALLERY_RELOAD=1` to reload after backend Python changes.
- Uvicorn handles Web shutdown on SIGTERM and SIGINT. Startup errors, including an occupied port, terminate the command unsuccessfully.
- `pi-gallery indexer` calls `backend/indexer/main.py`, prints `Hello indexer` followed by a newline, and exits successfully. It does not initialize storage, scan drives or process tasks.
- `scripts/dev.sh` starts Web on loopback with reload. Run the frontend separately with `npm --prefix frontend run dev`.

## Guidelines

- Keep argument parsing in [main.py](../../backend/main.py), Web configuration in [app/web.py](../../backend/app/web.py), and the greeting in [indexer/main.py](../../backend/indexer/main.py).
- Package these modules through `backend/pyproject.toml`. Local commands can run with `uv run --project backend pi-gallery <command>`.
- Use the server's own lifecycle handling. There is no custom supervisor, worker pool or `pi-gallery run` alias. In normal Web mode, SIGINT exits zero and SIGTERM retains its signal exit status.
- Keep the runtime independent from planned queue and media-processing work. [Docker deployment](docker-deployment.md) describes how the same commands run in the image.

## Done when

- [Web command tests](../../backend/tests/integration/test_web_cli.py) start the installed command and receive health within ten seconds.
- SIGTERM and SIGINT stop Web within ten seconds and close its port; an occupied port causes a nonzero exit.
- Editing a temporary copy of backend source changes the running development response through reload.
- [Indexer command tests](../../backend/tests/integration/test_indexer_cli.py) verify the exact greeting and successful exit from outside the source directory.
