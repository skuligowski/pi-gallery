from fastapi import Request

# Routes that need no caller, as (methods, path) pairs.
PUBLIC_ROUTES: frozenset[tuple[frozenset[str], str]] = frozenset()


def require_caller(request: Request) -> None:
    raise NotImplementedError
