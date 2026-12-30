# /// script
# requires-python = ">=3.10"
# dependencies = ["duckdb==2.0.1"]
# ///
"""The 22 TPC-H queries on duckblood, ScaupDB and DuckDB, as a Markdown table.

    uv run bench/run.py [--sf 1] [--threads 1 8] [--rounds 3] [--runs 5] [--scaupdb PATH] [--only Q1 Q6]

All programs load the same CSV into memory and run the same SQL, each in a process of its own.
Every result must equal the one of DuckDB, or the script stops. A time covers parsing, planning,
running and handing over the result. The order of the programs changes from round to round. The
memory of DuckDB contains the Python that runs it. Adapted from bench/run.py of ScaupDB,
https://github.com/dbrrt/scaupdb.
"""
import argparse, csv, io, json, math, os, pathlib, platform, re, statistics, subprocess, sys, tempfile, time
import duckdb
import tpch

ROOT = pathlib.Path(__file__).resolve().parent.parent
MAX_RSS = 2**20 if sys.platform == "darwin" else 2**10  # macOS counts bytes, Linux KB


def measure(command):
    """Runs a program to its end: its stdout, its lines on stderr and its peak memory in MB."""
    with tempfile.TemporaryFile("w+") as out, tempfile.TemporaryFile("w+") as err:
        child = subprocess.Popen([str(c) for c in command], stdout=out, stderr=err)
        _, status, usage = os.wait4(child.pid, 0)
        child.returncode = os.waitstatus_to_exitcode(status)
        out.seek(0), err.seek(0)
        if child.returncode:
            sys.exit(f"{command[0]} failed: {err.read()}")
        return out.read(), err.read().splitlines(), usage.ru_maxrss / MAX_RSS


def run_program(binary, script, threads, a):
    """duckblood or ScaupDB, which have the same options and timer lines."""
    out, err, memory = measure([binary, "--threads", threads, "--repeat", a.runs, "--timer", script])
    timed = [line.split() for line in err]
    selects = [int(t) / 1e6 for s, t in timed if s == "select"]
    return {
        "load": sum(int(t) / 1e6 for s, t in timed if s == "copy"),
        "times": [selects[i:i + a.runs] for i in range(0, len(selects), a.runs)],
        "rows": list(csv.reader(io.StringIO(out))), "memory": memory,
    }


def run_duckdb(script, threads, a):
    out, _, memory = measure([sys.executable, __file__, "--worker", script, "--threads", threads, "--runs", a.runs, *(["--only", *a.only] if a.only else [])])
    return json.loads(out) | {"memory": memory}


def worker(script, threads, a):
    con = duckdb.connect()
    con.execute(f"SET threads={threads}")
    answer = {"load": 0, "times": [], "results": []}
    for statement in pathlib.Path(script).read_text().split(";\n"):
        begin = time.perf_counter()
        if statement.startswith("COPY"):
            con.execute(statement)
            answer["load"] += (time.perf_counter() - begin) * 1e3
        elif statement.startswith("CREATE"):
            con.execute(statement)
    for query in chosen(a).values():
        times = []
        for _ in range(a.runs):
            begin = time.perf_counter()
            result = con.execute(query).fetchall()
            times.append((time.perf_counter() - begin) * 1e3)
        answer["times"].append(times)
        answer["results"].append([[v if isinstance(v, float) else tpch.text(v) for v in row] for row in result])
    print(json.dumps(answer))


def chosen(a):
    return {n: q for n, q in tpch.queries().items() if not a.only or n in a.only}


def check(name, queries, rows, results):
    for query, result in zip(queries, results):
        mine, rows = rows[1:1 + len(result)], rows[1 + len(result):]
        if not tpch.same(mine, result):
            sys.exit(f"{query}: the results differ\n{name} {mine[:3]}\nDuckDB {result[:3]}")
    if rows:
        sys.exit(f"{name} printed rows that DuckDB does not have: {rows[:3]}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sf", type=float, default=1)
    p.add_argument("--threads", type=int, nargs="+", default=[1, 8])
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--runs", type=int, default=5)
    p.add_argument("--only", nargs="+", metavar="Q")
    p.add_argument("--scaupdb", help="the ScaupDB binary; without it, only duckblood and DuckDB run")
    p.add_argument("--worker", help=argparse.SUPPRESS)
    a = p.parse_args()
    if a.worker:
        return worker(a.worker, a.threads[0], a)

    queries = chosen(a)
    prepare = (tpch.generate(a.sf) / "load.sql").read_text()
    for path in re.findall(r"FROM '([^']+)'", prepare):
        with open(path, "rb") as f:  # all programs read it from the page cache
            while f.read(1 << 24):
                pass
    script = ROOT / "bench" / "data" / "run.sql"
    script.write_text(prepare + ";\n".join(queries.values()) + ";\n")
    engines = {"duckblood": lambda t: run_program(ROOT / "duckblood", script, t, a)}
    if a.scaupdb:
        engines["ScaupDB"] = lambda t: run_program(a.scaupdb, script, t, a)
    engines["DuckDB"] = lambda t: run_duckdb(script, t, a)

    names = list(engines)
    cells = {}
    for threads in a.threads:
        for turn in range(a.rounds):
            order = names[turn % len(names):] + names[:turn % len(names)]
            done = {name: engines[name](threads) for name in order}
            for name in names:
                d = done[name]
                if name != "DuckDB":
                    check(name, queries, d["rows"], done["DuckDB"]["results"])
                for query, times in zip(queries, d["times"]):
                    cells.setdefault((query, threads, name), []).extend(times)
                cells.setdefault(("CSV load", threads, name), []).append(d["load"])
                cells.setdefault(("Peak memory, MB", threads, name), []).append(d["memory"])

    middle = {k: statistics.median(v) for k, v in cells.items()}
    print(f"{platform.platform()}; DuckDB {duckdb.__version__}; scale factor {a.sf:g}; medians of {a.rounds} x {a.runs} runs, in ms\n")
    print("| |" + "".join(f" {n}, {t} thr |" for t in a.threads for n in names))
    print("| --- |" + " ---: |" * (len(names) * len(a.threads)))
    line = lambda title, f, form: print(f"| {title} |" + "".join(f" {form.format(f(t, n))} |" for t in a.threads for n in names))
    for query in queries:
        line(query, lambda t, n: middle[query, t, n], "{:.1f}")
    line("Sum of the queries", lambda t, n: sum(middle[q, t, n] for q in queries), "{:.1f}")
    line("Geometric mean", lambda t, n: math.exp(statistics.mean(math.log(middle[q, t, n]) for q in queries)), "{:.2f}")
    line("CSV load", lambda t, n: middle["CSV load", t, n], "{:.0f}")
    line("Peak memory, MB", lambda t, n: middle["Peak memory, MB", t, n], "{:.0f}")


if __name__ == "__main__":
    main()
