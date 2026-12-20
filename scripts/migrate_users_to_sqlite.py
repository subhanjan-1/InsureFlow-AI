
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from knowledgehub.repositories.users import (
    add_account,
    authenticate_user,
    initialize_users_db,
)

ACCOUNTS = (
    ("officer", "1234", "claims_officer"),
    ("reviewer", "12345", "claims_reviewer"),
    ("user", "12345", "user"),
)


def main() -> None:
    initialize_users_db()
    count = 0

    for username, password, role in ACCOUNTS:
        try:
            add_account(username, password, role)
            count += 1
        except ValueError as error:
            existing = authenticate_user(username, password)
            if (
                str(error) != "Username is already registered"
                or not existing
                or existing["role"] != role
            ):
                raise RuntimeError(
                    f"Existing account for {username!r} differs from migration data"
                ) from error

    print(f"Imported {count} accounts into the users database")


if __name__ == "__main__":
    main()
