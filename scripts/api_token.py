"""Issue a local technician token for shell capture, or revoke EQUIP_TOKEN."""

import argparse
import hashlib
import os
import secrets
import sys

import psycopg


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue(dsn: str) -> str:
    token = secrets.token_urlsafe(32)
    with psycopg.connect(dsn, connect_timeout=3) as conn:
        conn.execute(
            "INSERT INTO api_tokens (token_hash, role) VALUES (%s, 'technician')",
            (digest(token),),
        )
    return token


def revoke(dsn: str, token: str) -> None:
    with psycopg.connect(dsn, connect_timeout=3) as conn:
        conn.execute(
            """UPDATE api_tokens SET revoked_at = now()
               WHERE token_hash = %s AND role = 'technician' AND revoked_at IS NULL""",
            (digest(token),),
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("create", "revoke"))
    args = parser.parse_args()
    dsn = os.getenv("DATABASE_URL")
    if not dsn:
        parser.error("Set DATABASE_URL to the local database.")
    try:
        if args.action == "create":
            if sys.stdout.isatty():
                parser.error("Capture the token in a shell variable. See docs/API.md.")
            print(issue(dsn))
        else:
            token = os.getenv("EQUIP_TOKEN")
            if not token:
                parser.error("Set EQUIP_TOKEN to the token you want to revoke.")
            revoke(dsn, token)
    except (psycopg.Error, ValueError):
        sys.exit("Token operation failed. Check DATABASE_URL and the auth migration.")


if __name__ == "__main__":
    main()
