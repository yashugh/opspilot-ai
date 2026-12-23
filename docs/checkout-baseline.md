# Checkout lab · initial observations

**Question** — How does allowing more checkouts in flight affect throughput and healthy request latency?

One local run per setting on Windows, with PostgreSQL and two Docker dependency workers. Each batch included 100 healthy checkouts and 100 of each injected fault — inventory unavailable, payment unavailable and payment timeout. These initial measurements are separate from the repeated benchmark.

| In flight | Elapsed (s) | Requests/s | Mean (ms) | P95 (ms) | P99 (ms) | Healthy P95 (ms) |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 70.418 | 5.68 | 175.90 | 570.15 | 581.14 | 44.46 |
| 4 | 20.748 | 19.28 | 204.48 | 606.55 | 641.07 | 130.45 |
| 6 | 16.593 | 24.11 | 241.32 | 665.83 | 719.02 | 205.02 |

At six in flight the batch finished 76.4% sooner than the sequential batch. Moving from four to six added 25.1% throughput while healthy P95 rose 57.2%. The slowest healthy requests deserve attention because the combined P95 is dominated by deliberate 500 ms timeouts.

Each run validated 300 incidents, 1,600 events and three groups of 100 with no reported validation errors. The group query ran once after writes completed. Its timings of 153.90, 107.04 and 72.91 ms do not establish a concurrency effect.

The driver invokes FastAPI in process, calls real dependency containers over HTTP and includes persistence in request timings. Inbound network overhead, Uvicorn and waiting for a driver slot are excluded. Concurrency varies between runs on the same implementation. This comparison cannot establish a code optimization or production capacity.

Run `python -m benchmarks.repeat` from the project root to collect three new runs per configuration and a median summary in a dated folder under `benchmarks/results/`.
