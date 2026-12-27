from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class ApiModel(BaseModel):
    """Base of all API models: snake_case in Python, camelCase in the JSON."""

    model_config = ConfigDict(alias_generator=to_camel, validate_by_name=True)
