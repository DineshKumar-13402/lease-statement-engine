"""Create the tables in Oracle, load the staged files, then build indexes and PL/SQL.

Needs ORA_PASSWORD in the environment. Re-running drops and rebuilds everything.
"""
import csv
import re
import time
from datetime import datetime
from decimal import Decimal

import oracledb

from engine import ROOT, SOURCES, OracleEngine, split_script


def main():
    schema = (ROOT / "db/01_schema.sql").read_text()
    types = {}
    for table, body in re.findall(r"CREATE TABLE (\w+) \((.*?)\n\);", schema, re.S):
        types[table] = dict(re.findall(r"^\s+(\w+)\s+(NUMBER|DATE|VARCHAR2)", body, re.M))
    make = {"NUMBER": Decimal, "DATE": lambda v: datetime.strptime(v, "%Y-%m-%d"), "VARCHAR2": str}
    bind = {"NUMBER": oracledb.DB_TYPE_NUMBER, "DATE": oracledb.DB_TYPE_DATE, "VARCHAR2": 200}

    con = OracleEngine().con
    cur = con.cursor()
    cur.execute("DROP VIEW IF EXISTS v_leases")
    for t in ["job_log", *SOURCES]:
        cur.execute(f"DROP TABLE IF EXISTS {t} CASCADE CONSTRAINTS PURGE")
    for stmt in split_script(schema):
        cur.execute(stmt)
    for t, folder in SOURCES.items():
        t0, n, batch = time.perf_counter(), 0, []
        with open(folder / f"{t}.csv", encoding="utf-8", newline="") as f:
            r = csv.reader(f)
            cols = next(r)
            conv = [make[types[t][c]] for c in cols]
            # Give Oracle the types, because a batch can hold only empty values in a rare column.
            sizes = [bind[types[t][c]] for c in cols]
            sql = f"INSERT INTO {t} ({', '.join(cols)}) VALUES ({', '.join(f':{i + 1}' for i in range(len(cols)))})"
            for row in r:
                batch.append([None if v == "" else fn(v) for fn, v in zip(conv, row)])
                if len(batch) == 5000:
                    cur.setinputsizes(*sizes)
                    cur.executemany(sql, batch)
                    n, batch = n + len(batch), []
            if batch:
                cur.setinputsizes(*sizes)
                cur.executemany(sql, batch)
                n += len(batch)
        con.commit()
        print(f"{t:18s}{n:>9,} rows {time.perf_counter() - t0:6.1f}s")
    for stmt in split_script((ROOT / "db/02_indexes_and_plsql.sql").read_text()):
        cur.execute(stmt)
    cur.execute("SELECT name, line, text FROM user_errors ORDER BY name, sequence")
    errors = cur.fetchall()
    for e in errors:
        print("COMPILE ERROR", *e)
    raise SystemExit(1 if errors else 0)


if __name__ == "__main__":
    main()
