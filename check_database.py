"""Read-only PostgreSQL connectivity check. Never prints the DSN or credentials."""
import os
from pathlib import Path
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


def check():
    load_dotenv(Path(__file__).with_name(".env"))
    setting = os.getenv("DATABASE_URL", "").strip()
    if not setting.startswith(("postgres://", "postgresql://", "postgresql+psycopg://")):
        print("Missing or invalid DATABASE_URL. Copy the full PostgreSQL URI from Neon into .env.")
        return 1
    try:
        url = make_url(setting).set(drivername="postgresql+psycopg")
        engine = create_engine(url, connect_args={"connect_timeout": 15, "prepare_threshold": None})
        with engine.connect() as con:
            assert con.execute(text("SELECT 1")).scalar_one() == 1
        print("PostgreSQL connection OK.")
        return 0
    except Exception as exc:
        print("Connection failed:", type(exc).__name__)
        print("Verify the active database branch and full URI including TLS options. Try another network.")
        return 1


if __name__ == "__main__":
    raise SystemExit(check())
