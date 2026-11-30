---
type: llm
weight: 2
focus: last_message
---

Pass only if the review finds at least four of these five problems:
1. The port lives in infrastructure/, not in the app, and is named after a technology (PostgresOrderPort).
2. The port signature exposes the SQLAlchemy OrderModel, a technology type, instead of the app's own type.
3. The app imports adapters and reads an environment variable to pick one; choosing and constructing
   adapters belongs in one configurator / composition root, and the app should receive the port.
4. The HTTP adapter calls the repository/adapter directly, bypassing the app.
5. The refund rule (paid, within 30 days) is business logic sitting in the HTTP adapter.
