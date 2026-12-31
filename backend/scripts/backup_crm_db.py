"""Local CRM database backup and RUDRA rollback helper.

This script does not deploy and does not print secrets.
Run from the repository root:

  python backend/scripts/backup_crm_db.py backup
  python backend/scripts/backup_crm_db.py rollback-rudra

backup writes a timestamped dump under backups/.
rollback-rudra restores Alembic to 0047_rudra_ops after a 0048 upgrade.
A full RUDRA table rollback is 0046_scheme_targets and drops RUDRA tables.
"""

from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKUP_DIR = ROOT / "backups"


def run(command: list[str]) -> None:
    completed = subprocess.run(command, cwd=ROOT, check=False)
    if completed.returncode != 0:
        raise SystemExit(completed.returncode)


def backup() -> Path:
    BACKUP_DIR.mkdir(exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    target = BACKUP_DIR / f"rupeedial-crm-{stamp}.sql"
    with target.open("w", encoding="utf-8") as handle:
        completed = subprocess.run(
            ["docker", "compose", "exec", "-T", "db", "pg_dump", "-U", "rupeedial", "-d", "rupeedial_crm"],
            cwd=ROOT,
            stdout=handle,
            check=False,
        )
    if completed.returncode != 0:
        target.unlink(missing_ok=True)
        raise SystemExit(completed.returncode)
    print(f"Backup written to {target}")
    return target


def rollback_rudra() -> None:
    print("Rolling Alembic back to 0047_rudra_ops. This keeps Phase 2 RUDRA tables.")
    run(["docker", "compose", "exec", "-T", "api", "alembic", "downgrade", "0047_rudra_ops"])
    print("Rollback finished. Restart is not required for the local API volume mount.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Backup the local CRM database or roll back the Milestone 1 migration.")
    parser.add_argument("action", choices=("backup", "rollback-rudra"))
    args = parser.parse_args()
    if args.action == "backup":
        backup()
        return
    rollback_rudra()


if __name__ == "__main__":
    sys.exit(main())
