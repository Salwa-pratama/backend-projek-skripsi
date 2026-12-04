"""Tunggu MySQL siap sebelum migrasi dijalankan (dipakai post-create devcontainer)."""

import os
import sys
import time

import pymysql
from sqlalchemy.engine.url import make_url

DATABASE_URL = os.getenv("DATABASE_URL", "")

if not DATABASE_URL.startswith("mysql"):
    print("DATABASE_URL bukan MySQL, lewati pengecekan.")
    sys.exit(0)

url = make_url(DATABASE_URL)
attempts = int(os.getenv("DB_WAIT_ATTEMPTS", "60"))

for attempt in range(1, attempts + 1):
    try:
        connection = pymysql.connect(
            host=url.host,
            port=url.port or 3306,
            user=url.username,
            password=url.password,
            database=url.database,
            connect_timeout=3,
        )
        connection.close()
        print(f"Database siap setelah {attempt} percobaan.")
        sys.exit(0)
    except Exception as exc:  # noqa: BLE001
        print(f"[{attempt}/{attempts}] database belum siap: {exc}")
        time.sleep(2)

print("Database tidak siap tepat waktu.")
sys.exit(1)
