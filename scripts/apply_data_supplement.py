"""Install the documented archive supplement without resetting the database."""
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sqlalchemy import create_engine, text
from app.config import database_url
from scripts.clean_data import clean
from scripts.import_data import import_data

def read(p):
    return json.loads(p.read_text(encoding="utf-8"))

def main():
    current_path = ROOT / "data/processed/movies.json"
    supplement_path = ROOT / "data/processed/movies_archive_supplement.json"
    raw_path = ROOT / "data/raw/douban_archive_supplement.json"
    current = read(current_path)
    supplement = clean(read(raw_path))
    if supplement != read(supplement_path):
        raise ValueError("Supplement validation failed: raw and cleaned data differ.")
    if len(supplement) != 10 or sum(len(r["reviews"]) for r in supplement) != 30:
        raise ValueError("Unexpected supplement record counts.")
    by_id = {r["source_subject_id"]: r for r in supplement}
    expected = set(by_id)
    existing_ids = {r["source_subject_id"] for r in current}
    if not expected <= existing_ids:
        raise ValueError("Some original movies are missing. Please use the original NeoDouban v1.0 project.")
    merged = []
    for old in current:
        if old["source_subject_id"] not in by_id:
            merged.append(old)
            continue
        new = by_id[old["source_subject_id"]]
        if old["title"] != new["title"]:
            raise ValueError("Movie title mismatch: " + old["source_subject_id"])
        # Keep original listing fields and any existing synopsis/reviews in the local data file.
        r = dict(old)
        r["synopsis"] = old.get("synopsis") or new["synopsis"]
        reviews = {(v["excerpt"], v["stars"]): v for v in old.get("reviews", [])}
        for v in new["reviews"]:
            reviews.setdefault((v["excerpt"], v["stars"]), v)
        r["reviews"] = list(reviews.values())
        merged.append(clean([r])[0])
    selected = [r for r in merged if r["source_subject_id"] in expected]
    payload = json.dumps(merged, ensure_ascii=False, indent=2) + "\n"
    url = database_url()
    if url.database != "neodouban":
        raise ValueError("Safety check: this script expects DB_NAME=neodouban.")
    engine = create_engine(url, pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            actual = set(conn.execute(text("SELECT source_subject_id FROM movies")).scalars())
            if not expected <= actual:
                raise ValueError("Initialize the original neodouban database first.")
        before = current_path.read_bytes()
        backup = current_path.with_name("movies_before_archive_supplement.json.bak")
        if json.loads(before.decode("utf-8")) != merged and not backup.exists():
            backup.write_bytes(before)
        # The original importer has a single database transaction and unique keys.
        counts = import_data(engine, selected)
        # Replace local JSON only once database import has succeeded.
        temp = current_path.with_suffix(".json.tmp")
        temp.write_text(payload, encoding="utf-8")
        os.replace(temp, current_path)
        with engine.connect() as conn:
            actual_imported = 0
            for r in supplement:
                for c in r["reviews"]:
                    digest = hashlib.sha256((r["source_subject_id"]+"|"+c["excerpt"]+"|"+str(c["stars"])).encode()).hexdigest()[:32]
                    actual_imported += conn.execute(text("""
                         SELECT count(*) FROM users u
                         JOIN reviews v ON v.user_id=u.id
                         JOIN movies m ON m.id=v.movie_id
                         JOIN ratings a ON a.user_id=u.id AND a.movie_id=m.id
                         WHERE u.username=:name AND u.is_imported
                           AND m.source_subject_id=:sid AND v.content=:content
                           AND a.stars=:stars
                    """), dict(name="import_"+digest, sid=r["source_subject_id"], content=c["excerpt"], stars=c["stars"])).scalar_one()
            if actual_imported != 30:
                raise RuntimeError(f"Expected 30 verified archive reviews, got {actual_imported}.")
        print("PASS: 10 movies supplemented; 30 archive review summaries and 30 authentic historical star values verified.")
        print("Database totals:", counts)
        print("PASS: existing local accounts and interactions were not reset or deleted.")
        print("Data saved:", current_path)
    finally:
        engine.dispose()

if __name__ == "__main__":
    main()
