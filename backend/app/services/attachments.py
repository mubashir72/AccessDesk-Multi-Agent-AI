"""Validated, authorized attachment storage backed by durable Firestore chunks."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from typing import Any

from fastapi import UploadFile, status
from pydantic import ValidationError

from app.config import Settings
from app.errors import AppError
from app.schemas import Attachment, AttachmentView, AuthenticatedUser, UserRole
from app.services.drafts import get_draft
from app.services.transactions import run_transaction

MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024
MAX_ATTACHMENTS_PER_DRAFT = 3
READ_SIZE = MAX_ATTACHMENT_BYTES + 1
CHUNK_SIZE = 512 * 1024

MIME_SIGNATURES: tuple[tuple[str, str, bytes], ...] = (
    ("image/jpeg", ".jpg", b"\xff\xd8\xff"),
    ("image/png", ".png", b"\x89PNG\r\n\x1a\n"),
    ("application/pdf", ".pdf", b"%PDF-"),
)


def _detect_type(content: bytes) -> tuple[str, str] | None:
    for mime, extension, signature in MIME_SIGNATURES:
        if content.startswith(signature):
            return mime, extension
    return None


def _safe_filename(filename: str | None, extension: str) -> str:
    candidate = Path(filename or f"attachment{extension}").name
    stem = re.sub(r"[^A-Za-z0-9 _-]", "_", Path(candidate).stem).strip(" .")
    return f"{(stem or 'attachment')[:190]}{extension}"


def _attachment_from_snapshot(snapshot: Any) -> Attachment:
    data = snapshot.to_dict() or {}
    data.setdefault("attachmentId", snapshot.id)
    try:
        return Attachment.model_validate(data)
    except ValidationError as exc:
        raise AppError(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "attachment_data_invalid",
            "Attachment metadata is temporarily unavailable.",
        ) from exc


def _view(attachment: Attachment) -> AttachmentView:
    return AttachmentView(
        attachment_id=attachment.attachment_id,
        filename=attachment.filename,
        mime=attachment.mime,
        size=attachment.size,
    )


def list_draft_attachments(
    database: Any, draft_id: str, customer_uid: str
) -> list[Attachment]:
    """Load attachment metadata referenced by an owned draft."""

    draft = get_draft(database, draft_id, customer_uid)
    attachments: list[Attachment] = []
    for attachment_id in draft.attachment_ids:
        snapshot = database.collection("attachments").document(attachment_id).get()
        if not snapshot.exists:
            continue
        attachment = _attachment_from_snapshot(snapshot)
        if attachment.owner_uid != customer_uid or attachment.draft_id != draft_id:
            raise AppError(
                status.HTTP_503_SERVICE_UNAVAILABLE,
                "attachment_data_invalid",
                "Attachment metadata is temporarily unavailable.",
            )
        attachments.append(attachment)
    return attachments


async def save_attachment(
    database: Any,
    settings: Settings,
    *,
    draft_id: str,
    customer_uid: str,
    upload: UploadFile,
) -> AttachmentView:
    del settings  # Kept in the route contract; new uploads no longer use local disk.
    draft = get_draft(database, draft_id, customer_uid)
    if len(draft.attachment_ids) >= MAX_ATTACHMENTS_PER_DRAFT:
        raise AppError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "attachment_limit",
            "A draft can contain at most three attachments.",
        )

    try:
        content = await upload.read(READ_SIZE)
    finally:
        await upload.close()

    if not content:
        raise AppError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "invalid_attachment",
            "The attachment is empty.",
        )
    if len(content) > MAX_ATTACHMENT_BYTES:
        raise AppError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "attachment_too_large",
            "Attachments must be 5 MB or smaller.",
        )

    detected = _detect_type(content)
    supplied_mime = (upload.content_type or "").split(";", maxsplit=1)[0].lower()
    if detected is None or supplied_mime != detected[0]:
        raise AppError(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "invalid_attachment_type",
            "Only JPG, PNG, and PDF attachments are allowed.",
        )

    mime, extension = detected
    attachment_reference = database.collection("attachments").document()
    original_filename = _safe_filename(upload.filename, extension)
    chunks = [
        content[index : index + CHUNK_SIZE]
        for index in range(0, len(content), CHUNK_SIZE)
    ]

    try:
        def persist_metadata(transaction: Any) -> AttachmentView:
            draft_reference = database.collection("drafts").document(draft_id)
            current_snapshot = draft_reference.get(transaction=transaction)
            if not current_snapshot.exists:
                raise AppError(
                    status.HTTP_404_NOT_FOUND, "draft_not_found", "Draft not found."
                )
            current = current_snapshot.to_dict() or {}
            if current.get("customerUid") != customer_uid:
                raise AppError(
                    status.HTTP_404_NOT_FOUND, "draft_not_found", "Draft not found."
                )
            attachment_ids = list(current.get("attachmentIds", []))
            if len(attachment_ids) >= MAX_ATTACHMENTS_PER_DRAFT:
                raise AppError(
                    status.HTTP_422_UNPROCESSABLE_CONTENT,
                    "attachment_limit",
                    "A draft can contain at most three attachments.",
                )
            case_reference = None
            case_data: dict[str, Any] = {}
            if current.get("caseId"):
                case_reference = database.collection("cases").document(current["caseId"])
                case_snapshot = case_reference.get(transaction=transaction)
                case_data = case_snapshot.to_dict() or {}
                if (
                    not case_snapshot.exists
                    or case_data.get("customerUid") != customer_uid
                ):
                    raise AppError(
                        status.HTTP_503_SERVICE_UNAVAILABLE,
                        "case_data_invalid",
                        "Case data is temporarily unavailable.",
                    )
                if case_data.get("status") in {"Approved", "Declined", "Closed"}:
                    raise AppError(
                        status.HTTP_409_CONFLICT,
                        "case_finalized",
                        "Evidence cannot be added to a finalized case.",
                    )

            attachment = Attachment(
                attachment_id=attachment_reference.id,
                owner_uid=customer_uid,
                draft_id=draft_id,
                case_id=current.get("caseId"),
                path=f"firestore:{attachment_reference.id}",
                storage="firestore",
                chunk_count=len(chunks),
                sha256=sha256(content).hexdigest(),
                filename=original_filename,
                mime=mime,
                size=len(content),
            )
            attachment_ids.append(attachment.attachment_id)
            for index, chunk in enumerate(chunks):
                chunk_reference = attachment_reference.collection("chunks").document(
                    f"{index:04d}"
                )
                transaction.set(chunk_reference, {"content": chunk})
            transaction.set(
                attachment_reference,
                attachment.model_dump(mode="python", by_alias=True),
            )
            transaction.update(draft_reference, {"attachmentIds": attachment_ids})
            if case_reference is not None:
                case_attachment_ids = list(case_data.get("attachmentIds", []))
                case_attachment_ids.append(attachment.attachment_id)
                transaction.update(
                    case_reference,
                    {
                        "attachmentIds": case_attachment_ids,
                        "updatedAt": datetime.now(UTC),
                    },
                )
            return _view(attachment)

        return run_transaction(database, persist_metadata)
    except AppError:
        raise
    except Exception as exc:
        raise AppError(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "attachment_storage_unavailable",
            "The attachment could not be stored. Please retry.",
        ) from exc


def get_attachment_for_download(
    database: Any,
    settings: Settings,
    *,
    attachment_id: str,
    user: AuthenticatedUser,
) -> tuple[Attachment, Path | bytes]:
    snapshot = database.collection("attachments").document(attachment_id).get()
    if not snapshot.exists:
        raise AppError(status.HTTP_404_NOT_FOUND, "file_not_found", "File not found.")

    attachment = _attachment_from_snapshot(snapshot)
    if user.role not in {UserRole.STAFF, UserRole.REVIEWER} and attachment.owner_uid != user.uid:
        raise AppError(status.HTTP_404_NOT_FOUND, "file_not_found", "File not found.")

    if attachment.storage == "firestore":
        if attachment.chunk_count < 1:
            raise AppError(status.HTTP_503_SERVICE_UNAVAILABLE, "file_corrupt", "File is unavailable.")
        parts: list[bytes] = []
        for index in range(attachment.chunk_count):
            chunk_snapshot = (
                database.collection("attachments")
                .document(attachment_id)
                .collection("chunks")
                .document(f"{index:04d}")
                .get()
            )
            content = (chunk_snapshot.to_dict() or {}).get("content")
            if not chunk_snapshot.exists or not isinstance(content, bytes):
                raise AppError(
                    status.HTTP_503_SERVICE_UNAVAILABLE,
                    "file_corrupt",
                    "File is unavailable.",
                )
            parts.append(content)
        payload = b"".join(parts)
        if len(payload) != attachment.size or sha256(payload).hexdigest() != attachment.sha256:
            raise AppError(status.HTTP_503_SERVICE_UNAVAILABLE, "file_corrupt", "File is unavailable.")
        return attachment, payload

    upload_root = settings.upload_dir.resolve()
    path = (upload_root / attachment.path).resolve()
    if not path.is_relative_to(upload_root) or not path.is_file():
        raise AppError(status.HTTP_404_NOT_FOUND, "file_not_found", "File not found.")
    return attachment, path
