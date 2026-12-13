from uuid import uuid4

from fastapi import FastAPI, UploadFile, File, HTTPException

from app.core.config import settings
from app.services.ingestion import process_document
from app.llm import (
    classify_document, 
    extract_document, 
    repair_document,
    match_vendor_with_gemini
)
from app.services.validation_engine import validate_document
import logging

app = FastAPI(
    title=settings.app_name
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

logger = logging.getLogger(__name__)

def get_validation_score(validation):
    """
    Lower score means better validation results.

    Errors have higher priority than warnings.
    """
    return (
        validation.errors_count,
        validation.warnings_count
    )

@app.get("/health")
def health_check():
    return {"status": "OK"}


@app.post("/documents/extract")
async def extract_document_endpoint(file: UploadFile = File(...)):
    try:
        # 1. Ingest document
        file_bytes, mime_type = await process_document(file)

        # 2. Classify document
        document_type = classify_document(
            file_bytes=file_bytes,
            mime_type=mime_type
        )

        # 3. Initial extraction
        extracted_data = extract_document(
            file_bytes=file_bytes,
            mime_type=mime_type,
            document_type=document_type
        )

        # 4. Initial validation
        validation = validate_document(extracted_data)

        # Preserve the best extraction so far
        best_data = extracted_data
        best_validation = validation

        repair_attempts = 0
        repair_status = "not_needed"

        # 5. Repair loop
        while (
            best_validation.errors_count > 0
            and repair_attempts < settings.max_repair_attempts
        ):
            repair_attempts += 1
            repair_status = "in_progress"

            logger.info(
                "Attempting document repair",
                extra={
                    "attempt": repair_attempts,
                    "errors": best_validation.errors_count,
                    "warnings": best_validation.warnings_count,
                }
            )

            try:
                candidate_data = repair_document(
                    file_bytes=file_bytes,
                    mime_type=mime_type,
                    document_type=document_type,
                    extracted_data=best_data,
                    validation_result=best_validation,
                )

                # Validate repaired extraction
                candidate_validation = validate_document(candidate_data)

            except Exception:
                logger.exception(
                    "Document repair failed",
                    extra={"attempt": repair_attempts}
                )

                repair_status = "failed"
                break

            # 6. Compare candidate with best extraction
            candidate_score = get_validation_score(candidate_validation)
            best_score = get_validation_score(best_validation)

            if candidate_score < best_score:
                best_data = candidate_data
                best_validation = candidate_validation

                logger.info(
                    "Repair improved validation",
                    extra={
                        "attempt": repair_attempts,
                        "errors": best_validation.errors_count,
                        "warnings": best_validation.warnings_count,
                    }
                )

                if best_validation.errors_count == 0:
                    repair_status = "succeeded"
                    break

            else:
                logger.warning(
                    "Repair did not improve validation. Keeping previous extraction.",
                    extra={"attempt": repair_attempts}
                )

                repair_status = "no_improvement"
                break

        # 7. Vendor lookup using Gemini function calling
        vendor_match = None

        if best_data.vendor.name:
            try:
                vendor_match = match_vendor_with_gemini(
                    vendor_name=best_data.vendor.name
                )

                logger.info(
                    "Vendor lookup completed",
                    extra={
                        "vendor_name": best_data.vendor.name,
                        "matched": vendor_match["vendor_lookup"]["matched"],
                    }
                )

            except Exception:
                logger.exception("Vendor lookup failed")

                vendor_match = {
                    "status": "failed",
                    "message": "Vendor lookup could not be completed."
                }

        # 8. Final status
        if repair_status == "in_progress":
            repair_status = "max_attempts_reached"

        best_data.extraction_metadata.validation_status = (
            best_validation.status
        )

        # 9. Return best result
        return {
            "document_id": str(uuid4()),
            "document_type": document_type,
            "filename": file.filename,
            "extracted_data": best_data,
            "validation": best_validation,
            "repair_attempts": repair_attempts,
            "repair_status": repair_status,
            "vendor_match" : vendor_match
        }

    except HTTPException:
        raise

    except ValueError as e:
        raise HTTPException(
            status_code=422,
            detail=str(e)
        )

    except Exception as e:
        logger.exception("Document extraction failed")

        raise HTTPException(
            status_code=500,
            detail=f"Document extraction failed: {str(e)}"
        )

    finally:
        await file.close()