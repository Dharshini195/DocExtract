from dataclasses import dataclass
from app.prompts.repair_prompt import REPAIR_PROMPT
from app.prompts.system_prompt import SYSTEM_PROMPT
from app.prompts.classification_prompt import CLASSIFY_PROMPT
from app.prompts.tool_prompts import VENDOR_LOOKUP


@dataclass(frozen=True)
class PromptVersion:
    name: str
    version: str
    template: str


PROMPT_REGISTRY = {
    "classification": {
        "v1": PromptVersion(
            name="classification",
            version="v1",
            template=CLASSIFY_PROMPT,
        ),
    },

    "extraction": {
        "v1": PromptVersion(
            name="extraction",
            version="v1",
            template=SYSTEM_PROMPT,
        ),
    },

    "repair": {
        "v1": PromptVersion(
            name="repair",
            version="v1",
            template=REPAIR_PROMPT,
        ),
    },

    "vendor_lookup": {
        "v1": PromptVersion(
            name="vendor_lookup",
            version="v1",
            template=VENDOR_LOOKUP,
        ),
    },

}


def get_prompt(
    name: str,
    version: str | None = None,
) -> PromptVersion:

    if name not in PROMPT_REGISTRY:
        raise ValueError(f"Unknown prompt: {name}")

    versions = PROMPT_REGISTRY[name]

    if version is None:
        version = max(
            versions,
            key=lambda item: int(item.lstrip("v")),
        )

    if version not in versions:
        raise ValueError(
            f"Prompt '{name}' does not have version '{version}'"
        )

    return versions[version]