#!/usr/bin/env python3
"""Script to fetch all competition / practice questions from the server and cache them locally."""

import sys
import json
from pathlib import Path

# Add repo root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.infra.client import ProconClient
from src.infra.storage import QuestionStorage


def main():
    print("=== PROCON 2026: QUESTION FETCHER ===")
    client = ProconClient()
    storage = QuestionStorage()

    print("1. Signing in and checking active matches...")
    matches = client.get_matches()
    print(f"Found {len(matches)} matches.")

    match_id = 11  # Practice match
    for m in matches:
        print(f" - Match #{m.get('id')}: {m.get('name')} (Active: {m.get('is_active')}, Practice: {m.get('is_practice')})")
        if m.get("is_practice"):
            match_id = m.get("id")

    print(f"\n2. Fetching questions for Match #{match_id}...")
    questions = client.get_questions(match_id)
    print(f"Received {len(questions)} questions.")

    saved_count = 0
    for q in questions:
        qid = q.get("id")
        qname = q.get("name", "Unknown")
        raw_data = q.get("question_data")
        if isinstance(raw_data, str):
            try:
                raw_data = json.loads(raw_data)
            except Exception:
                pass

        if raw_data:
            path = storage.save_question(
                question_id=qid,
                name=qname,
                question_data=raw_data,
                metadata={
                    "match_id": match_id,
                    "order": q.get("order"),
                    "updated_at": q.get("updatedAt"),
                },
            )
            print(f"  [SAVED] {qname} (ID: {qid}) -> {path.name}")
            saved_count += 1

    print(f"\nSuccessfully cached {saved_count} questions to data/questions/")


if __name__ == "__main__":
    main()
