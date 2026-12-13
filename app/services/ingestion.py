from io import BytesIO

from fastapi import UploadFile, HTTPException
from PIL import Image


MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB

SUPPORTED_IMAGE_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/jpg"
}

SUPPORTED_PDF_TYPE = "application/pdf"


async def process_document(file: UploadFile) -> tuple[bytes, str]:

    # Read uploaded file
    file_bytes = await file.read()

    # Check empty file
    if not file_bytes:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty."
        )

    # Check file size
    if len(file_bytes) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds the 20 MB limit."
        )

    content_type = file.content_type

    # Validate PDF
    if content_type == SUPPORTED_PDF_TYPE:

        if not file_bytes.startswith(b"%PDF-"):
            raise HTTPException(
                status_code=400,
                detail="Invalid PDF file."
            )

        return file_bytes, SUPPORTED_PDF_TYPE

    # Validate image
    if content_type in SUPPORTED_IMAGE_TYPES:

        try:
            image = Image.open(BytesIO(file_bytes))
            image.verify()

        except Exception:
            raise HTTPException(
                status_code=400,
                detail="Invalid or corrupted image."
            )

        return file_bytes, content_type

    raise HTTPException(
        status_code=415,
        detail="Unsupported file format. Upload PDF, JPEG, PNG or WEBP."
    )