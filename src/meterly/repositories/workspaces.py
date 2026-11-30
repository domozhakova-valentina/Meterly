from sqlalchemy import select
from sqlalchemy.orm import Session

from meterly.models import Workspace


def find_by_key_hash(session: Session, key_hash: str) -> Workspace | None:
    return session.scalar(select(Workspace).where(Workspace.api_key_hash == key_hash))
