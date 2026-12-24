from __future__ import annotations

import json
from datetime import datetime, timezone

from fsrs import Card, Rating, Scheduler

from app.models import Flashcard, utcnow

RATING_MAP: dict[str, Rating] = {
    "again": Rating.Again,
    "hard": Rating.Hard,
    "good": Rating.Good,
    "easy": Rating.Easy,
}


def apply_fsrs_review(flashcard: Flashcard, rating_label: str) -> Flashcard:
    """Deterministically schedule the next review interval using FSRS."""
    rating = RATING_MAP.get(rating_label.lower().strip())
    if rating is None:
        raise ValueError("rating must be one of: again, hard, good, easy")

    if flashcard.fsrs_card_json:
        card = Card.from_dict(json.loads(flashcard.fsrs_card_json))
    else:
        card = Card()

    now = datetime.now(timezone.utc)
    scheduler = Scheduler()
    updated_card, _log = scheduler.review_card(card, rating, review_datetime=now)

    flashcard.fsrs_card_json = json.dumps(updated_card.to_dict())
    flashcard.due_at = updated_card.due
    flashcard.reps = (flashcard.reps or 0) + 1
    if rating == Rating.Again:
        flashcard.lapses = (flashcard.lapses or 0) + 1
    flashcard.last_reviewed_at = now
    flashcard.updated_at = utcnow()
    return flashcard
