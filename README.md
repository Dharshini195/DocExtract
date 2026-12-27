# DocExtract

DocExtract is a small FastAPI service that accepts an invoice or receipt as a PDF or image, uses Google Gemini to identify and extract its contents, checks the extracted values against deterministic business rules, and optionally asks Gemini to repair validation errors. If a vendor name was extracted, the service also checks it against a small in-memory demo registry.

The application currently handles **invoices and receipts only**. It returns structured data; it does not persist uploaded documents or extraction results.

## What happens to an uploaded document?

```mermaid
flowchart TD
    A[Client uploads PDF or image] --> B[Validate file type, size, and content]
    B --> C[Gemini classifies as invoice or receipt]
    C --> D[Gemini extracts fields into the matching Pydantic schema]
    D --> E[Deterministic validation rules]
    E --> F{Validation errors?}
    F -- No --> I[Keep the extraction]
    F -- Yes --> G[Gemini repair attempt]
    G --> H[Validate repaired result and compare with best result]
    H --> J{Improved?}
    J -- Yes --> K{Errors remain and attempts available?}
    K -- Yes --> G
    K -- No --> I
    J -- No --> I
    I --> L{Vendor name present?}
    L -- Yes --> M[Gemini requests vendor lookup tool]
    M --> N[Search in-memory vendor registry]
    N --> O[Return extraction, validation, repair, and vendor results]
    L -- No --> O
```

## Architecture

```mermaid
flowchart LR
    Client -->|POST /documents/extract| API[FastAPI app<br/>app/main.py]
    API --> Ingestion[Ingestion and file checks<br/>app/services/ingestion.py]
    API --> LLM[Gemini integration<br/>app/llm.py]
    LLM --> Prompts[Versioned prompt registry<br/>app/prompts/]
    LLM --> Models[Invoice and receipt schemas<br/>app/models/]
    API --> Validation[Business-rule validation<br/>app/services/validation_engine.py]
    LLM --> VendorTool[Vendor matching tool<br/>app/tools/vendor_lookup.py]
    API --> Response[JSON result]
    Config[Settings from environment<br/>app/core/config.py] --> API
    Config --> LLM
```

### Main components

| Component | Responsibility |
| --- | --- |
| `app/main.py` | Creates the FastAPI application and defines the health and extraction endpoints. Coordinates classification, extraction, validation, repair, and vendor lookup. |
| `app/services/ingestion.py` | Reads the uploaded bytes and checks supported media type, maximum size, and basic PDF/image validity. |
| `app/llm.py` | Calls Gemini for document classification, schema-constrained extraction, repair, and vendor-lookup function calling. |
| `app/services/validation_engine.py` | Applies local business rules to extracted invoice and receipt data. |
| `app/models/` | Defines the Pydantic data models and validation result structures used for model output and API responses. |
| `app/prompts/` | Holds prompt text and a registry that selects named, versioned prompts. |
| `app/tools/vendor_lookup.py` | Performs fuzzy name matching against the current in-memory vendor list. |
| `app/core/config.py` | Loads application and Gemini settings from environment variables and `.env`. |

## Project structure

```text
DocExtract/
├── README.md
├── .env                         # Local settings; provide GOOGLE_API_KEY
└── app/
    ├── .gitignore
    ├── main.py                  # FastAPI app and endpoint orchestration
    ├── llm.py                   # Gemini calls and response parsing
    ├── core/
    │   ├── __init__.py
    │   └── config.py            # Cached application settings
    ├── models/
    │   ├── __init__.py
    │   ├── common.py            # Vendor, address, line item, metadata
    │   ├── invoice.py           # Invoice schema
    │   ├── receipts.py          # Receipt schema
    │   ├── response.py          # Shared extraction response model
    │   └── validation.py        # Validation issue and result models
    ├── prompts/
    │   ├── __init__.py
    │   ├── classification_prompt.py
    │   ├── registry.py          # Prompt names and versions
    │   ├── repair_prompt.py
    │   ├── system_prompt.py     # Extraction prompt
    │   └── tool_prompts.py      # Vendor lookup prompt
    ├── services/
    │   ├── __init__.py
    │   ├── ingestion.py         # Upload validation
    │   └── validation_engine.py # Business rules
    └── tools/
        ├── __init__.py
        └── vendor_lookup.py     # Demo vendor registry and fuzzy matching
```

Python bytecode/cache directories are generated at runtime and are not part of the application source.

## Requirements and configuration

- Python **3.10 or newer**
- A Google Gemini API key
- Network access to the Gemini API when processing documents

The project does not currently include a dependency lockfile or requirements manifest. Install the application dependencies in a virtual environment:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install "fastapi" "uvicorn[standard]" python-multipart google-genai pydantic pydantic-settings Pillow pycountry
```

Create or update a `.env` file in the **project root** (the directory from which Uvicorn is launched):

```dotenv
GOOGLE_API_KEY=your-google-api-key
PRIMARY_MODEL=gemini-2.5-flash
MAX_REPAIR_ATTEMPTS=2
APP_NAME=DocExtract
```

`GOOGLE_API_KEY` is required. The other values have defaults in `app/core/config.py`; the model default is `gemini-2.5-flash`, and the default repair-attempt limit is `2`. Do not publish a real API key.

## Run locally

From the project root, after activating the virtual environment and configuring `.env`:

```powershell
python -m uvicorn app.main:app --reload
```

The service is available at `http://127.0.0.1:8000`. Useful endpoints:

