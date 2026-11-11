import json
from pathlib import Path

from app.main import create_app


def main() -> None:
    path = Path(__file__).resolve().parents[2] / "openapi.json"
    contract = json.dumps(
        create_app().openapi(), indent=2, sort_keys=True, ensure_ascii=False
    )
    path.write_text(contract + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
