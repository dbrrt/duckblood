# /// script
# requires-python = ">=3.10"
# dependencies = ["duckdb==2.0.1"]
# ///
"""Compares queries around the edges of what duckblood supports with DuckDB, on TPC-H data.

    uv run bench/extra.py [--sf 0.1] [--binary duckblood] [--threads 1 8]
"""
import argparse, csv, io, subprocess
import duckdb
import tpch

QUERIES = """
SELECT count(*), min(l_shipdate), max(l_shipdate), sum(l_quantity), avg(l_tax) FROM lineitem
SELECT count(*), sum(l_quantity), min(l_shipdate), avg(l_discount) FROM lineitem WHERE l_quantity > 1000
SELECT l_partkey, count(*) AS n, sum(l_extendedprice) AS s FROM lineitem GROUP BY l_partkey ORDER BY s DESC, l_partkey LIMIT 10
SELECT l_orderkey, sum(l_quantity) AS q FROM lineitem GROUP BY l_orderkey ORDER BY q DESC, l_orderkey LIMIT 10
SELECT l_partkey, l_shipdate, count(*) AS n FROM lineitem GROUP BY l_partkey, l_shipdate ORDER BY n DESC, l_partkey, l_shipdate LIMIT 10
SELECT c_custkey, count(o_orderkey) AS n, sum(o_totalprice) AS s FROM customer LEFT JOIN orders ON c_custkey = o_custkey AND o_orderdate < DATE '1993-01-01' GROUP BY c_custkey ORDER BY c_custkey
SELECT c_nationkey, count(o_orderkey) AS n, sum(o_totalprice) AS s, sum(o_shippriority) + 1 AS t FROM customer LEFT JOIN orders ON c_custkey = o_custkey AND o_totalprice > 400000 GROUP BY c_nationkey HAVING count(o_orderkey) >= 0 ORDER BY c_nationkey
SELECT c_nationkey, count(*) AS n, count(o_orderkey) AS m, max(o_orderdate) AS d FROM customer LEFT JOIN orders ON c_custkey = o_custkey GROUP BY c_nationkey ORDER BY c_nationkey
SELECT count(o_orderkey) AS n, count(*) AS m FROM customer LEFT JOIN orders ON c_custkey = o_custkey AND o_totalprice < 0
SELECT c_custkey, o_orderkey, o_totalprice FROM customer LEFT JOIN orders ON c_custkey = o_custkey WHERE c_custkey < 20 ORDER BY c_custkey, o_orderkey
SELECT c_mktsegment, count(DISTINCT c_nationkey) AS n, count(*) AS m, sum(c_acctbal) AS s FROM customer GROUP BY c_mktsegment ORDER BY c_mktsegment
SELECT DISTINCT o_orderstatus, o_orderpriority FROM orders ORDER BY 1, 2
SELECT n_name, r_name FROM nation, region WHERE n_regionkey = r_regionkey ORDER BY n_name
SELECT count(*) AS n FROM nation, region
SELECT n_name FROM nation WHERE n_regionkey NOT IN (SELECT r_regionkey FROM region WHERE r_name LIKE 'A%') ORDER BY n_name
SELECT count(*) AS n FROM orders WHERE NOT EXISTS (SELECT * FROM lineitem WHERE l_orderkey = o_orderkey AND l_quantity > 45)
SELECT count(*) AS n FROM part WHERE p_name LIKE '%green%' OR p_name LIKE 'almond%' OR p_type LIKE '%BRASS'
SELECT count(*) AS n FROM part WHERE p_name LIKE '%re_n%' AND NOT p_name LIKE '%blue%red%'
SELECT o_orderpriority, sum(CASE WHEN o_totalprice > 100000 THEN 1 ELSE 0 END) AS n, avg(o_totalprice) AS a FROM orders GROUP BY o_orderpriority HAVING count(*) > 10 ORDER BY n DESC
SELECT substring(c_phone from 1 for 2) AS k, count(*) AS n FROM customer GROUP BY k ORDER BY k
SELECT extract(year FROM o_orderdate) AS y, count(*) AS n FROM orders GROUP BY y ORDER BY y
SELECT s_name, s_comment FROM supplier ORDER BY s_acctbal DESC, s_name LIMIT 5
SELECT c_name, c_acctbal, c_acctbal * -2 AS x, c_acctbal / 3 AS y FROM customer WHERE c_acctbal < -900 ORDER BY c_custkey
SELECT a.n_name, b.n_name FROM nation a, nation b WHERE a.n_regionkey = b.n_regionkey AND a.n_nationkey < b.n_nationkey ORDER BY 1, 2
SELECT p_brand, max(p_retailprice) AS m FROM part WHERE p_size IN (1, 5, 9) GROUP BY p_brand ORDER BY m DESC, p_brand LIMIT 3
SELECT l_orderkey FROM lineitem WHERE l_orderkey < 0
""".strip().splitlines()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--sf", type=float, default=0.1)
    p.add_argument("--binary", default=str(tpch.ROOT / "duckblood"))
    p.add_argument("--threads", type=int, nargs="+", default=[1, 8])
    a = p.parse_args()
    load = (tpch.generate(a.sf) / "load.sql").read_text()
    con = duckdb.connect()
    con.execute(load)
    wrong = 0
    for query in QUERIES:
        expected = con.execute(query).fetchall()
        for threads in a.threads:
            used = "".join(s + ";\n" for s in load.split(";\n") if s and (s.split()[2] if s.startswith("CREATE") else s.split()[1]) in query)
            out = subprocess.run([a.binary, "--threads", str(threads), "-c", used + query], capture_output=True, text=True)
            rows = list(csv.reader(io.StringIO(out.stdout)))[1:]
            if out.returncode or not tpch.same(rows, expected):
                wrong += 1
                print(f"@{threads} {query}\n  duckblood {out.stderr.strip()[:300] or rows[:3]}\n  DuckDB    {expected[:3]}")
    print(f"{wrong} differences" if wrong else f"{len(QUERIES) * len(a.threads)} results are equal")
    raise SystemExit(wrong > 0)


if __name__ == "__main__":
    main()
