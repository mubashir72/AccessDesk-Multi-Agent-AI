"""Authorized evidence download route."""

from typing import Annotated, Any
from urllib.parse import quote

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse, Response

from app.auth import CurrentUser
from app.config import Settings, get_settings
from app.firebase import get_database
from app.services.attachments import get_attachment_for_download

router = APIRouter(prefix="/files", tags=["files"])
Database = Annotated[Any, Depends(get_database)]
AppSettings = Annotated[Settings, Depends(get_settings)]


@router.get("/{attachment_id}")
def download_attachment(
    attachment_id: str,
    user: CurrentUser,
    database: Database,
    settings: AppSettings,
) -> Response:
    attachment, path = get_attachment_for_download(
        database,
        settings,
        attachment_id=attachment_id,
        user=user,
    )
    if isinstance(path, bytes):
        return Response(
            content=path,
            media_type=attachment.mime,
            headers={
                "Content-Disposition": (
                    f"attachment; filename*=UTF-8''{quote(attachment.filename)}"
                ),
                "Cache-Control": "private, no-store",
            },
        )
    return FileResponse(path, media_type=attachment.mime, filename=attachment.filename)
