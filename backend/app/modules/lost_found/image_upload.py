from io import BytesIO
from typing import BinaryIO

from PIL import Image

from app.core.exceptions import AppError

CONTENT_TYPES = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 20_000_000


def validate(file: BinaryIO) -> tuple[bytes, str]:
    content = file.read(MAX_FILE_BYTES + 1)
    if len(content) > MAX_FILE_BYTES:
        raise AppError("BAD_REQUEST", 413, "图片大小不能超过 5 MB")
    try:
        with Image.open(BytesIO(content), formats=list(CONTENT_TYPES)) as photo:
            if photo.width * photo.height > MAX_PIXELS or getattr(photo, "n_frames", 1) != 1:
                raise AppError("BAD_REQUEST", 415, "请上传不超过 2000 万像素的静态照片")
            photo.load()
            return content, CONTENT_TYPES[photo.format]
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise AppError("BAD_REQUEST", 415, "请上传有效的 JPEG、PNG 或 WebP 图片") from exc
