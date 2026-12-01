"""Local and deploy-time schema migration entrypoint."""
from os import getenv

from app.db import create_database_engine, run_migrations


def main() -> None:
    database_url = getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL must be set before migrations run.")
    applied = run_migrations(create_database_engine(database_url))
    print("Truven migrations complete: {0}".format(", ".join(applied) if applied else "already current"))


if __name__ == "__main__":
    main()
