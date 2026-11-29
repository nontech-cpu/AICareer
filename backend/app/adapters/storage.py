from pathlib import Path
import uuid
import boto3

from app.core.config import get_settings


class StorageAdapter:
    def save_bytes(self, folder: str, filename: str, content: bytes, content_type: str) -> str:
        settings = get_settings()
        safe_suffix = Path(filename).suffix.lower()[:12]
        file_key = f"{folder}/{uuid.uuid4()}{safe_suffix}"

        if settings.STORAGE_PROVIDER == "local":
            base_dir = Path(settings.LOCAL_UPLOAD_DIR).resolve()
            dest = base_dir / file_key
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(content)
            return file_key

        if settings.STORAGE_PROVIDER == "s3":
            client = boto3.client(
                "s3",
                region_name=settings.S3_REGION or None,
                endpoint_url=settings.S3_ENDPOINT_URL or None,
                aws_access_key_id=settings.S3_ACCESS_KEY_ID or None,
                aws_secret_access_key=settings.S3_SECRET_ACCESS_KEY or None,
            )
            client.put_object(
                Bucket=settings.S3_BUCKET,
                Key=file_key,
                Body=content,
                ContentType=content_type,
            )
            return file_key

        raise ValueError(f"Unsupported STORAGE_PROVIDER: {settings.STORAGE_PROVIDER}")

    def delete_key(self, file_key: str) -> None:
        settings = get_settings()
        if settings.STORAGE_PROVIDER == "local":
            target = Path(settings.LOCAL_UPLOAD_DIR).resolve() / file_key
            if target.exists():
                target.unlink()
            return
        if settings.STORAGE_PROVIDER == "s3":
            client = boto3.client(
                "s3",
                region_name=settings.S3_REGION or None,
                endpoint_url=settings.S3_ENDPOINT_URL or None,
                aws_access_key_id=settings.S3_ACCESS_KEY_ID or None,
                aws_secret_access_key=settings.S3_SECRET_ACCESS_KEY or None,
            )
            client.delete_object(Bucket=settings.S3_BUCKET, Key=file_key)
