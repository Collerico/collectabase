"""Allowed personal play-status values and rating normalization."""

PLAY_STATUSES = ("none", "backlog", "playing", "completed", "abandoned")
DEFAULT_PLAY_STATUS = "none"
MIN_RATING = 1
MAX_RATING = 10


def normalize_rating(value):
    """Return None when the rating is unset/zero, otherwise validate 1..10."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("Personal rating must be an integer between 1 and 10")
    if value == 0:
        return None
    if value < MIN_RATING or value > MAX_RATING:
        raise ValueError("Personal rating must be between 1 and 10")
    return value
