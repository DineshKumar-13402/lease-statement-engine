"""Checks on the code, using tiny made-up files whose answers are known.

No test needs Oracle, BI Publisher or a download.
"""
import importlib
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]


@pytest.fixture(scope="session")
def env(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("fx")
    os.environ["LEASE_RAW"], os.environ["LEASE_STAGE"] = str(tmp / "raw"), str(tmp / "stage")
    import make_fixture
    make_fixture.main(tmp / "raw")
    mods = {}
    for m in ("engine", "load_filings", "run_report", "rtf", "build_template"):
        mods[m] = importlib.reload(importlib.import_module(m))
    mods["load_filings"].main()
    mods["eng"] = mods["engine"].DuckEngine()
    mods["tmp"] = tmp
    return mods


def test_loader_keeps_every_lease_and_rare_fields(env):
    r = env["eng"].query("SELECT filing_id, COUNT(*) AS n, COUNT(termination_code) AS t FROM leases GROUP BY filing_id ORDER BY 1", {})
    assert [(x["N"], x["T"]) for x in r] == [(300, 0), (300, 10)]


def test_loader_reads_dates_and_never_stores_credit_scores(env):
    head = (env["tmp"] / "stage/leases.csv").read_text().splitlines()[0]
    assert "credit" not in head
    clean = env["load_filings"].clean
    assert clean("month", "02/2029") == "2029-02-01" and clean("date", "10-31-2026") == "2026-10-31"
    with pytest.raises(ValueError):
        clean("num", "abc")


def test_loader_rejects_a_file_without_a_required_field(env, tmp_path, monkeypatch):
    folder = tmp_path / "bmw_2026_10"
    folder.mkdir()
    (folder / "a.xml").write_text("<assetData><assets><assetNumber>1</assetNumber></assets></assetData>")
    monkeypatch.setattr(env["load_filings"], "RAW", tmp_path)
    with pytest.raises(SystemExit, match="days_late: not in the file"):
        env["load_filings"].main({"BMW_2026_10"})
    env["load_filings"].RAW = env["tmp"] / "raw"
    env["load_filings"].main()


def test_statement_has_one_page_per_active_lease_and_both_languages(env):
    rr = env["run_report"]
    en, fr = (rr.statement(env["eng"], "BMW_2026_10", "BMW_2026_09", lang=x) for x in ("EN", "FR"))
    ids = [x.findtext("ASSET_NUMBER") for x in en.findall("G_LEASE")]
    assert len(ids) == len(set(ids)) == 290
    assert en.findtext("G_LBL/TITLE") == "Lease statement" and fr.findtext("G_LBL/TITLE") == "Relevé de location"
    assert len(en.find("G_LBL")) == len(fr.find("G_LBL"))
    colours = {x.findtext("DAYS_LATE"): x.findtext("STATUS_COLOUR") for x in en.findall("G_LEASE")}
    assert (colours["0"], colours["30"], colours["35"], colours["61"]) == ("GREEN", "AMBER", "AMBER", "RED")


def test_bursting_matches_the_statements(env):
    rr, p = env["run_report"], {"p_filing": "BMW_2026_10", "p_asset": None, "p_lang": "EN"}
    keys = [r["KEY"] for r in env["eng"].query(rr.sql("2_bursting"), p)]
    assert keys == [x.findtext("ASSET_NUMBER") for x in rr.statement(env["eng"], "BMW_2026_10", "BMW_2026_09").findall("G_LEASE")]


def test_template_on_disk_is_current_and_keeps_the_order_bi_publisher_needs(env):
    """A section command before the footer made BI Publisher 12.2 fail with a NullPointerException."""
    bt = env["build_template"]
    text = env["rtf"].rtf(bt.statement(), bt.FOOT, bt.LANDSCAPE)
    env["rtf"].check_tags(text)
    assert bt.TEMPLATE.read_text(encoding="ascii") == text, "run tools/build_template.py"
    assert "\\sectd" not in text and text.index("\\info") < text.index("\\paperw") < text.index("\\footerr")


def test_every_template_field_exists_in_the_data(env):
    """Filling the template stops on a missing field, so this proves the names."""
    rtf, blocks = env["rtf"], env["build_template"].statement()
    root = env["run_report"].statement(env["eng"], "BMW_2026_10", "BMW_2026_09", limit=12)
    for b in blocks:
        for c in b["cells"]:
            c["t"] = rtf.ATTR.sub(lambda m: f"[[{m[1]}|{m[2]}]]", c["t"])
    text = " ".join(c["t"] for b in rtf.expand(blocks, root) for c in b["cells"])
    assert "<?" not in text
