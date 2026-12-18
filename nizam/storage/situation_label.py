"""L2: the situation judge's labels, kept once read (migration 0158, D-391).

    recall(keys)                    {key: label} for the keys already read
    keep(rows, prompt_sha, model)   insert the new reads (the first read wins) and return the stored label of each

Keys are digests of the exact judge input (nizam.domain.precedent.situation.label_key); no user words are stored.
"""
from __future__ import annotations

from nizam.storage.db import connect


def recall(keys: list[str], connect_fn=connect) -> dict:
    if not keys:
        return {}
    with connect_fn() as conn, conn.cursor() as cur:
        cur.execute("SELECT input_sha256, label FROM situation_label WHERE input_sha256 = ANY(%s)", (list(keys),))
        return {r[0]: r[1] for r in cur.fetchall()}


def keep(rows: list[tuple[str, str, str]], prompt_sha256: str, judge_model: str, connect_fn=connect) -> dict:
    """rows: (key, judgment id, label). Returns {key: the stored label}: this read's, or an earlier one's when another
    request read the same input first (so both show the same judgments)"""
    if not rows:
        return {}
    with connect_fn() as conn, conn.cursor() as cur:
        for key, judgment_id, label in rows:
            cur.execute("""INSERT INTO situation_label (input_sha256, prompt_sha256, judge_model, judgment_id, label)
                           VALUES (%s, %s, %s, %s, %s) ON CONFLICT (input_sha256) DO NOTHING""",
                        (key, prompt_sha256, judge_model, judgment_id, label))
        cur.execute("SELECT input_sha256, label FROM situation_label WHERE input_sha256 = ANY(%s)",
                    ([r[0] for r in rows],))
        out = {r[0]: r[1] for r in cur.fetchall()}
        conn.commit()
    return out
