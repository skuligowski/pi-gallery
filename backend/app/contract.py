import argparse
from collections.abc import Sequence
from pathlib import Path


def main(argv: Sequence[str] | None = None) -> int:
    raise NotImplementedError


def build_parser() -> argparse.ArgumentParser:
    raise NotImplementedError


def default_path() -> Path:
    raise NotImplementedError


if __name__ == "__main__":
    raise SystemExit(main())
