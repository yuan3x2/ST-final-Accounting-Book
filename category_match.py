def matches_category(actual: str, selected: str) -> bool:
    """Compare already-normalized strings only.

    Caller handles None, trimming and all/unclassified/reserved options.
    Do not duplicate that logic or add branches here. Keep exact case-sensitive matching.
    """
    return actual == selected
