from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from loguru import logger
from openai import NOT_GIVEN, APITimeoutError, OpenAIError, RateLimitError

from api.v1.dependencies.auth import get_current_user
from api.v1.endpoints.gpt.schemas import CreateCompletionRequestDTO
from core.clients import async_openai_client
from models.user import User

chat_completions_router = APIRouter()


@chat_completions_router.post('/chat/completions')
async def create_chat_completions(
    dto: CreateCompletionRequestDTO,
    user: Annotated[User, Depends(get_current_user)]
):
    messages = []
    for message in dto.messages:
        role = 'system' if message.role == 'developer' else message.role
        msg: dict = {'role': role, 'content': message.content}

        if message.tool_calls is not None:
            msg['tool_calls'] = [tc.model_dump() for tc in message.tool_calls]

        if message.tool_call_id is not None:
            msg['tool_call_id'] = message.tool_call_id

        if message.name is not None:
            msg['name'] = message.name

        messages.append(msg)

    tools = [dict(tool) for tool in dto.tools] if dto.tools else NOT_GIVEN
    tool_choice = dto.tool_choice if dto.tool_choice is not None else NOT_GIVEN
    max_tokens = dto.max_tokens if dto.max_tokens is not None else NOT_GIVEN

    async def generate_stream():
        try:
            stream = await async_openai_client.chat.completions.create(
                model=dto.model,
                messages=messages,
                max_tokens=max_tokens,
                temperature=dto.temperature,
                tools=tools,
                tool_choice=tool_choice,
                stream=True
            )

            async for chunk in stream:
                yield f"data: {chunk.model_dump_json()}\n\n"

            yield "data: [DONE]\n\n"

        except Exception as e:
            logger.error(f'Streaming error for user {user.id}: {e}')

    try:
        if dto.stream:
            return StreamingResponse(generate_stream(), media_type="text/event-stream")

        response = await async_openai_client.chat.completions.create(
            model=dto.model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=dto.temperature,
            tools=tools,
            tool_choice=tool_choice,
            stream=False
        )

        return response

    except RateLimitError as e:
        logger.error(f'GPT Rate limit has exceeded . Detail error: {e}. Request by user {user.id}')
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                            detail='Global rate limit has exceeded') from e
    except APITimeoutError as e:
        logger.error(f'GPT Timeout. Detail error: {e}')
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                            detail='Internal request timeout. Try again later') from e
    except OpenAIError as e:
        logger.error(f'OpenAI Error. Detail error: {e}')
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                            detail='Internal error. Try again later') from e
    except Exception as e:
        logger.error(f'Unexpected error. Detail error: {e}')
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                            detail='Internal server error. Try again later') from e