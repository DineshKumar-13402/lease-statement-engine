"""Run the report SQL on Oracle, or offline on DuckDB for checks without a database.

The .sql files are written for Oracle. Offline mode translates them with sqlglot, so it
proves the logic and the numbers, not Oracle syntax or Oracle speed.
"""
import logging
import os
import re
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGE = Path(os.environ.get("LEASE_STAGE", ROOT / "stage"))   # CSV files made by load_filings.py
CONFIG = ROOT / "config"
SOURCES = {"filings": STAGE, "leases": STAGE, "labels": CONFIG}
logging.getLogger("sqlglot").setLevel(logging.ERROR)


def split_script(text):
    """PL/SQL blocks end with a line holding only '/', every other statement ends with ';'."""
    out, buf = [], []
    for line in text.splitlines():
        if not buf and (not line.strip() or line.lstrip().startswith("--") or line.strip() == "/"):
            continue
        head = buf[0] if buf else line
        plsql = re.match(r"\s*(CREATE OR REPLACE (FUNCTION|PROCEDURE|PACKAGE|TRIGGER)|BEGIN|DECLARE)\b", head, re.I)
        if plsql and line.strip() == "/":
            out.append("\n".join(buf))
            buf = []
            continue
        buf.append(line)
        if not plsql and line.rstrip().endswith(";"):
            out.append("\n".join(buf).rstrip()[:-1])
            buf = []
    if buf:
        raise ValueError(f"unterminated statement: {buf[0]}")
    return out


class DuckEngine:
    name = "duckdb"

    def __init__(self):
        import duckdb
        import sqlglot
        self.sg = sqlglot
        self.con = duckdb.connect()
        self.con.execute("CREATE TABLE dual AS SELECT 'X' AS dummy")
        for stmt in split_script((ROOT / "db/01_schema.sql").read_text()):
            self.con.execute(sqlglot.transpile(stmt, read="oracle", write="duckdb")[0])
        for table, folder in SOURCES.items():
            path = str(folder / f"{table}.csv").replace("'", "''")
            self.con.execute(f"INSERT INTO {table} BY NAME SELECT * FROM read_csv('{path}', header=true, all_varchar=true, nullstr='')")

    def query(self, sql, params):
        exp = self.sg.exp

        def bind(node):
            if isinstance(node, exp.Placeholder) and node.name:
                v = params[node.name.lower()]
                if isinstance(v, date):
                    return exp.cast(exp.Literal.string(v.isoformat()), "date")
                return exp.null() if v is None else exp.convert(v)
            return node
        cur = self.con.execute(self.sg.parse_one(sql, read="oracle").transform(bind).sql(dialect="duckdb"))
        cols = [c[0].upper() for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]

    def start(self, name):
        return None

    def finish(self, run_id, status, rows, message):
        pass


class OracleEngine:
    name = "oracle"

    def __init__(self):
        import oracledb
        oracledb.defaults.fetch_decimals = True
        oracledb.defaults.arraysize = 5000
        self.con = oracledb.connect(user=os.environ.get("ORA_USER", "LEASE_STMT"), password=os.environ["ORA_PASSWORD"],
                                    dsn=os.environ.get("ORA_DSN", "localhost:1521/FREEPDB1"))

    def query(self, sql, params):
        used = {m.lower() for m in re.findall(r":(\w+)", re.sub(r"--.*", "", sql))}
        binds = {k: (datetime(v.year, v.month, v.day) if isinstance(v, date) else v) for k, v in params.items() if k in used}
        with self.con.cursor() as cur:
            cur.execute(sql, binds)
            cols = [c[0].upper() for c in cur.description]
            return [dict(zip(cols, r)) for r in cur]

    def start(self, name):
        return self.con.cursor().callfunc("pkg_job.start_job", int, [name])

    def finish(self, run_id, status, rows, message):
        self.con.cursor().callproc("pkg_job.finish_job", [run_id, status, rows, message])


def engine(name):
    return OracleEngine() if name == "oracle" else DuckEngine()
