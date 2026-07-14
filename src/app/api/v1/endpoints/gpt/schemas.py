from typing import Any, Literal

from openai.types.chat import ChatCompletionToolParam
from pydantic import BaseModel


class ToolCallFunctionDTO(BaseModel):
    name: str
    arguments: str 


class ToolCallDTO(BaseModel):
    id: str
    type: Literal['function'] = 'function'
    function: ToolCallFunctionDTO


class MessageDTO(BaseModel):
    role: Literal['user', 'system', 'assistant', 'tool', 'developer']
    content: str | None = None

    tool_calls: list[ToolCallDTO] | None = None

    tool_call_id: str | None = None
    name: str | None = None


class CreateCompletionRequestDTO(BaseModel):
    model: str = 'codestral-latest'
    messages: list[MessageDTO]

    max_tokens: int | None = None
    temperature: float = 1.0

    stream: bool = True

    tools: list[ChatCompletionToolParam] | None = None
    tool_choice: Literal['auto', 'none', 'any'] | dict[str, Any] | None = None