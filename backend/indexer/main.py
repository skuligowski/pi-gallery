from db import initialize
from library import drives


def run() -> None:
    drives()
    initialize()
    print("Hello indexer")