| URL | Description |
| --- | --- |
| `GET /health` | Liveness check; returns `{"status":"OK"}`. |
| `POST /documents/extract` | Extracts and validates one uploaded document. Send the file as multipart form field `file`. |
| `GET /docs` | Interactive Swagger UI generated by FastAPI. |
| `GET /openapi.json` | OpenAPI schema. |

Example health check:

```powershell
curl.exe http://127.0.0.1:8000/health
```

Example extraction request (replace the path with a local PDF or image):

```powershell
curl.exe -X POST "http://127.0.0.1:8000/documents/extract" `
  -F "file=@C:\path\to\invoice.pdf;type=application/pdf"
```

## Extraction workflow

1. **Receive and inspect the upload.** The endpoint passes the `UploadFile` to the ingestion service. Empty or malformed files are rejected.
2. **Classify the document.** Gemini classifies it as exactly `invoice` or `receipt`. Other classifications are rejected.
3. **Extract structured fields.** The appropriate Pydantic schema is provided as the expected JSON response schema, and Gemini's JSON is validated again locally.
4. **Validate business rules.** The validation engine checks required information, date relationships, currency codes, financial values, totals, and line items.
5. **Repair errors if needed.** If the result has validation **errors**, the service asks Gemini to correct it, validates the candidate, and keeps it only if its `(error count, warning count)` score improves. It tries up to `MAX_REPAIR_ATTEMPTS`. Warnings alone do not start a repair.
6. **Look up the vendor if possible.** When a non-empty vendor name exists, Gemini is asked to invoke `lookup_vendor`; the tool searches the demo registry using a similarity threshold of 0.85.
7. **Return the best result.** The response includes the selected extraction, validation result, repair outcome, and vendor lookup result where available. Uploaded documents and results are not saved by this application.

### Supported uploads

| Format | Accepted content type | Limit / check |
| --- | --- | --- |
| PDF | `application/pdf` | Maximum 20 MiB; checks for the `%PDF-` file signature. |
| JPEG | `image/jpeg` or `image/jpg` | Maximum 20 MiB; Pillow verifies the image. |
| PNG | `image/png` | Maximum 20 MiB; Pillow verifies the image. |
| WebP | `image/webp` | Maximum 20 MiB; Pillow verifies the image. |

The request is rejected if the content type is unsupported, the content is empty or invalid, or the upload exceeds the size limit.

### Extracted data models

| Document | Principal fields |
| --- | --- |
| Invoice | Vendor, invoice number/date, due date, currency, subtotal, tax, discount, total, line items, and extraction metadata. |
| Receipt | Vendor, receipt number, transaction date/time, currency, subtotal, tax, total, payment method, amount paid, change, line items, and extraction metadata. |
| Shared fields | Vendor name and optional contact/address details; line-item description, quantity, unit price, and amount; extraction confidence and validation status. |

Dates, amounts, and other fields are typed by Pydantic. Optional fields can be `null` when the source document does not show a value; fields with model defaults may also be omitted.

### Validation rules

The validator reports issues with `error` or `warning` severity and summarizes the result as `valid`, `invalid`, or `needs_review`.

| Check | Result |
| --- | --- |
| Missing vendor name | Warning |
| Missing invoice number/date or receipt number/transaction date | Warning |
| Invoice due date earlier than invoice date | Error |
| Receipt amount paid below total | Error |
| Receipt change does not equal amount paid minus total (tolerance `0.02`) | Error |
| Currency not recognized as an ISO 4217 currency code | Error |
| Negative subtotal, tax, total, invoice discount, or line-item values | Error |
| Total inconsistent with subtotal + tax - discount when subtotal and tax are present (tolerance `0.02`) | Error |
| Line-item quantity × unit price inconsistent with amount (tolerance `0.02`) | Error |
| Sum of line items inconsistent with subtotal (tolerance `0.02`) | Error |

## API response and errors

A successful extraction returns a JSON object with these top-level fields:

| Field | Meaning |
| --- | --- |
| `document_id` | Generated ID for this response; it is not a persisted database ID. |
| `document_type` | `invoice` or `receipt`. |
| `filename` | Name supplied with the uploaded file. |
| `extracted_data` | Parsed invoice or receipt fields, including extraction metadata. |
| `validation` | Validation status, issue list, and error/warning counts. |
| `repair_attempts` | Number of repair calls attempted. |
| `repair_status` | Such as `not_needed`, `succeeded`, `no_improvement`, `failed`, or `max_attempts_reached`. |
| `vendor_match` | Vendor lookup result, `null` when no name is available, or a failure object if lookup failed. |

Typical HTTP errors:

| Status | Meaning |
| --- | --- |
| `400` | Empty/invalid PDF or corrupted image. |
| `413` | Upload exceeds 20 MiB. |
| `415` | Unsupported content type. |
| `422` | Classification or document content could not be processed as a supported type. |
| `500` | Unexpected extraction or processing failure. |

## Development notes

- Prompt text is versioned by name in `app/prompts/registry.py`; the current prompts are `v1`.
- The vendor registry in `app/tools/vendor_lookup.py` is sample data held in memory, not a database.
- Settings are cached for the process lifetime. Restart the server after changing environment settings.
- There is no test suite or dependency manifest in the current repository snapshot.
- A quick syntax check can be run from the project root with:

  ```powershell
  python -m compileall app
  ```
