import os
from pathlib import Path

import uvicorn


def run() -> None:
    reload = os.environ.get("PI_GALLERY_RELOAD") == "1"
    uvicorn.run(
        "app.main:create_app",
        factory=True,
        host=os.environ.get("PI_GALLERY_HOST", "0.0.0.0"),
        port=int(os.environ.get("PI_GALLERY_PORT", "8000")),
        reload=reload,
        reload_dirs=[str(Path(__file__).resolve().parent.parent)] if reload else None,
    )
