## REMOVED Requirements

### Requirement: The launcher starts the web process
**Reason:** Web runs directly.
**Migration:** Use `pi-gallery web`.

### Requirement: The launcher stops cleanly
**Reason:** Uvicorn handles signals directly.
**Migration:** Use Web shutdown behavior, including signal exit status.

### Requirement: The launcher exits when the web process dies
**Reason:** There is no separate supervising process.
**Migration:** The service process exits directly; Compose owns restart policy.
