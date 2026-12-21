"""Turn the SEC lease files (Exhibit 102, over 100 MB of XML each) into two clean CSV files.

The XML is read as a stream, so memory use stays small. A profile of every field found is
written to stage/profile_<filing>.txt: how often it is filled and which values it holds.
"""
import csv
import os
import re
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from lxml import etree

from engine import CONFIG, ROOT, STAGE

RAW = Path(os.environ.get("LEASE_RAW", ROOT / "data"))

# column: (type, pattern for the SEC element name, required)
FIELDS = {
    "asset_number": ("text", r"assetnumber", True),
    "origination_date": ("month", r"originationdate", True),
    "acquisition_cost": ("num", r"acquisitioncost(amount)?", False),
    "original_term": ("num", r"originalleaseterm(number)?", True),
    "scheduled_end": ("month", r"scheduledterminationdate", True),
    "vehicle_make": ("text", r"vehiclemanufacturername", True),
    "vehicle_model": ("text", r"vehiclemodelname", True),
    "model_year": ("num", r"vehiclemodelyear", True),
    "new_used": ("text", r"vehiclenewused(code)?", False),
    "vehicle_type": ("text", r"vehicletype(code)?", False),
    "vehicle_value": ("num", r"vehiclevalue(amount)?", True),
    "base_rv": ("num", r"baseresidual(value)?(amount)?", True),
    "contract_rv": ("num", r"contract(ual)?residual(value)?(amount)?", True),
    "state_code": ("text", r"(lessee|obligor)geographiclocation", False),
    "remaining_term": ("num", r"remainingterm(tomaturity)?(number)?", True),
    "sec_value_begin": ("num", r"reportingperiodsecuritizationvalue(amount)?", False),
    "discount_rate": ("num", r"securitization(value)?discountrate", False),
    "next_payment": ("num", r"nextreportingperiodpayment(amount)?due(amount)?|nextreportingperiodpaymentamount", True),
    "balance_end": ("num", r"reportingperiod(actual)?end(ing)?(actual)?balance(amount)?", True),
    "scheduled_payment": ("num", r"reportingperiodscheduledpayment(amount)?", True),
    "paid_amount": ("num", r"totalactual(amountpaid|paidamount|amount)", True),
    "other_collected": ("num", r"(actual)?other(amounts?)?collected(amount)?|actualotherscollectedamount", False),
    "sec_value_end": ("num", r"reportingperiodend(ing)?actualsecuritization(value)?(amount)?", True),
    "advanced_amount": ("num", r"servicer(advanced|advance)(amount)?", False),
    "paid_through": ("date", r"paidthroughdate", False),
    "zero_balance_date": ("month", r"zerobalance(effective)?date", False),
    "zero_balance_code": ("text", r"zerobalancecode", False),
    "days_late": ("num", r"currentdelinquency(status)?", True),
    "charge_off": ("num", r"charge(d)?offs?(amount)?", False),
    "months_extended": ("num", r"leaseextended|leaseextension(number)?", False),
    "termination_code": ("text", r"termination(indicator)?(code)?", False),
    "excess_fees": ("num", r"excessfees?(amount)?", False),
    "liquidation_proceeds": ("num", r"liquidationproceeds(amount)?", False),
}


def column_for(name):
    """The column an XML element belongs to, or None. Two matches would be a mapping mistake."""
    hits = [c for c, (_, pattern, _) in FIELDS.items() if re.fullmatch(pattern, name.lower())]
    if len(hits) > 1:
        raise SystemExit(f"{name} matches more than one column: {hits}")
    return hits[0] if hits else None


def clean(kind, text):
    text = (text or "").strip()
    if not text:
        return ""
    if kind == "num":
        try:
            return format(Decimal(text), "f")
        except InvalidOperation:
            raise ValueError(f"not a number: {text!r}") from None
    if kind in ("month", "date"):
        for fmt in ("%m/%Y", "%m-%Y", "%m-%d-%Y", "%m/%d/%Y", "%Y-%m-%d", "%Y-%m"):
            try:
                return datetime.strptime(text, fmt).strftime("%Y-%m-%d")
            except ValueError:
                pass
        raise ValueError(f"not a date: {text!r}")
    return text


