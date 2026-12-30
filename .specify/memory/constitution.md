# duckblood Constitution

duckblood is an in-memory analytical SQL engine in Blood, after ScaupDB. DuckDB is its reference
for results. DuckDB and ScaupDB are its references for speed.

## Core Principles

### I. Blood Only

- The engine MUST be written in Blood and depend only on its standard library. It MUST NOT contain
  DuckDB or ScaupDB.
- DuckDB, ScaupDB and Python MAY be used by checks and benchmarks. They MUST NOT be needed to
  build or run duckblood.

### II. Correct Before Fast (NON-NEGOTIABLE)

- A feature MUST return the same results as the pinned DuckDB version, or the difference MUST be
  listed in the README with its reason.
- What is not supported MUST be refused with an error that names it. It MUST NOT be approximated.
- Integer and decimal arithmetic MUST report overflow. It MUST NOT return a wrapped result.
- A query MUST give the same result with any number of threads. Without ORDER BY, only the order
  of the rows may differ.

### III. Measured Performance

- Every performance claim MUST come from `bench/run.py`, which checks the results before it
  reports a time.
- Comparisons MUST use the same machine, data, SQL and thread count.
- Queries that duckblood loses MUST stay in the published table.
- A change made for speed MUST show before and after results beyond run-to-run variation.

### IV. Untrusted Input Is the Default

- SQL text and data files MUST NOT cause a crash or unbounded recursion, whatever they contain.
- A new parser MUST have a test with damaged input.

## Technical Constraints

- The DuckDB version is pinned in the scripts in `bench/`.

## Development Workflow

- One feature is one Spec Kit cycle: specify, plan, tasks, implement.
- `specs/` is local and not committed, so lasting decisions MUST also be recorded in committed
  documentation.
- A feature is done when `blood test`, `bench/tpch.py` and `bench/extra.py` pass. One that changes
  execution MUST also rerun the benchmark and update the README.

## Governance

This constitution takes precedence over other project practices. An amendment is an edit of this
file with a stated reason and a version bump: MAJOR for removing or redefining a principle, MINOR
for adding or expanding one, PATCH for clarifications. Every plan MUST include a constitution
check. A violation MUST be justified in the plan's Complexity Tracking section or removed.

**Version**: 1.0.0 | **Ratified**: 2026-12-31 | **Last Amended**: 2026-12-31
