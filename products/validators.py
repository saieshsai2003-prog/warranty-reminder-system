"""Validation helpers for secure image and document file uploads."""

import os
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

ALLOWED_IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
ALLOWED_DOCUMENT_EXTENSIONS = {'.pdf', '.jpg', '.jpeg', '.png', '.webp'}


def _check_file_size(uploaded_file, max_mb: int) -> None:
    max_bytes = max_mb * 1024 * 1024
    if uploaded_file.size > max_bytes:
        raise ValidationError(
            f'File size ({uploaded_file.size / (1024 * 1024):.2f} MB) exceeds the {max_mb} MB limit.'
        )


def _verify_image_content(uploaded_file) -> None:
    pos = uploaded_file.tell() if hasattr(uploaded_file, 'tell') else 0
    try:
        img = Image.open(uploaded_file)
        img.verify()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ValidationError('Uploaded file is not a valid image.') from exc
    finally:
        if hasattr(uploaded_file, 'seek'):
            uploaded_file.seek(pos)


def validate_image_file(uploaded_file, max_mb: int = 5) -> None:
    """Validate an uploaded image file by extension, size, and Pillow integrity."""
    ext = os.path.splitext(uploaded_file.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        allowed = ', '.join(sorted(ALLOWED_IMAGE_EXTENSIONS))
        raise ValidationError(f'Unsupported image format "{ext}". Allowed: {allowed}.')
    _check_file_size(uploaded_file, max_mb=max_mb)
    _verify_image_content(uploaded_file)


def validate_document_file(uploaded_file, max_mb: int = 10) -> None:
    """Validate an invoice or warranty card upload (PDF or image)."""
    ext = os.path.splitext(uploaded_file.name)[1].lower()
    if ext not in ALLOWED_DOCUMENT_EXTENSIONS:
        allowed = ', '.join(sorted(ALLOWED_DOCUMENT_EXTENSIONS))
        raise ValidationError(f'Unsupported document format "{ext}". Allowed: {allowed}.')
    _check_file_size(uploaded_file, max_mb=max_mb)

    if ext == '.pdf':
        pos = uploaded_file.tell() if hasattr(uploaded_file, 'tell') else 0
        try:
            header = uploaded_file.read(5)
        finally:
            if hasattr(uploaded_file, 'seek'):
                uploaded_file.seek(pos)
        if header != b'%PDF-':
            raise ValidationError('Uploaded PDF file is invalid or corrupted.')
    else:
        _verify_image_content(uploaded_file)
