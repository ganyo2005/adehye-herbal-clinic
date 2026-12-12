"""
Shared helpers for safe image uploads.

- validate_image_file: rejects files that are too big or are not real
  JPEG/PNG/WEBP images (Django's ImageField already checks Pillow can open them).
- optimize_image: shrinks very large photos so pages load fast on mobile data.
"""
from io import BytesIO

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.validators import FileExtensionValidator
from PIL import Image, ImageOps

ALLOWED_IMAGE_EXTENSIONS = ["jpg", "jpeg", "png", "webp"]
ALLOWED_PIL_FORMATS = {"JPEG", "PNG", "WEBP"}

image_extension_validator = FileExtensionValidator(allowed_extensions=ALLOWED_IMAGE_EXTENSIONS)


def validate_image_file(file):
    max_size = getattr(settings, "MAX_UPLOAD_IMAGE_SIZE", 5 * 1024 * 1024)
    if file.size and file.size > max_size:
        raise ValidationError(f"Image is too large. The maximum size is {max_size // (1024 * 1024)} MB.")
    try:
        pos = file.tell() if hasattr(file, "tell") else 0
        img = Image.open(file)
        fmt = img.format
        img.verify()
        if hasattr(file, "seek"):
            file.seek(pos)
    except Exception:
        raise ValidationError("Upload a valid image. The file is not a readable picture.")
    if fmt not in ALLOWED_PIL_FORMATS:
        raise ValidationError("Only JPG, PNG or WEBP images are allowed.")


IMAGE_VALIDATORS = [image_extension_validator, validate_image_file]


def optimize_image(field_file, max_px=1400, quality=82):
    """
    Resize an uploaded image in place if it is wider/taller than max_px.
    Call only for a *newly uploaded* file (not on every save).
    Returns True if the file was replaced.
    """
    if not field_file:
        return False
    try:
        field_file.open()
        img = Image.open(field_file)
        img = ImageOps.exif_transpose(img)
        if max(img.size) <= max_px:
            return False
        img.thumbnail((max_px, max_px), Image.LANCZOS)
        fmt = "PNG" if img.mode in ("RGBA", "LA", "P") else "JPEG"
        if fmt == "JPEG" and img.mode != "RGB":
            img = img.convert("RGB")
        buffer = BytesIO()
        img.save(buffer, format=fmt, quality=quality, optimize=True)
        name = field_file.name.rsplit("/", 1)[-1].rsplit(".", 1)[0] + (".png" if fmt == "PNG" else ".jpg")
        field_file.save(name, ContentFile(buffer.getvalue()), save=False)
        return True
    except Exception:
        # Never block saving a product because optimisation failed.
        return False
