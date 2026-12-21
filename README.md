# Lease statement engine

One lease, one page, one PDF. This project builds monthly customer statements with Oracle SQL and Oracle BI Publisher, from real public car-lease data.

![English and French statements](samples/statement.png)

## Results

Measured on my laptop, on real SEC filings:

- **1,000 statements in 15.1 seconds, 0 failures.** Every PDF is exactly one page.
- **One template, two languages.** Labels come from a table. Number formats follow the locale: `1,099.00` in English, `1 099,00` in French.
- **1,000 statement rows from Oracle in 0.6 seconds**, with last month beside this month.

See a [sample statement](samples/sample_statement.pdf) and [three in French](samples/statements_fr.pdf).

## Data

When a finance company in the US sells bonds backed by car leases, it must publish every lease each month with the regulator, the SEC. This project uses the September and October 2026 files of BMW Vehicle Lease Trust 2026-1 (Form ABS-EE), 68,472 lease records. They hold no names, addresses or bank details. Credit score and income fields are in them, but are not loaded because no statement needs them.

This is an independent student project. It is not connected to BMW, Volkswagen, any lessor or any bank.
The statements are demonstrations, not bills.

## How it works

1. **Load.** Each file is over 100 MB of XML, so it is read as a stream. A missing field, an unreadable value or a repeated lease stops the load.
2. **Query.** One SQL statement returns one row per active lease, with last month joined beside it.
3. **Split.** Each lease becomes its own small XML file.
4. **Render.** BI Publisher fills one RTF template and writes one PDF per lease. A bad document is reported and does not stop the others.

`sql/2_bursting.sql` is the bursting definition for a BI Publisher server. It has not been run on a server.

## Design decisions

- **`Payments still to come` is calculated:** monthly payment x months left. The balance field in the filing is the securitization value. That is an investor figure and means nothing to a customer.
- **Any late day changes the message.** The first version told a customer who was 20 days late that the account was up to date.
- **The progress bar is 20 table cells** coloured by a condition, so it stays sharp in print and needs no chart engine.
- **Every job is logged** in `job_log` through a PL/SQL package with autonomous transactions, so a failed run keeps its log row.

## A BI Publisher fault worth knowing

The first template failed with a `NullPointerException` and no useful message. The cause was the order of the RTF header: BI Publisher 12.2 fails when a section command stands before the footer. It also ignores the page size without an `\info` block. A test now guards both.

## Run it

You need Windows, Python 3.10 or later, Oracle BI Publisher Desktop 12.2.1.4 and Java 8. Oracle Database Free is needed only for step 3.

1. `RUN_ALL.bat` downloads the public files from sec.gov, loads every lease and builds the report data.
2. `MAKE_PDFS.bat` creates the documents with BI Publisher Desktop's own Java libraries.
3. `RUN_ORACLE.bat` creates the `LEASE_STMT` user in Oracle, loads the data and runs the same SQL there.

The SQL is written for Oracle. Without `--engine oracle` it runs offline on DuckDB, which proves the logic and the numbers but not Oracle speed.

Tests: `python -m pytest tests`. They use tiny made-up files with known answers, never the real filings, and need neither Oracle nor BI Publisher.

| Folder | What is in it |
|---|---|
| `sql` | The report query and the bursting query |
| `template` | The RTF template |
| `db` | Tables, view, indexes and the PL/SQL job log |
| `tools` | Loader, report runner, template builder and Java renderer |
| `config` | Filings and the English and French labels |
| `tests` | Checks on small made-up files |
| `samples` | Real output |
