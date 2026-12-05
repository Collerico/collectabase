"""Duplicate detection that distinguishes physical copies by their attributes."""


def find_duplicate_game(
    db,
    *,
    title,
    platform_id,
    item_type=None,
    region=None,
    condition=None,
    completeness=None,
):
    """Return the id of an existing game with the same identity attributes.

    Title and platform identify the catalog entry; item type, region,
    condition, and completeness identify the physical copy. Missing or blank
    optional attributes compare equal, so legacy rows without them still match
    a new entry that leaves them empty.
    """
    row = db.execute(
        """
        SELECT id FROM games
        WHERE LOWER(TRIM(title)) = LOWER(TRIM(?))
          AND platform_id IS ?
          AND COALESCE(LOWER(TRIM(item_type)), '') = COALESCE(LOWER(TRIM(?)), '')
          AND COALESCE(UPPER(TRIM(region)), '') = COALESCE(UPPER(TRIM(?)), '')
          AND COALESCE(UPPER(TRIM(condition)), '') = COALESCE(UPPER(TRIM(?)), '')
          AND COALESCE(UPPER(TRIM(completeness)), '') = COALESCE(UPPER(TRIM(?)), '')
        """,
        (title, platform_id, item_type, region, condition, completeness),
    ).fetchone()
    return row[0] if row else None
