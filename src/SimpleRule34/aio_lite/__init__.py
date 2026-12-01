from __future__ import annotations

from typing import Any

import httpx

from ..core import DEFAULT_TIMEOUT
from ..core.async_api import AsyncRule34Api
from ..exceptions import ApiException, RequestMoreThanAvailableException
from ..types import Rule34TagType
from ..types.lite import (
    ASYNC_LITE_ADAPTER,
    AsyncLiteFile,
    LiteAutocomplete,
    LiteComment,
    LitePost,
    LiteTag,
    PydanticCompatMixin,
)

File = AsyncLiteFile
Rule34Post = LitePost
Rule34Comment = LiteComment
Rule34Tag = LiteTag
Rule34Autocomplete = LiteAutocomplete


class Rule34Api(AsyncRule34Api):
    """Asynchronous Rule34 API client returning lightweight dataclass models."""

    def __init__(
        self,
        user_id: int,
        api_key: str,
        *,
        timeout: float = DEFAULT_TIMEOUT,
        max_connections: int = 15,
        client: httpx.AsyncClient | None = None,
        proxy: str | httpx.URL | httpx.Proxy | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(
            user_id,
            api_key,
            _adapter=ASYNC_LITE_ADAPTER,
            timeout=timeout,
            max_connections=max_connections,
            client=client,
            proxy=proxy,
            **kwargs,
        )


__all__ = [
    "Rule34Api",
    "File",
    "Rule34Post",
    "Rule34Comment",
    "Rule34Tag",
    "Rule34TagType",
    "Rule34Autocomplete",
    "PydanticCompatMixin",
    "ApiException",
    "RequestMoreThanAvailableException",
]
