"""Getting validated data for the app: from an uploaded file or from the demo dataset.

No Streamlit code here, so these functions are easy to test.
"""

from __future__ import annotations

import io
from dataclasses import dataclass

from data.generate import OUTPUT_PATH as DEMO_PATH
from data.generate import generate_demo_dataset
from data.loader import DataLoadError, load_marketing_data
from data.validator import ValidationResult, validate_marketing_data

DEMO_NAME = "demo_marketing_data.csv (synthetic)"


@dataclass
class LoadedData:
    """What the app needs to know after loading: the source name and either a result or a load error."""
    source_name: str
    validation: ValidationResult | None = None
    load_error: str | None = None

    @property
    def ok(self) -> bool:
        return self.validation is not None and self.validation.is_valid


def load_uploaded(name: str, content: bytes) -> LoadedData:
    """Load and validate an uploaded file given as name + bytes (bytes are easy to cache)."""
    buffer = io.BytesIO(content)
    buffer.name = name
    try:
        raw = load_marketing_data(buffer)
    except DataLoadError as error:
        return LoadedData(source_name=name, load_error=str(error))
    return LoadedData(source_name=name, validation=validate_marketing_data(raw))


def load_demo() -> LoadedData:
    """Load the synthetic demo CSV; generate it in memory if the file is missing."""
    if DEMO_PATH.exists():
        result = load_uploaded(DEMO_PATH.name, DEMO_PATH.read_bytes())
        result.source_name = DEMO_NAME
        return result
    return LoadedData(source_name=DEMO_NAME, validation=validate_marketing_data(generate_demo_dataset()))
