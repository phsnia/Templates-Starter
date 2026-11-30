from uuid import uuid4


def new_uuid() -> str:
    """String UUID for `varchar(36)` primary keys."""
    return str(uuid4())
