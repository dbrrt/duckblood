# duckblood

An in-memory, columnar SQL engine in [Blood](https://blood-lang.org), after [ScaupDB](https://github.com/dbrrt/scaupdb). It loads CSV files and answers analytical queries on several threads.

It is an engine for the 22 TPC-H queries, not a port of all of ScaupDB. It keeps nothing on disk and has no interactive shell.

## Build and use

It was built with Blood 0.0.28 on macOS on Arm. Nothing else has been tried.

```sh
blood build duck.main -o duckblood --release
./duckblood script.sql
./duckblood --threads 8 --timer -c "CREATE TABLE t (a BIGINT, b DECIMAL(15,2)); COPY t FROM 't.csv' (HEADER); SELECT a, sum(b) FROM t GROUP BY a"
```

Results are printed as CSV. `--repeat N` runs every `SELECT` N times, and `--timer` prints the time of each run in nanoseconds to stderr.

## SQL

- **Statements:** `CREATE TABLE`, `COPY … FROM` a CSV file, `SELECT` with `WITH`.
- **Column types:** integers, `DECIMAL` up to 18 digits, `DATE`, `VARCHAR`.
- **Queries:** inner and left joins, `WHERE`, `GROUP BY`, `HAVING`, `ORDER BY`, `LIMIT`, `DISTINCT`, and subqueries, including the correlated ones of TPC-H.
- **Expressions:** `+ - * /`, comparisons, `AND OR NOT`, `BETWEEN`, `IN`, `LIKE`, `EXISTS`, `CASE WHEN`, `extract(year FROM …)`, `substring`, and `count`, `sum`, `avg`, `min`, `max`.

Among the things that end in an error: `INSERT`, `UPDATE`, `DELETE`, `UNION`, window functions, `IS NULL`, right, full and cross joins, `WITH RECURSIVE`, `COPY` into a table that has rows, and grouping by a text column with more than 65,535 different values.

## Checks

The scripts need [uv](https://docs.astral.sh/uv/). They compare every result with DuckDB, on 1 and 8 threads.

```sh
blood test
uv run bench/tpch.py --sf 1   # the 22 TPC-H queries
uv run bench/extra.py         # 26 queries around the edges
```

## Benchmark

```sh
uv run bench/run.py --scaupdb path/to/scaupdb
```

TPC-H at scale factor 1 on an Apple M4 Pro (12 cores, 24 GB), DuckDB 2.0.1. Each number is the median of 3 rounds of 5 runs, in ms. Lower is better. Other programs were running (load average 6 to 10), so small differences mean little.

| | duckblood, 1 thr | ScaupDB, 1 thr | DuckDB, 1 thr | duckblood, 8 thr | ScaupDB, 8 thr | DuckDB, 8 thr |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Q1 | 87.0 | 85.2 | 92.5 | 12.3 | 12.2 | 17.3 |
| Q2 | 2.4 | 2.3 | 4.5 | 0.7 | 0.7 | 4.0 |
| Q3 | 11.4 | 13.0 | 20.4 | 4.1 | 2.6 | 7.9 |
| Q4 | 9.0 | 7.3 | 18.1 | 2.1 | 2.0 | 6.3 |
| Q5 | 21.8 | 17.3 | 21.6 | 5.4 | 3.4 | 7.7 |
| Q6 | 3.1 | 2.1 | 10.3 | 0.5 | 0.4 | 2.7 |
| Q7 | 8.9 | 16.5 | 21.8 | 2.2 | 3.3 | 7.8 |
| Q8 | 11.4 | 8.7 | 18.1 | 2.3 | 2.0 | 7.2 |
| Q9 | 33.7 | 31.6 | 84.0 | 10.4 | 7.3 | 22.6 |
| Q10 | 12.8 | 16.0 | 54.9 | 5.8 | 3.7 | 17.2 |
| Q11 | 2.7 | 2.3 | 4.9 | 0.9 | 0.7 | 3.1 |
| Q12 | 7.0 | 23.2 | 31.7 | 1.9 | 3.8 | 7.4 |
| Q13 | 43.4 | 32.3 | 109.5 | 10.6 | 6.7 | 27.6 |
| Q14 | 3.2 | 3.9 | 15.1 | 0.5 | 2.6 | 6.7 |
| Q15 | 3.3 | 3.6 | 12.9 | 1.1 | 0.7 | 4.1 |
| Q16 | 8.4 | 6.7 | 20.7 | 5.1 | 2.3 | 13.4 |
| Q17 | 16.1 | 10.7 | 21.9 | 2.7 | 5.6 | 7.0 |
| Q18 | 44.8 | 36.5 | 102.9 | 11.4 | 7.1 | 19.8 |
| Q19 | 12.7 | 10.4 | 57.8 | 2.3 | 1.8 | 15.8 |
| Q20 | 6.0 | 8.6 | 22.7 | 1.7 | 2.3 | 7.6 |
| Q21 | 50.0 | 34.9 | 55.5 | 18.7 | 7.9 | 15.9 |
| Q22 | 4.4 | 6.7 | 13.3 | 1.6 | 2.0 | 12.2 |
| Sum of the queries | 403.5 | 379.7 | 815.2 | 104.2 | 81.1 | 241.4 |
| Geometric mean | 10.80 | 10.87 | 25.59 | 2.87 | 2.67 | 9.08 |
| CSV load | 1602 | 1921 | 3423 | 288 | 368 | 1024 |
| Peak memory, MB | 1705 | 1211 | 1504 | 1905 | 1310 | 1756 |

duckblood was tuned on these queries, so the table says little about others. The memory of DuckDB includes the Python process that runs it.

## Credits

The design follows ScaupDB, and `bench/tpch.py` and `bench/run.py` are adapted from its scripts.
