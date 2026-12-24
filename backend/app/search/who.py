"""Which pictures show the chosen people and pets."""

from app.db import connect


def names() -> dict[str, list[int]]:
    """Every word that means someone, plus "my cat" and "my dog" for all named pets."""
    known: dict[str, list[int]] = {}
    with connect() as db:
        for r in db.execute("SELECT id, name, kind FROM subjects ORDER BY id"):
            known.setdefault(r["name"].lower(), []).append(r["id"])
            if r["kind"] != "person":
                for word in (f"my {r['kind']}", f"my {r['kind']}s"):
                    known.setdefault(word, []).append(r["id"])
        for r in db.execute("SELECT alias, subject_id FROM aliases"):
            known[r["alias"].lower()] = [r["subject_id"]]
    return known


def photos_with(subjects: list[int], mode: str) -> list[int]:
    """Newest first. "only" also requires that no other face or animal is in the picture."""
    if not subjects:
        return []
    marks = ",".join("?" * len(subjects))
    having = {
        "any": "count(DISTINCT CASE WHEN s.subject_id IN ({m}) THEN s.subject_id END) > 0",
        "together": "count(DISTINCT CASE WHEN s.subject_id IN ({m}) THEN s.subject_id END) = {n}",
        "only": "count(DISTINCT CASE WHEN s.subject_id IN ({m}) THEN s.subject_id END) = {n} "
        "AND count(*) = {n}",
    }[mode].format(m=marks, n=len(set(subjects)))
    with connect() as db:
        return [
            r["id"]
            for r in db.execute(
                "SELECT p.id FROM photos p JOIN sightings s ON s.photo_id=p.id "
                f"WHERE p.missing=0 AND s.dismissed=0 GROUP BY p.id HAVING {having} "
                "ORDER BY p.taken_at DESC NULLS LAST, p.id DESC",
                subjects,
            )
        ]
