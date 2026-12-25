"""Administrative command-line utilities.

Usage (after `alembic upgrade head`):
    python -m app.cli create-admin --username admin --email admin@example.com
    python -m app.cli recover-admin
    # secrets, passwords and verification codes are prompted securely
"""

from __future__ import annotations

import argparse
import hmac
import os
import sys
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.errors import ApiError
from app.schemas.auth import AdminRecoveryRequest
from app.services import admin_recovery_service
from app.services.auth_service import bootstrap_admin


def create_admin(args: argparse.Namespace) -> int:
    username = args.username or os.getenv("ADMIN_INITIAL_USERNAME", "admin")
    email = args.email or os.getenv("ADMIN_INITIAL_EMAIL", "")
    full_name = args.full_name or os.getenv("ADMIN_INITIAL_FULL_NAME", "Administrator")
    configured_secret = get_settings().admin_bootstrap_secret

    if not email:
        print("ERROR: provide --email or set ADMIN_INITIAL_EMAIL", file=sys.stderr)
        return 2
    if len(configured_secret) < 32:
        print(
            "ERROR: ADMIN_BOOTSTRAP_SECRET must contain at least 32 characters",
            file=sys.stderr,
        )
        return 2
    if not sys.stdin.isatty():
        print("ERROR: administrator bootstrap must be run interactively", file=sys.stderr)
        return 2

    supplied_secret = getpass("Administrator bootstrap secret: ")
    if not hmac.compare_digest(configured_secret, supplied_secret):
        print("ERROR: invalid administrator bootstrap secret", file=sys.stderr)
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


def recover_admin(_: argparse.Namespace) -> int:
    configured_secret = get_settings().admin_recovery_secret
    if len(configured_secret) < 32:
        print(
            "ERROR: ADMIN_RECOVERY_SECRET must contain at least 32 characters",
            file=sys.stderr,
        )
        return 2
    if not sys.stdin.isatty():
        print("ERROR: administrator recovery must be run interactively", file=sys.stderr)
        return 2

    supplied_secret = getpass("Administrator recovery secret: ")
    if not hmac.compare_digest(
        configured_secret.encode("utf-8"),
        supplied_secret.encode("utf-8"),
    ):
        print("ERROR: invalid administrator recovery secret", file=sys.stderr)
        return 2

    try:
        with SessionLocal() as session:
            admin_recovery_service.assert_recovery_available(session)
    except ApiError as exc:
        print(f"ERROR: {exc.message}", file=sys.stderr)
        return 1
    except SQLAlchemyError as exc:
        print(
            "ERROR: database unavailable or recovery migration is missing "
            f"({type(exc).__name__}).",
            file=sys.stderr,
        )
        return 1

    email = input("New administrator email: ").strip()
    password = getpass("New administrator password: ")
    if password != getpass("Confirm new administrator password: "):
        print("ERROR: passwords do not match", file=sys.stderr)
        return 2

    try:
        payload = AdminRecoveryRequest(email=email, new_password=password)
    except ValidationError:
        print("ERROR: recovery email or password is invalid", file=sys.stderr)
        return 2

    try:
        challenge = admin_recovery_service.begin_recovery_otp(str(payload.email))
    except ApiError as exc:
        print(f"ERROR: {exc.message}", file=sys.stderr)
        return 1

    print("A short-lived verification code was sent to the new email address.")
    while True:
        otp_code = getpass("Email verification code: ")
        try:
            with SessionLocal() as session:
                username = admin_recovery_service.complete_admin_recovery(
                    session,
                    email=str(payload.email),
                    new_password=payload.new_password,
                    challenge=challenge,
                    otp_code=otp_code,
                )
        except ApiError as exc:
            print(f"ERROR: {exc.message}", file=sys.stderr)
            if (
                exc.code == "invalid_recovery_otp"
                and not challenge.consumed
                and challenge.attempts < admin_recovery_service.MAX_RECOVERY_OTP_ATTEMPTS
            ):
                continue
            return 1
        except SQLAlchemyError as exc:
            print(
                "ERROR: database operation failed; no recovery was committed "
                f"({type(exc).__name__}).",
                file=sys.stderr,
            )
            return 1
        break

    print(
        f"Administrator '{username}' credential recovery completed. "
        "Sign in with the new email and password, then verify the email OTP."
    )
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(prog="financemanager")
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("create-admin", help="Create the first administrator account")
    create.add_argument("--username")
    create.add_argument("--email")
    create.add_argument("--full-name", dest="full_name")
    sub.add_parser("recover-admin", help="Recover the existing administrator credentials")
    args = parser.parse_args()

    if args.command == "create-admin":
        raise SystemExit(create_admin(args))
    if args.command == "recover-admin":
        raise SystemExit(recover_admin(args))
    raise SystemExit(2)


if __name__ == "__main__":
    main()
