from google import genai
from google.genai import types

from app.core.config import settings
from app.models.invoice import Invoice
from app.models.receipts import Receipt
from app.prompts.registry import get_prompt
from app.services.validation_engine import ValidationResult
from app.tools.vendor_lookup import lookup_vendor

client = genai.Client(
    api_key=settings.google_api_key
)

def get_gemini_schema(model):
    schema = model.model_json_schema()

    def clean_schema(node):
        if isinstance(node, dict):
            node.pop("additionalProperties", None)
            node.pop("title", None)

            for value in node.values():
                clean_schema(value)

        elif isinstance(node, list):
            for item in node:
                clean_schema(item)

    clean_schema(schema)

    return schema

def match_vendor_with_gemini(vendor_name: str) -> dict:
    """
    Ask Gemini to identify and invoke the vendor lookup tool.
    Execute the requested function and return its result.
    """

    # Define the function Gemini can call
    vendor_lookup_declaration = types.FunctionDeclaration(
        name="lookup_vendor",
        description=(
            "Search the vendor registry for an existing vendor "
            "using its name. Use this when you need to verify "
            "whether an extracted vendor already exists."
        ),
        parameters=types.Schema(
            type=types.Type.OBJECT,
            properties={
                "vendor_name": types.Schema(
                    type=types.Type.STRING,
                    description="Name of the vendor to search for."
                )
            },
            required=["vendor_name"]
        )
    )

    vendor_tool = types.Tool(
        function_declarations=[vendor_lookup_declaration]
    )

    prompt = get_prompt(
        name="vendor_lookup",
        version="v1"
    )

    prompt = prompt.template.format(vendor_name=vendor_name)

    # Ask Gemini to decide and request the tool call
    response = client.models.generate_content(
        model=settings.primary_model,
        contents=prompt,
        config=types.GenerateContentConfig(
            tools=[vendor_tool]
        )
    )

    if not response.function_calls:
        raise ValueError(
            "Gemini did not invoke the vendor lookup function."
        )

    # Execute the requested function
    function_call = response.function_calls[0]

    if function_call.name != "lookup_vendor":
        raise ValueError(
            f"Unexpected function call: {function_call.name}"
        )

    arguments = dict(function_call.args)

    lookup_result = lookup_vendor(**arguments)

    # Send the function result back to Gemini
    function_response = types.Part.from_function_response(
        name=function_call.name,
        response={
            "result": lookup_result
        }
    )

    conversation = [
        types.Content(
            role="user",
            parts=[types.Part(text=prompt)]
        ),
        response.candidates[0].content,
        types.Content(
            role="user",
            parts=[function_response]
        )
    ]

    final_response = client.models.generate_content(
        model=settings.primary_model,
        contents=conversation
    )

    return {
        "vendor_lookup": lookup_result,
        "model_response": final_response.text
    }

def classify_document(
    file_bytes: bytes,
    mime_type: str
) -> str:

    prompt = get_prompt(
        name="classification",
        version="v1"
        )

    prompt = prompt.template

    document = types.Part.from_bytes(
        data=file_bytes,
        mime_type=mime_type
    )

    response = client.models.generate_content(
        model=settings.primary_model,
        contents=[prompt, document],
        config=types.GenerateContentConfig(
            response_mime_type="text/plain"
        )
    )

    document_type = response.text.strip().lower()

    if document_type not in {"invoice", "receipt"}:
        raise ValueError(
            f"Unsupported document classification: {document_type}"
        )

    return document_type


def extract_document(
    file_bytes: bytes,
    mime_type: str,
    document_type: str,
):

    schema_map = {
        "invoice": Invoice,
        "receipt": Receipt
    }

    if document_type not in schema_map:
        raise ValueError("Unsupported document type")

    schema = schema_map[document_type]

    prompt = get_prompt(
            name="extraction",
            version="v1"
            )

    prompt = prompt.template.format(document_type=document_type)

    document = types.Part.from_bytes(
        data=file_bytes,
        mime_type=mime_type
    )

    response = client.models.generate_content(
        model=settings.primary_model,
        contents=[prompt, document],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=get_gemini_schema(schema)
        )
    )

    if not response.text:
        raise ValueError("Gemini returned an empty response")

    # Explicit Pydantic validation
    extracted_data = schema.model_validate_json(
        response.text
    )

    return extracted_data

def repair_document(
    file_bytes: bytes,
    mime_type: str,
    document_type: str,
    extracted_data,
    validation_result: ValidationResult,
):
    schema_map = {
        "invoice": Invoice,
        "receipt": Receipt,
    }

    if document_type not in schema_map:
        raise ValueError("Unsupported document type")

    schema = schema_map[document_type]

    # Convert validation issues into readable JSON
    validation_feedback = validation_result.model_dump_json(
        indent=2
    )

    # Convert extracted data into JSON
    extracted_json = extracted_data.model_dump_json(
        indent=2
    )

    prompt = get_prompt(
        name="repair",
        version="v1"
    )

    prompt = prompt.template.format(
        document_type=document_type,
        extracted_json=extracted_json,
        validation_feedback=validation_feedback
    )

    document = types.Part.from_bytes(
        data=file_bytes,
        mime_type=mime_type
    )

    response = client.models.generate_content(
        model=settings.primary_model,
        contents=[prompt, document],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=get_gemini_schema(schema)
        )
    )

    if not response.text:
        raise ValueError("Gemini returned an empty repair response")

    repaired_data = schema.model_validate_json(
        response.text
    )

    return repaired_data