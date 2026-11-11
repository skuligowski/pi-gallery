import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from app.main import create_app


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    path: Path = args.path
    expected = json.dumps(
        create_app().openapi(), indent=2, sort_keys=True, ensure_ascii=False
    )
    expected += "\n"
    if args.check:
        if not path.is_file() or path.read_text(encoding="utf-8") != expected:
            print(
                f"{path} is out of date: run scripts/contract.sh",
                file=sys.stderr,
            )
            return 1
        return 0
    path.write_text(expected, encoding="utf-8")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m app.contract",
        description="Write the API contract, or check that the file is current.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="compare the file with the generated contract instead of writing it",
    )
    parser.add_argument(
        "--path",
        type=Path,
        default=default_path(),
        help="the contract file (default: openapi.json at the repository root)",
    )
    return parser


def default_path() -> Path:
    return Path(__file__).resolve().parents[2] / "openapi.json"


if __name__ == "__main__":
    raise SystemExit(main())
