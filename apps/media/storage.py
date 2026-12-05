"""Storage abstraction for uploaded media.

Backend is selected via the MEDIA_STORAGE_BACKEND setting:
  'local'      — Django default_storage (MEDIA_ROOT)
  'cloudinary' — Cloudinary (requires CLOUDINARY_URL env var)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.core.files.storage import default_storage
from django.utils.text import get_valid_filename


@dataclass(frozen=True)
class StoredMedia:
    name: str
    url: str
    public_id: str
    url_optimized: str = field(default='')
    thumbnail_url: str = field(default='')


class LocalMediaStorage:
    """Persist uploads in MEDIA_ROOT using Django's configured storage."""

    def save(self, uploaded_file, *, user_id: str, media_type: str) -> StoredMedia:
        suffix = Path(uploaded_file.name or 'arquivo').suffix.lower()
        filename = get_valid_filename(Path(uploaded_file.name or 'arquivo').stem)[:80]
        name = f"media/{user_id}/{media_type.lower()}/{uuid4()}_{filename}{suffix}"
        stored_name = default_storage.save(name, uploaded_file)
        url = default_storage.url(stored_name)
        return StoredMedia(name=stored_name, url=url, public_id=stored_name,
                           url_optimized=url, thumbnail_url=url)

    def delete(self, public_id: str) -> None:
        if public_id:
            default_storage.delete(public_id)


class CloudinaryMediaStorage:
    """Upload media to Cloudinary. Requires CLOUDINARY_URL env var."""

    # Transformation presets
    _PHOTO_OPTIMIZED = 'q_auto,f_auto,w_1200'
    _PHOTO_THUMB     = 'c_fill,w_400,h_300,q_auto,f_auto'
    _VIDEO_THUMB     = 'c_fill,w_400,h_300,so_1,f_jpg'

    def save(self, uploaded_file, *, user_id: str, media_type: str) -> StoredMedia:
        import cloudinary.uploader

        folder = f"aluguel360/{user_id}/{media_type.lower()}"
        is_video = media_type.upper() == 'VIDEO'
        resource_type = 'video' if is_video else 'image'

        result = cloudinary.uploader.upload(
            uploaded_file,
            folder=folder,
            resource_type=resource_type,
            use_filename=True,
            unique_filename=True,
            overwrite=False,
        )

        public_id = result['public_id']
        url = result['secure_url']
        url_optimized = self._build_url(public_id, self._PHOTO_OPTIMIZED, resource_type)

        if is_video:
            thumbnail_url = self._build_url(public_id, self._VIDEO_THUMB, 'video')
        else:
            thumbnail_url = self._build_url(public_id, self._PHOTO_THUMB, 'image')

        return StoredMedia(
            name=public_id,
            url=url,
            public_id=public_id,
            url_optimized=url_optimized,
            thumbnail_url=thumbnail_url,
        )

    def delete(self, public_id: str) -> None:
        if not public_id:
            return
        import cloudinary.uploader
        try:
            cloudinary.uploader.destroy(public_id, resource_type='image')
        except Exception:
            try:
                cloudinary.uploader.destroy(public_id, resource_type='video')
            except Exception:
                pass

    @staticmethod
    def _build_url(public_id: str, transformation: str, resource_type: str) -> str:
        import cloudinary
        cloud = cloudinary.config()
        return (
            f"https://res.cloudinary.com/{cloud.cloud_name}"
            f"/{resource_type}/upload/{transformation}/{public_id}"
        )


def get_media_storage() -> LocalMediaStorage | CloudinaryMediaStorage:
    backend = getattr(settings, 'MEDIA_STORAGE_BACKEND', 'local')
    if backend == 'cloudinary':
        return CloudinaryMediaStorage()
    return LocalMediaStorage()
