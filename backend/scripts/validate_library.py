"""Read-only Writer library & retrieval audit. Run from backend as a module."""

from collections import Counter, defaultdict
from sqlalchemy import text
from app.db import SessionLocal
from app.models.database import Book, BookChunk, Concept, Snippet
from app.services import doctrine_service as ds


def audit(db):
    by_book, names, groups = defaultdict(list), defaultdict(list), defaultdict(list)
    for chunk in db.query(BookChunk).filter_by(is_deleted=False):
        by_book[chunk.book_id].append(chunk)
    for snippet in db.query(Snippet).filter_by(is_deleted=False):
        groups[snippet.book_id].append(snippet)
    for c in db.query(Concept):
        names[c.book_id].append(c.name)
    total = Counter()
    for book in db.query(Book).order_by(Book.title):
        key = book.id
        count = Counter()
        chunks = by_book[key]
        count["concepts"] = len(names[key])
        count["duplicate_names"] = count["concepts"] - len(set(names[key]))
        count["chunks"] = len(chunks)
        count["index_entries"] = len((book.metadata_ or {}).get("index", []))
        for snippet in groups[key]:
            ref = ds.verified_passage(snippet, chunks)
            if ref:
                count["single" if ref["start_chunk"] == ref["end_chunk"] else "across"] += 1
            else:
                count["unresolved" if chunks else "missing_source"] += 1
        print(
            book.title,
            getattr(book.status, "value", book.status),
            "active" if (book.metadata_ or {}).get("active", True) else "inactive",
            dict(count),
        )
        total.update(count)
    print("Total", dict(total))
    for fmt in ("short_movie", "episode", "vertical_drama", "sketch"):
        cards = ds.catalog(fmt, db)
        ranked = {k: len(ds.rank(cards, k, fmt, [k])) for k in ds.AXIS_TAGS}
        print(fmt, len(cards), ranked)
        if not all(ranked.values()):
            total["uncovered"] += sum(not n for n in ranked.values())
    return total


def main():
    with SessionLocal() as db:
        db.execute(text("SET TRANSACTION READ ONLY"))
        totals = audit(db)
        if totals["uncovered"] or not totals["concepts"]:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
