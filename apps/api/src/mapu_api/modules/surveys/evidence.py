import hashlib
import hmac
import io
import time
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import UploadFile
from PIL import Image, ImageOps
from sqlalchemy import select
from sqlalchemy.orm import Session

from mapu_api.core.config import settings
from mapu_api.core.errors import AppError
from mapu_api.modules.assignments.models import Assignment
from mapu_api.modules.audit.service import record_audit_event
from mapu_api.modules.surveys.models import Visit, VisitEvidencePhoto
from mapu_api.modules.surveys.schemas import VisitEvidencePhotoOut

ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_EVIDENCE_BYTES = 5 * 1024 * 1024  # 5 MB
SIGNED_URL_TTL_SECONDS = 300  # 5 minutes


def _signing_key() -> bytes:
    raw = settings.mfa_encryption_key or "mapu-local-dev-evidence-signing-key"
    return raw.encode("utf-8")


def _sign_photo_token(photo_id: UUID, expires_at: int) -> str:
    msg = f"{photo_id}:{expires_at}".encode()
    return hmac.new(_signing_key(), msg, hashlib.sha256).hexdigest()


def verify_photo_token(photo_id: UUID, expires_at: int, signature: str) -> bool:
    if expires_at < int(time.time()):
        return False
    expected = _sign_photo_token(photo_id, expires_at)
    return hmac.compare_digest(expected, signature)


def build_signed_access_url(photo_id: UUID) -> str:
    exp = int(time.time()) + SIGNED_URL_TTL_SECONDS
    sig = _sign_photo_token(photo_id, exp)
    return f"/api/v1/visits/evidence/{photo_id}?expires={exp}&sig={sig}"


def _storage_root() -> Path:
    root = Path(settings.evidence_storage_dir)
    root.mkdir(parents=True, exist_ok=True)
    return root


def _strip_exif_and_reencode(raw_bytes: bytes, mime_type: str) -> bytes:
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            transposed = ImageOps.exif_transpose(img)
            out = io.BytesIO()
            if mime_type == "image/jpeg":
                rgb = transposed.convert("RGB")
                rgb.save(out, format="JPEG", quality=85, optimize=True)
            elif mime_type == "image/png":
                transposed.save(out, format="PNG", optimize=True)
            else:
                transposed.save(out, format="WEBP", quality=85)
            return out.getvalue()
    except Exception as exc:
        raise AppError(
            422,
            "INVALID_IMAGE_FILE",
            "Uploaded file could not be decoded as a valid JPEG, PNG, or WebP image.",
        ) from exc


def to_evidence_out(row: VisitEvidencePhoto) -> VisitEvidencePhotoOut:
    out = VisitEvidencePhotoOut.model_validate(row)
    out.access_url = build_signed_access_url(row.id)
    return out


async def save_visit_evidence_photo(
    db: Session,
    *,
    visit_id: UUID,
    actor_user_id: UUID,
    authorized_booths: set[UUID],
    purpose_acknowledged: bool,
    upload: UploadFile,
    request_id: str,
) -> VisitEvidencePhotoOut:
    if not purpose_acknowledged:
        raise AppError(
            422,
            "PURPOSE_ACK_REQUIRED",
            "Confirm that the photo documents physical infrastructure or public-service issues only (no people, faces, IDs, or private interiors).",
        )

    visit = db.get(Visit, visit_id)
    if visit is None or visit.field_worker_id != actor_user_id:
        raise AppError(404, "VISIT_NOT_FOUND", "Visit not found.")
    assignment = db.get(Assignment, visit.assignment_id)
    if assignment is None or assignment.booth_id not in authorized_booths:
        raise AppError(403, "SCOPE_DENIED", "Booth is outside your authorised scope.")
    if visit.status == "submitted":
        raise AppError(409, "VISIT_LOCKED", "Cannot attach evidence after visit submission.")

    orig_name = Path(upload.filename or "issue.jpg").name[:255]
    ext = Path(orig_name).suffix.lower()
    mime = (upload.content_type or "").lower().split(";")[0].strip()
    if ext not in ALLOWED_EXTENSIONS or mime not in ALLOWED_MIME_TYPES:
        raise AppError(
            422,
            "INVALID_FILE_TYPE",
            "Only JPEG, PNG, and WebP images are permitted for issue evidence.",
        )

    raw_bytes = await upload.read()
    if len(raw_bytes) == 0 or len(raw_bytes) > MAX_EVIDENCE_BYTES:
        raise AppError(
            422,
            "INVALID_FILE_SIZE",
            "Image size must be between 1 byte and 5 MB.",
        )

    cleaned_bytes = _strip_exif_and_reencode(raw_bytes, mime)
    digest = hashlib.sha256(cleaned_bytes).hexdigest()
    safe_ext = ".jpg" if mime == "image/jpeg" else ".png" if mime == "image/png" else ".webp"
    stored_name = f"{uuid4().hex}{safe_ext}"
    dest_path = _storage_root() / stored_name
    dest_path.write_bytes(cleaned_bytes)

    row = VisitEvidencePhoto(
        visit_id=visit.id,
        uploaded_by=actor_user_id,
        purpose_acknowledged=True,
        original_filename=orig_name,
        stored_filename=stored_name,
        mime_type=mime,
        file_size_bytes=len(cleaned_bytes),
        sha256=digest,
        exif_stripped=True,
    )
    db.add(row)
    db.flush()
    record_audit_event(
        db,
        actor_user_id=actor_user_id,
        action="visit.evidence_uploaded",
        target_type="visit_evidence_photo",
        target_id=row.id,
        outcome="success",
        request_id=request_id,
    )
    db.commit()
    db.refresh(row)
    return to_evidence_out(row)


def list_visit_evidence_photos(
    db: Session,
    *,
    visit_id: UUID,
    actor_user_id: UUID,
    is_admin: bool,
) -> list[VisitEvidencePhotoOut]:
    visit = db.get(Visit, visit_id)
    if visit is None:
        raise AppError(404, "VISIT_NOT_FOUND", "Visit not found.")
    if not is_admin and visit.field_worker_id != actor_user_id:
        raise AppError(403, "FORBIDDEN", "Not authorised to view this visit's evidence.")
    rows = list(
        db.scalars(
            select(VisitEvidencePhoto)
            .where(VisitEvidencePhoto.visit_id == visit_id)
            .order_by(VisitEvidencePhoto.created_at.asc())
        )
    )
    return [to_evidence_out(r) for r in rows]


def read_evidence_photo_bytes(db: Session, photo_id: UUID) -> tuple[bytes, str]:
    row = db.get(VisitEvidencePhoto, photo_id)
    if row is None:
        raise AppError(404, "EVIDENCE_NOT_FOUND", "Evidence photo not found.")
    file_path = _storage_root() / row.stored_filename
    if not file_path.is_file():
        raise AppError(404, "EVIDENCE_FILE_MISSING", "Evidence file is unavailable.")
    return file_path.read_bytes(), row.mime_type
