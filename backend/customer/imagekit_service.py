import os
import posixpath
from urllib.parse import urljoin

from django.conf import settings
from django.core.files.base import File
from django.core.files.storage import FileSystemStorage, Storage
from django.core.files.utils import validate_file_name
from django.utils.deconstruct import deconstructible
from imagekitio import ImageKit


def _clean_private_key():
    return (
        os.environ.get("IMAGEKIT_PRIVATE_KEY", "")
        .strip()
        .strip('"')
        .strip("'")
    )


def get_imagekit_client():
    """Return an initialized ImageKit client when IMAGEKIT_PRIVATE_KEY is configured."""
    private_key = _clean_private_key()
    if not private_key:
        return None
    if private_key.startswith("public_"):
        raise RuntimeError(
            "IMAGEKIT_PRIVATE_KEY is set to a Public Key (public_...). "
            "Set your ImageKit Private Key (private_...) in Zoho Catalyst AppSail Environment Variables."
        )
    return ImageKit(private_key=private_key)


def _read_file_bytes(image_file):
    """Read raw bytes safely from bytes, Django UploadedFile/File, or binary streams."""
    if isinstance(image_file, (bytes, bytearray)):
        return bytes(image_file)
    if hasattr(image_file, "seek"):
        try:
            image_file.seek(0)
        except Exception:
            pass
    data = image_file.read()
    if isinstance(data, str):
        return data.encode("utf-8")
    return data


def upload_product_image(image_file, file_name, folder="/gift-shop/products"):
    """Upload an image to ImageKit and return its hosted URL."""
    client = get_imagekit_client()
    if client is None:
        raise RuntimeError(
            "IMAGEKIT_PRIVATE_KEY environment variable is not set."
        )
    file_bytes = _read_file_bytes(image_file)
    clean_name = posixpath.basename(str(file_name or "upload.jpg")) or "upload.jpg"
    try:
        response = client.files.upload(
            file=file_bytes,
            file_name=clean_name,
            folder=folder,
            use_unique_file_name=True,
        )
    except Exception as exc:
        raise RuntimeError(f"ImageKit upload failed: {exc}") from exc
    if not getattr(response, "url", None):
        raise RuntimeError("ImageKit upload did not return a URL.")
    return response.url


def _resolve_folder(upload_name):
    """Map Django upload_to relative path (e.g. 'products/x.jpg') to ImageKit folder."""
    normalized = str(upload_name or "").replace("\\", "/").lstrip("/")
    dirname = posixpath.dirname(normalized).strip("/")
    if dirname:
        return f"/gift-shop/{dirname}"
    return "/gift-shop/products"


@deconstructible
class ImageKitMediaStorage(Storage):
    """Django Storage backend that uploads media to ImageKit and persists the URL."""

    def __init__(self):
        self._local = FileSystemStorage(
            location=settings.MEDIA_ROOT,
            base_url=settings.MEDIA_URL,
        )

    def _open(self, name, mode="rb"):
        return self._local._open(name, mode)

    def save(self, name, content, max_length=None):
        """Upload content to ImageKit and store its hosted URL in the model field."""
        if name is None:
            name = getattr(content, "name", "upload.jpg")
        if not hasattr(content, "chunks"):
            content = File(content, name)

        validate_file_name(name, allow_relative_path=True)
        uploaded_url = self._save(name, content)
        if max_length and len(uploaded_url) > max_length:
            raise ValueError(
                f"ImageKit URL exceeds max_length ({max_length}): {uploaded_url}"
            )
        return uploaded_url

    def _save(self, name, content):
        folder = _resolve_folder(name)
        file_name = posixpath.basename(str(name).replace("\\", "/")) or "upload.jpg"
        return upload_product_image(content, file_name, folder=folder)

    def exists(self, name):
        if not name or str(name).startswith(("http://", "https://")):
            return False
        return self._local.exists(name)

    def delete(self, name):
        if not name or str(name).startswith(("http://", "https://")):
            return
        self._local.delete(name)

    def size(self, name):
        if not name or str(name).startswith(("http://", "https://")):
            return 0
        return self._local.size(name)

    def url(self, name):
        if not name:
            return ""
        name_str = str(name)
        if name_str.startswith(("http://", "https://", "data:")):
            return name_str
        base = settings.MEDIA_URL or "/media/"
        if not base.startswith("/"):
            base = "/" + base
        return urljoin(base, name_str.lstrip("/"))
