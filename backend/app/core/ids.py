import uuid


def parse_uuid(value):
    """Coerce path/body values (str or UUID) into UUID, or None when invalid."""
    if value is None:
        return None
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None
