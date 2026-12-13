from difflib import SequenceMatcher


# Temporary vendor master data.
# Later, this will come from the database.
VENDOR_REGISTRY = [
    {
        "vendor_id": "V001",
        "name": "DEMO - Sliced Invoices",
        "tax_id": "AZ123456",
        "country": "Arizona",
    },
    {
        "vendor_id": "V002",
        "name": "Green Supermarket",
        "tax_id": "US987654",
        "country": "United States",
    },
    {
        "vendor_id": "V003",
        "name": "Walmart",
        "tax_id": "US456789",
        "country": "United States",
    },
]


def lookup_vendor(vendor_name: str) -> dict:
    """
    Find an existing vendor using its name.

    Args:
        vendor_name: Vendor name extracted from the document.

    Returns:
        Matching vendor details and similarity score.
    """

    if not vendor_name or not vendor_name.strip():
        return {
            "matched": False,
            "message": "Vendor name is empty.",
        }

    best_match = None
    best_score = 0.0

    for vendor in VENDOR_REGISTRY:
        score = SequenceMatcher(
            None,
            vendor_name.strip().lower(),
            vendor["name"].lower(),
        ).ratio()

        if score > best_score:
            best_score = score
            best_match = vendor

    # Require at least 85% similarity
    if best_score < 0.85:
        return {
            "matched": False,
            "searched_name": vendor_name,
            "message": "No sufficiently similar vendor found.",
        }

    return {
        "matched": True,
        "searched_name": vendor_name,
        "vendor": best_match,
        "similarity": round(best_score, 3),
    }