def records(path):
    """Yield {xml name: text} per lease. A lease is any element that directly holds an assetNumber."""
    for _, el in etree.iterparse(str(path), events=("end",), huge_tree=True):
        if any(etree.QName(c).localname == "assetNumber" for c in el if isinstance(c.tag, str)):
            yield {etree.QName(c).localname: c.text for c in el if isinstance(c.tag, str)}
            el.clear()
            while el.getprevious() is not None:
                del el.getparent()[0]


def load_one(filing, writer):
    folder = RAW / filing["folder"]
    files = sorted(folder.glob("*102*.xml"), key=lambda p: p.stat().st_size, reverse=True) or \
        sorted(folder.glob("*.xml"), key=lambda p: p.stat().st_size, reverse=True)
    if not files:
        raise SystemExit(f"no XML in {folder}; run RUN_ALL.bat first")
    t0, n = time.perf_counter(), 0
    filled, values, seen, mapping, bad = Counter(), defaultdict(Counter), set(), {}, []
    for rec in records(files[0]):
        row = {"filing_id": filing["filing_id"]}
        for name, text in rec.items():
            if name not in mapping:                      # some fields appear only on a few leases
                mapping[name] = column_for(name)
            text = (text or "").strip()
            if text:
                filled[name] += 1
                if mapping[name] and (text in values[name] or len(values[name]) < 200):
                    values[name][text] += 1
            col = mapping[name]
            if col:
                try:
                    row[col] = clean(FIELDS[col][0], text)
                except ValueError as e:
                    bad.append(f"{name}: {e}")
        if row["asset_number"] in seen:
            raise SystemExit(f"lease {row['asset_number']} appears twice in {filing['filing_id']}")
        seen.add(row["asset_number"])
        writer.writerow(row)
        n += 1
    if not n:
        raise SystemExit(f"no leases found in {files[0]}")
    cols = Counter(c for c in mapping.values() if c)
    problems = [f"{c}: not in the file" for c, (_, _, req) in FIELDS.items() if req and c not in cols]
    problems += [f"{c}: more than one element" for c, k in cols.items() if k > 1]
    if problems:
        raise SystemExit("field mapping needs attention:\n  " + "\n  ".join(problems)
                         + "\nElements in the file: " + ", ".join(sorted(mapping)))
    if bad:
        raise SystemExit(f"{len(bad)} values could not be read, first: {bad[0]}")
    lines = [f"{filing['filing_id']}: {n:,} leases from {files[0].name}", ""]
    for name in sorted(filled, key=lambda k: -filled[k]):
        top = ", ".join(f"{v}={c:,}" for v, c in values[name].most_common(8))
        lines.append(f"{name:55s}{(mapping[name] or '(not loaded)'):24s}{filled[name] / n:7.1%}  {top}")
    (STAGE / f"profile_{filing['filing_id']}.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"{filing['filing_id']:14s}{n:>9,} leases {time.perf_counter() - t0:6.1f}s")
    return n


def main(only=None):
    STAGE.mkdir(parents=True, exist_ok=True)
    with open(CONFIG / "filings.csv", encoding="utf-8", newline="") as f:
        filings = [r for r in csv.DictReader(f) if not only or r["filing_id"] in only]
    with open(STAGE / "leases.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["filing_id", *FIELDS], restval="")
        w.writeheader()
        total = sum(load_one(x, w) for x in filings)
    with open(STAGE / "filings.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ["filing_id", "issuer", "period_end", "kind", "source_url"], extrasaction="ignore")
        w.writeheader()
        w.writerows(filings)
    print(f"{'total':14s}{total:>9,} rows -> stage/leases.csv")


if __name__ == "__main__":
    main(set(sys.argv[1:]))
