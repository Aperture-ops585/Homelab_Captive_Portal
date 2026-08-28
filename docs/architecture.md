# Architecture

```text
routes -> process-local runtime -> central authorization transactions
   |               |
   +-> services <--+
```

`app.py` creates Flask and registers blueprints. `routes/` translates HTTP
requests, `runtime.py` owns device sessions and infrastructure clients, and
`authorization/` implements the central transaction protocol.

Each integration lives in `services/`. Authorization handlers are registered in
`services/registry.py`; registration-heavy services expose a separate
`register()` function called by `routes/registration.py`.

## Add a service

1. Add `services/<name>.py` with an approval handler.
2. Register it in `services/registry.py`.
3. Add its description in `routes/access.py`.
4. Add its panel and client rendering.
5. Test denied, failed, approved and repeated requests.

Provisioning must run only after `consume()` returns `approved=true`. Errors must
leave the session unapproved and must not return mock credentials outside the
explicit development mode.
