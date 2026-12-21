import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="pi-gallery")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("web", help="serve the API and UI")
    commands.add_parser("indexer", help="run the Indexer skeleton")
    args = parser.parse_args()

    if args.command == "web":
        from app.web import run as run_web

        run_web()
    elif args.command == "indexer":
        from indexer.main import run as run_indexer

        run_indexer()


if __name__ == "__main__":
    main()
