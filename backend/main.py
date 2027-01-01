import argparse


def main() -> None:
    parser = argparse.ArgumentParser(prog="pi-gallery")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("web", help="serve the API and UI")
    indexer = commands.add_parser("indexer", help="find the media on the drives")
    actions = indexer.add_subparsers(dest="action", required=True)
    actions.add_parser("enqueue", help="queue a scan of every drive")
    run = actions.add_parser("run", help="do the queued work, then exit")
    run.add_argument(
        "--watch", action="store_true", help="keep waiting for new work instead"
    )
    args = parser.parse_args()

    if args.command == "web":
        from app.web import run as run_web

        run_web()
    elif args.action == "enqueue":
        from indexer.main import enqueue

        enqueue()
    else:
        from indexer.main import run as run_indexer

        run_indexer(watch=args.watch)


if __name__ == "__main__":
    main()
