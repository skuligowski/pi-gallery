# Access-check hook

## Goal

Give application API routes one shared place to check access, so later login work does not require adding a check to every handler.

## What to implement

- Register application API routes through a shared protected router with the `require_caller` dependency.
- Register the health route separately as public. Built UI files are also public so the frontend can load before login.
- Let the current check allow every caller. This is wiring for later access control, not authentication or authorization.
- Allow tests to replace the check with one that refuses requests, proving that protected handlers cannot run when it refuses.

Passwords, sessions, family/admin roles and media-specific authorization are separate work. The current application is intended for the home network.

## Guidelines

- Use FastAPI's router dependencies and test dependency overrides, without a separate route-registration framework or public-route name list.
- Follow the registration pattern in [app/main.py](../../backend/app/main.py); adding a protected API route directly to the public app would bypass the check.
- Keep access decisions in [app/access.py](../../backend/app/access.py). UI file containment is covered by [Web foundation](web-foundation.md).

## Done when

- With a refusing check substituted in a test, every API route registered through the protected router returns HTTP 401 and its handler does not run.
- The same refusing check leaves `/api/health` accessible with HTTP 200.
- [Access integration tests](../../backend/tests/integration/test_access_control.py) add a real test route through the production registration path and verify both outcomes.
