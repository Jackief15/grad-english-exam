"""Build an indexed SQLite database from droher/etymology-db CSV for fast graph traversal."""
import csv
import sqlite3
import time
from pathlib import Path

BASE_DIR = Path("/Users/Jackie/Desktop/English Vocabulary")
RAW_CSV = BASE_DIR / "data/raw/etymology.csv"
OUT_DB = BASE_DIR / "data/processed/etymology_index.sqlite"


def build_index() -> None:
    t0 = time.time()
    if OUT_DB.exists():
        OUT_DB.unlink()

    conn = sqlite3.connect(OUT_DB)
    cur = conn.cursor()
    cur.execute("PRAGMA synchronous = OFF;")
    cur.execute("PRAGMA journal_mode = MEMORY;")
    cur.execute("PRAGMA temp_store = MEMORY;")

    cur.execute(
        """
        CREATE TABLE etym (
            term_id TEXT,
            lang TEXT,
            term TEXT,
            reltype TEXT,
            related_term_id TEXT,
            related_lang TEXT,
            related_term TEXT,
            position INTEGER,
            group_tag TEXT,
            parent_tag TEXT,
            parent_position INTEGER
        )
        """
    )

    batch = []
    total = 0
    with RAW_CSV.open("r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        print("CSV header:", header)
        for row in reader:
            if len(row) < 11:
                continue
            pos = int(row[7]) if row[7] else None
            ppos = int(row[10]) if row[10] else None
            batch.append(
                (
                    row[0],
                    row[1],
                    row[2],
                    row[3],
                    row[4],
                    row[5],
                    row[6],
                    pos,
                    row[8] or None,
                    row[9] or None,
                    ppos,
                )
            )
            if len(batch) >= 50000:
                cur.executemany(
                    "INSERT INTO etym VALUES (?,?,?,?,?,?,?,?,?,?,?)", batch
                )
                total += len(batch)
                batch.clear()

    if batch:
        cur.executemany("INSERT INTO etym VALUES (?,?,?,?,?,?,?,?,?,?,?)", batch)
        total += len(batch)
        batch.clear()

    conn.commit()
    print(f"Inserted {total:,} rows in {time.time() - t0:.1f}s. Creating indexes...")

    t1 = time.time()
    cur.execute("CREATE INDEX idx_lang_term ON etym(lang, term);")
    cur.execute("CREATE INDEX idx_term_id ON etym(term_id);")
    cur.execute("CREATE INDEX idx_related_term_id ON etym(related_term_id);")
    conn.commit()
    print(f"Indexes built in {time.time() - t1:.1f}s (total {time.time() - t0:.1f}s).")

    print("\nTop reltypes:")
    for rtype, cnt in cur.execute(
        "SELECT reltype, COUNT(*) FROM etym GROUP BY reltype ORDER BY COUNT(*) DESC"
    ):
        print(f"  {rtype:32s} {cnt:>10,}")

    conn.close()


if __name__ == "__main__":
    build_index()
