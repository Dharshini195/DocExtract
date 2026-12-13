VENDOR_LOOKUP="""
    You are assisting with financial document processing.

    Check whether the following extracted vendor exists
    in the vendor registry.

    Extracted vendor name: {vendor_name}

    You MUST call the lookup_vendor function to perform
    this lookup.

    Do not assume a vendor exists without checking the registry.
    """