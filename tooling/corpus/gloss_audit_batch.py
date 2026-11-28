"""Emit a reproducible, bounded English-gloss audit batch from the shipped manifest."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "corpus/lean/full.json"
OUT = ROOT / "docs/evidence/corpus/gloss-audit-batch-001.json"


def main():
    manifest = json.loads(MANIFEST.read_text())
    entries = manifest["entries"]
    # Manifest order is the CORPES frequency order. Select the first 100
    # entry meaning records with a non-empty English meaning; never select cells.
    glossed = [e for e in entries if e.get("shortMeaning", "").strip()]
    batch = glossed[:100]
    records = []
    for e in batch:
        meaning = e["shortMeaning"]
        prov = e.get("provenance", {})
        records.append({
            "id": e["id"], "lemma": e["lemma"], "original_meaning": meaning,
            "source": {"origin": prov.get("origin"), "source_id": prov.get("sourceId"),
                       "source_version": prov.get("sourceVersion"),
                       "meaning_provenance": prov.get("meaning")},
            "character_count": len(meaning),
            "audit_reason": ("over 50 characters; inspect for explanation or examples"
                             if len(meaning) > 50 else "screened; no automatic change proposed"),
            "candidate_safe_rule": ("Remove only exact parenthetical subject qualification if independently verified; retain lexical sense"
                                    if "(" in meaning and ")" in meaning else None),
            "uncertain": True,
            "review_note": "No lexical rewrite accepted in this batch; review against cited lexical evidence before proposing a replacement.",
        })
    payload = {
        "batch": 1, "selection": "first 100 non-empty entry meaning records in corpus/lean/full.json order (CORPES frequency order)",
        "manifest_sha256": __import__("hashlib").sha256(MANIFEST.read_bytes()).hexdigest(),
        "range": {"first_id": batch[0]["id"], "first_lemma": batch[0]["lemma"],
                  "last_id": batch[-1]["id"], "last_lemma": batch[-1]["lemma"]},
        "workload": {"manifest_entries": len(entries), "glossed_entry_records": len(glossed),
                     "distinct_gloss_texts": len({e["shortMeaning"] for e in glossed}),
                     "screened_entry_records": len(batch),
                     "distinct_gloss_texts_in_batch": len({e["shortMeaning"] for e in batch}),
                     "remaining_glossed_entry_records": len(glossed)-len(batch),
                     "distinct_gloss_texts_not_in_batch": len({e["shortMeaning"] for e in glossed} - {e["shortMeaning"] for e in batch}),
                     "missing_gloss_entries": sum(not e.get("shortMeaning", "").strip() for e in entries),
                     "over_50_characters_in_batch": sum(len(e["shortMeaning"]) > 50 for e in batch)},
        "records": records,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(payload["workload"], indent=2))
    print(json.dumps(payload["range"], ensure_ascii=False))


if __name__ == "__main__":
    main()
