SYSTEM_PROMPT="""
    Extract all available information from this {document_type}.

    Instructions:
    1. Extract only information visible in the document.
    2. Never invent or assume missing values.
    3. Return null for missing optional fields.
    4. Preserve the original currency.
    5. Extract every visible line item.
    6. Ensure numerical values are accurate.
    """