"""Write the XML for the lease statements.

  python tools/run_report.py [--limit 1000] [--asset NUMBER] [--lang FR] [--split]

--split also writes one XML per lease, for bursting. Add --engine oracle to use the real
database (default: offline DuckDB). Exit codes: 0 = done, 2 = the job failed.
"""
import argparse
import csv
import sys
import time
import traceback
from datetime import date, datetime

from lxml import etree

from engine import CONFIG, ROOT, engine

OUT = ROOT / "out"


def add(parent, tag, row, drop=()):
    node = etree.SubElement(parent, tag)
    for k, v in row.items():
        if k in drop:
            continue
        child = etree.SubElement(node, k)
        if v is None:
            continue
        # BI Publisher only formats dates that arrive in this canonical form.
        child.text = (f"{v:%Y-%m-%d}T00:00:00" if isinstance(v, (date, datetime))
                      else str(int(v)) if isinstance(v, float) and v.is_integer()
                      else f"{v:f}" if hasattr(v, "as_tuple") else str(v))
    return node


def sql(name):
    return (ROOT / "sql" / f"{name}.sql").read_text(encoding="utf-8")


def statement(eng, filing, previous, asset=None, lang="EN", limit=None):
    root = etree.Element("DATA_DS")
    with open(CONFIG / "labels.csv", encoding="utf-8", newline="") as f:
        add(root, "G_LBL", {r["label_code"]: r["label_text"] for r in csv.DictReader(f) if r["lang_code"] == lang})
    rows = eng.query(sql("1_statement"), {"p_filing": filing, "p_previous": previous, "p_asset": asset})
    for r in rows[:limit]:
        add(root, "G_LEASE", r)
    return root


def save(root, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    etree.ElementTree(root).write(str(path), encoding="UTF-8", xml_declaration=True, pretty_print=True)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--engine", choices=["duckdb", "oracle"], default="duckdb")
    a.add_argument("--filing", default="BMW_2026_10")
    a.add_argument("--previous", default="BMW_2026_09")
    a.add_argument("--asset")
    a.add_argument("--limit", type=int)
    a.add_argument("--lang", choices=["EN", "FR"], default="EN")
    a.add_argument("--split", action="store_true", help="also write one XML per lease for bursting")
    o = a.parse_args()

    eng = engine(o.engine)
    run = eng.start("lease_statement")
    t0, code = time.perf_counter(), 0
    try:
        root = statement(eng, o.filing, o.previous, o.asset, o.lang, o.limit)
        path = OUT / f"xml/statements{'' if o.lang == 'EN' else '_fr'}.xml"
        rows = len(root.findall("G_LEASE"))
        if not rows:
            raise RuntimeError("no data returned; check the filing name and the load")
        if o.split:
            label = etree.tostring(root.find("G_LBL"))
            for x in root.findall("G_LEASE"):
                one = etree.Element("DATA_DS")
                one.append(etree.fromstring(label))
                one.append(etree.fromstring(etree.tostring(x)))
                save(one, OUT / f"xml/split/statement_{x.findtext('ASSET_NUMBER')}.xml")
        save(root, path)
        eng.finish(run, "OK", rows, str(path))
    except Exception as e:
        eng.finish(run, "FAILED", None, str(e))
        traceback.print_exc()
        sys.exit(2)                                      # the job failed; 1 is kept for a STOP decision
    print(f"{eng.name}: {rows:,} rows in {time.perf_counter() - t0:.1f}s -> {path.relative_to(ROOT)}")
    sys.exit(code)


if __name__ == "__main__":
    main()
