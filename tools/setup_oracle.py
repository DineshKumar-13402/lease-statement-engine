"""One-time Oracle setup and full run. Passwords are typed here, hidden, and never saved."""
import getpass
import os
import re
import subprocess
import sys

import oracledb

from engine import ROOT, STAGE

DSN = os.environ.get("ORA_DSN", "localhost:1521/FREEPDB1")


def run(title, *args, env, ok=(0,)):
    print(f"\n== {title}")
    if subprocess.run([sys.executable, *args], cwd=ROOT, env=env).returncode not in ok:
        sys.exit(f"STOPPED at: {title}. See the text above.")


def main():
    if not (STAGE / "leases.csv").exists():
        sys.exit("Run RUN_ALL.bat first: it downloads and prepares the lease files.")
    print(f"Database: {DSN}\nNothing shows while you type a password. That is normal.")
    try:
        con = oracledb.connect(user="system", password=getpass.getpass("SYSTEM password (chosen when you installed Oracle): "), dsn=DSN)
    except oracledb.Error as e:
        sys.exit(f"Cannot connect: {e}\nCheck in Windows Services that OracleServiceFREE is running.")
    pw = getpass.getpass("Choose a password for the LEASE_STMT user (8 to 30 letters, digits or _): ")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{7,29}", pw):
        sys.exit("Start with a letter and use only letters, digits or _.")
    cur = con.cursor()
    cur.execute("SELECT COUNT(*) FROM dba_users WHERE username = 'LEASE_STMT'")
    verb = "ALTER" if cur.fetchone()[0] else "CREATE"
    cur.execute(f'{verb} USER LEASE_STMT IDENTIFIED BY "{pw}" QUOTA UNLIMITED ON users')
    cur.execute("GRANT DB_DEVELOPER_ROLE TO LEASE_STMT")
    con.close()

    env = {**os.environ, "ORA_PASSWORD": pw, "ORA_DSN": DSN}
    run("Load Oracle", "tools/load_oracle.py", env=env)
    run("Statements", "tools/run_report.py", "--limit", "1000", "--engine", "oracle", env=env)
    print("\nALL DONE ON ORACLE.")

if __name__ == "__main__":
    main()
