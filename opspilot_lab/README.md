# OpsPilot failure lab

Three failed checkouts share a 503. Which dependency failed, and how much can we infer?

From the OpsPilot project root with its Python environment active and Docker Desktop running:

    python -m unittest opspilot_lab.test_lab -v
    docker compose -p opspilot-lab -f opspilot_lab/compose.yaml up -d --wait
    python -m uvicorn opspilot_lab.app:app --port 18100

Open http://127.0.0.1:18100. Run each scenario. Replay steps, hide dependency evidence, then run a healthy control. The slider follows event sequence. Times show actual elapsed milliseconds. The UI hides evidence for illustration. The unit test separately checks the analyzer on incomplete input.

| Scenario | Checkout | Key observation |
|---|---|---|
| Inventory unavailable | 503 | Inventory responds 503. Payment never runs. |
| Payment unavailable | 503 | Inventory succeeds. Payment responds 503. |
| Slow payment | 503 | Payment delays 1.2 s beyond the 500 ms read timeout. |
| Healthy | 201 | Both calls return 204. |

POST /runs reports the outcome of running an experiment. Its own HTTP 200 means the experiment ran. The status field contains the simulated checkout result. Both dependencies run the same synthetic HTTP worker in separate containers. The caller measures HTTP activity and checks echoed request IDs. This is client-side evidence, not full distributed tracing. The analyzer sees only recorded events. It identifies symptoms, not internal causes. No external model, customer data or real payments are involved. Keep the lab local.

## Optional development database

Standalone mode keeps only the current trace in the page. For a migrated OpsPilot development database with IncidentRepository.add(..., evidence=...), stop the lab server with Ctrl+C and use:

    docker compose up -d --wait db
    python -m alembic current
    python -m uvicorn opspilot_lab.integrated:app --port 18100

Check that the migration revision includes incident_evidence before running experiments. Failed runs in this mode write synthetic [Lab] incidents to the active development database and affect its counts. Confirm via the existing API on port 8000 at /incidents/{incident_id}/evidence. A missing dependency produces a transport error and the baseline abstains. Database failures in this optional adapter surface as a lab error. Verify this adapter against the local repository before committing.

## Stop

Press Ctrl+C in the lab terminal, then run:

    docker compose -p opspilot-lab -f opspilot_lab/compose.yaml down

This separate Compose project has no database volume. The tests use independent ephemeral loopback ports and do not require Docker.
