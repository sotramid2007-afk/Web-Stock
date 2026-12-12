"""
Pluggable Product Image Storage Service.
- Uses S3-compatible Neon Object Storage (via boto3) when S3_ENDPOINT_URL, S3_BUCKET,
  S3_ACCESS_KEY_ID, and S3_SECRET_ACCESS_KEY are configured.
- Falls back cleanly to local disk (backend/app/static/uploads) for local development.
"""

import uuid
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

from app.config import Settings, get_settings

CONTENT_TYPE_MAP = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
}


def _create_s3_client(cfg: Settings):
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=cfg.s3_endpoint_url,
        aws_access_key_id=cfg.s3_access_key_id,
        aws_secret_access_key=cfg.s3_secret_access_key,
        region_name=cfg.s3_region or "auto",
        config=Config(signature_version="s3v4"),
    )


def upload_product_image(
    ext: str, content: bytes, cfg: Optional[Settings] = None
) -> str:
    """Stores verified raster image bytes and returns only the public URL/path."""
    active_cfg = cfg or get_settings()
    filename = f"{uuid.uuid4().hex}{ext}"

    if active_cfg.is_s3_configured:
        object_key = f"products/{filename}"
        client = _create_s3_client(active_cfg)
        client.put_object(
            Bucket=active_cfg.s3_bucket,
            Key=object_key,
            Body=content,
            ContentType=CONTENT_TYPE_MAP.get(ext, "application/octet-stream"),
            CacheControl="public, max-age=31536000, immutable",
        )
        if active_cfg.s3_public_base_url:
            base = active_cfg.s3_public_base_url.rstrip("/")
            return f"{base}/{object_key}"
        endpoint = active_cfg.s3_endpoint_url.rstrip("/")
        return f"{endpoint}/{active_cfg.s3_bucket}/{object_key}"

    upload_dir = Path(active_cfg.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    (upload_dir / filename).write_bytes(content)
    return f"/static/uploads/{filename}"


def delete_product_image(image_url: Optional[str], cfg: Optional[Settings] = None) -> None:
    """Best-effort cleanup of an orphaned local or S3-stored product image."""
    if not image_url:
        return
    active_cfg = cfg or get_settings()

    if image_url.startswith("/static/uploads/"):
        file_path = Path(active_cfg.upload_dir) / Path(image_url).name
        if file_path.is_file():
            file_path.unlink(missing_ok=True)
        return

    if active_cfg.is_s3_configured and "/products/" in image_url:
        parsed = urlparse(image_url)
        idx = parsed.path.find("/products/")
        if idx != -1:
            object_key = parsed.path[idx + 1 :]
            try:
                client = _create_s3_client(active_cfg)
                client.delete_object(Bucket=active_cfg.s3_bucket, Key=object_key)
            except Exception:
                # Never fail item deletion if remote object was already removed
                pass
