REPAIR_PROMPT="""
    You are correcting an extracted {document_type}.

    The original document is attached.

    The previously extracted data:
    {extracted_json}

    Validation feedback:
    {validation_feedback}

    Your task:
    1. Review the original document carefully.
    2. Correct fields responsible for validation errors.
    3. Preserve fields that are already correct.
    4. Do not invent or assume missing information.
    5. If a value cannot be verified from the document, preserve
       its existing value or return null if the field is optional.
    6. Ensure financial calculations are consistent with the
       original document.
    7. Return the complete corrected document using the required schema.

    Important:
    - Treat the original document as the source of truth.
    - Do not blindly change values just to satisfy validation rules.
    - Do not include explanations or markdown.
    """