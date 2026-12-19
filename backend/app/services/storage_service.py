import logging
import mimetypes
import os
import re
import uuid
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from dotenv import load_dotenv
from supabase import Client, ClientOptions, create_client

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

DEFAULT_STORAGE_BUCKET = "contextiq-files"


def get_storage_bucket() -> str:
    return os.getenv("SUPABASE_STORAGE_BUCKET", DEFAULT_STORAGE_BUCKET).strip() or DEFAULT_STORAGE_BUCKET


def _get_supabase_config():
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")
    if not url or not key:
        raise ValueError("SUPABASE_URL or SUPABASE_KEY is missing from backend/.env")
    return url, key


def get_authenticated_storage_client(access_token: str) -> Client:
    """
    Create a per-request Supabase client scoped to the authenticated user's JWT
    so Supabase Storage enforces bucket RLS policies via auth.uid().
    """
    if not access_token or not isinstance(access_token, str):
        raise ValueError("Authenticated access token is required for Storage access.")

    url, key = _get_supabase_config()
    options = ClientOptions(
        headers={"Authorization": f"Bearer {access_token}"},
        persist_session=False,
        auto_refresh_token=False,
    )
    return create_client(url, key, options=options)


def build_image_object_path(user_id, document_id, filename: str) -> str:
    """
    Build a collision-resistant Storage object key:
    <user_uuid>/<document_uuid>/<unique_image_filename>
    """
    user_uuid = str(uuid.UUID(str(user_id)))
    document_uuid = str(uuid.UUID(str(document_id)))

    base_name = os.path.basename(filename or "image.png")
    stem, ext = os.path.splitext(base_name)
    safe_stem = re.sub(r"[^a-zA-Z0-9._-]", "_", stem) or "image"
    safe_ext = re.sub(r"[^a-zA-Z0-9.]", "", ext.lower()) or ".png"
    unique_suffix = uuid.uuid4().hex[:8]

    return f"{user_uuid}/{document_uuid}/{safe_stem}_{unique_suffix}{safe_ext}"


def is_legacy_local_path(image_path: Optional[str]) -> bool:
    """
    Return True if image_path looks like a legacy local filesystem path
    rather than a Supabase Storage key (<user_uuid>/<document_uuid>/<file>).
    """
    if not image_path:
        return False

    normalized = image_path.replace("\\", "/").strip()
    if normalized.startswith("/") or (len(normalized) >= 2 and normalized[1] == ":"):
        return True
    if "backend/storage/" in normalized or normalized.startswith("extracted_images/"):
        return True

    parts = normalized.split("/")
    if len(parts) == 3:
        try:
            uuid.UUID(parts[0])
            uuid.UUID(parts[1])
            return False
        except ValueError:
            return True

    return True


def guess_image_mime_type(path_or_filename: str, fallback_format: Optional[str] = None) -> str:
    media_type, _ = mimetypes.guess_type(path_or_filename)
    if media_type and media_type.startswith("image/"):
        return media_type
    if fallback_format:
        fmt = fallback_format.lower().lstrip(".")
        if fmt == "jpg":
            fmt = "jpeg"
        if fmt in {"png", "jpeg", "webp", "gif", "bmp"}:
            return f"image/{fmt}"
    return "application/octet-stream"


class SupabaseStorageService:
    """Backend-only wrapper for private Supabase Storage bucket operations."""

    def __init__(self, bucket_name: Optional[str] = None):
        self.bucket_name = bucket_name or get_storage_bucket()

    def upload_bytes(
        self,
        access_token: str,
        object_path: str,
        data: bytes,
        content_type: str = "application/octet-stream",
    ) -> str:
        if not data:
            raise ValueError("Cannot upload empty image bytes.")

        client = get_authenticated_storage_client(access_token)
        client.storage.from_(self.bucket_name).upload(
            path=object_path,
            file=data,
            file_options={
                "content-type": content_type,
                "upsert": "true",
            },
        )
        return object_path

    def download_bytes(self, access_token: str, object_path: str) -> bytes:
        client = get_authenticated_storage_client(access_token)
        return client.storage.from_(self.bucket_name).download(object_path)

    def delete_objects(
        self,
        access_token: str,
        object_paths: Iterable[str],
        expected_prefix: Optional[str] = None,
    ) -> Dict[str, List[str]]:
        valid_paths = []
        skipped = []

        for path in object_paths:
            if not path:
                continue
            normalized = path.replace("\\", "/").lstrip("/")
            if expected_prefix and not normalized.startswith(expected_prefix):
                logger.warning("Skipping Storage object outside expected prefix.")
                skipped.append(path)
                continue
            valid_paths.append(normalized)

        if not valid_paths:
            return {"deleted": [], "failed": [], "skipped": skipped}

        try:
            client = get_authenticated_storage_client(access_token)
            client.storage.from_(self.bucket_name).remove(valid_paths)
            return {"deleted": valid_paths, "failed": [], "skipped": skipped}
        except Exception:
            logger.exception("Failed to remove one or more objects from Supabase Storage.")
            return {"deleted": [], "failed": valid_paths, "skipped": skipped}
