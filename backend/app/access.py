from fastapi import Request


def require_caller(request: Request) -> None:
    """The one access check. In M1 it lets everyone in; M2 login changes only this body.

    To refuse, raise HTTPException(401, "Not authenticated") without headers."""
