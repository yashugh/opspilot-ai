# Checkout concurrency benchmark

20261223T222733749471Z · Python 3.11.0 · Windows 10 · AMD64

Each row shows medians of three local runs, with 400 checkouts per run. The range shows the lowest and highest observed throughput.

| Concurrency | Runs | Requests/s | Range | Seconds | Mean ms | P95 ms | P99 ms | Healthy P95 ms |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 3 | 5.69 | 5.67–5.72 | 70.251 | 175.51 | 578.07 | 584.84 | 37.96 |
| 4 | 3 | 19.29 | 17.91–19.33 | 20.736 | 203.77 | 608.37 | 642.33 | 112.50 |
| 6 | 3 | 23.87 | 23.86–26.10 | 16.759 | 243.92 | 667.65 | 713.90 | 164.60 |

## Workload and checks

Every run included 100 healthy checkouts, 100 inventory failures, 100 payment failures and 100 intentional payment timeouts. All nine runs passed the validation checks. Each stored 300 incidents and 1,600 evidence events in an isolated schema. The grouping API returned three groups of 100 after writes completed.

## Method and limits

Run `python -m benchmarks.repeat` with the local database and both workers running. The order rotates to reduce bias from running one level first. The same seeded mix runs each time. Each numbered JSON file contains one benchmark result.

The client calls FastAPI in process. Timings include HTTP calls to local dependencies and database writes. They exclude the inbound network, Uvicorn, the wait for a client slot and the subsequent group query. Percentiles use nearest rank within each run. Intentional timeouts influence the combined latency distribution. These results describe this synthetic workload on one machine.
