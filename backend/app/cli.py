"""Administrative command-line utilities.

Usage (after `alembic upgrade head`):
    python -m app.cli create-admin --username admin --email admin@example.invalid
    # password is read from ADMIN_INITIAL_PASSWORD or prompted securely
"""

from __future__ import annotations

import argparse
import os
import sys
from getpass import getpass

from sqlalchemy.exc import SQLAlchemyError

from app.core.database import SessionLocal
from app.core.errors import ApiError
from app.services.auth_service import bootstrap_admin


def create_admin(args: argparse.Namespace) -> int:
    username = args.username or os.getenv("ADMIN_INITIAL_USERNAME", "admin")
    email = args.email or os.getenv("ADMIN_INITIAL_EMAIL", "")
    full_name = args.full_name or os.getenv("ADMIN_INITIAL_FULL_NAME", "Administrator")
    password = args.password or os.getenv("ADMIN_INITIAL_PASSWORD", "")

    if not email:
        print("ERROR: provide --email or set ADMIN_INITIAL_EMAIL", file=sys.stderr)
        return 2
    if not password:
        if not sys.stdin.isatty():
            print("ERROR: provide ADMIN_INITIAL_PASSWORD in non-interactive mode", file=sys.stderr)
            return 2
        password = getpass("New administrator password: ")
        if password != getpass("Confirm password: "):
            print("ERROR: passwords do not match", file=sys.stderr)
            return 2

    with SessionLocal() as session:
        try:
            admin = bootstrap_admin(
                session,
                username=username,
                email=email,
                password=password,
                full_name=full_name,
            )
        except ApiError as exc:
            print(f"ERROR: {exc.message}", file=sys.stderr)
            return 1
        except SQLAlchemyError as exc:
            print(
                "ERROR: database unavailable. Run `alembic upgrade head` first "
                f"({type(exc).__name__}).",
                file=sys.stderr,
            )
            return 1

    print(f"Administrator '{admin.username}' created. No password was stored in plaintext.")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(prog="financemanager")
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create-admin", help="Create the first administrator account")
    create.add_argument("--username")
    create.add_argument("--email")
    create.add_argument("--full-name", dest="full_name")
    create.add_argument("--password", help="Prefer ADMIN_INITIAL_PASSWORD over a CLI argument")
    args = parser.parse_args()

    raise SystemExit(create_admin(args) if args.command == "create-admin" else 2)


if __name__ == "__main__":
    main()
