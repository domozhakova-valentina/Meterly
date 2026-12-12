from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request, Security
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

from meterly.errors import ApiError
from meterly.repositories.workspaces import find_by_key_hash
from meterly.security import digest_api_key
from meterly.services.metering import utc_now

workspace_key = APIKeyHeader(name="X-API-Key", scheme_name="WorkspaceKey", auto_error=False)


def get_session(request: Request) -> Iterator[Session]:
    with request.app.state.database.sessions() as session:
        yield session


SessionDependency = Annotated[Session, Depends(get_session)]
ClockDependency = Annotated[datetime, Depends(utc_now)]


@dataclass(frozen=True)
class AuthenticatedWorkspace:
    id: UUID


def authenticate_workspace(
    request: Request,
    session: SessionDependency,
    api_key: Annotated[str | None, Security(workspace_key)],
) -> AuthenticatedWorkspace:
    if not api_key or len(request.headers.getlist("X-API-Key")) != 1:
        raise ApiError(401, "invalid_api_key", "Missing or invalid API key.")
    workspace = find_by_key_hash(session, digest_api_key(api_key))
    if workspace is None:
        raise ApiError(401, "invalid_api_key", "Missing or invalid API key.")
    return AuthenticatedWorkspace(workspace.id)


WorkspaceDependency = Annotated[AuthenticatedWorkspace, Depends(authenticate_workspace)]
