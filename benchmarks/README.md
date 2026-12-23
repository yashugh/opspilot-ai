# Concurrent checkout benchmark

Use a local OpsPilot development database with migrations applied and the two Failure Lab containers running. Run from the repository root in the existing virtual environment. No Uvicorn servers are needed.

    docker compose up -d --wait db
    docker compose -p opspilot-lab -f opspilot_lab/compose.yaml up -d --wait
    python -m unittest benchmarks.test_checkouts -v
    python -m benchmarks.checkouts --requests 20 --concurrency 4

The process creates a randomly named PostgreSQL schema, copies the three table structures and recreates the incident foreign keys. Repository sessions use that schema for each transaction. Each request can commit independently. Cleanup targets only those three copies and their private schema. Use a local development account with schema creation privileges. An abrupt process termination can leave a bench_ schema. Do not run against production.

A healthy warm-up precedes an equal mix of healthy, inventory unavailable, payment unavailable and payment timeout cases shuffled with seed 42. The smoke run expects 15 distinct incidents, 80 evidence rows and 3 groups of 5. A 503 inside the lab response is expected for injected failures. A non-200 response from the experiment runner is an error. Check passed before interpreting timings.

## Compare identical workloads

    python -m benchmarks.checkouts --requests 400 --concurrency 1
    python -m benchmarks.checkouts --requests 400 --concurrency 4

Run each configuration three times on the same hardware. Record CPU, Docker resource limits, commit, Python version and medians across repetitions. The slow scenario deliberately exceeds the 500 ms timeout. Report per-scenario timings and avoid extrapolating to production.

The client invokes FastAPI in process. It makes real HTTP calls to both dependency containers when the scenario reaches them. Timings include application work and persistence, exclude client queueing before a slot opens, and omit inbound network and Uvicorn overhead. Completed requests per second includes failed experiments. Percentiles use nearest rank. With 20 samples, p99 equals the maximum. The single group query is timed separately after writes complete. This does not benchmark concurrent group updates, end-user latency or AI accuracy.
