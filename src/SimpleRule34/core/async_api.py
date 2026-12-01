from __future__ import annotations

from typing import Any, Self

import httpx

from . import (
    AUTOCOMPLETE_URL,
    BASE_URL,
    DEFAULT_TIMEOUT,
    build_tag_query,
    parse_count_xml,
    validate_list_args,
)
from .transport import AsyncTransport, ProxyType
from ..types import ModelAdapter


class _SubApi:
    def __init__(
        self,
        transport: AsyncTransport,
        adapter: ModelAdapter,
        base_params: dict[str, Any],
    ) -> None:
        self._transport = transport
        self._adapter = adapter
        self._base_params = base_params

    def _params(self, s: str, /, **extra: Any) -> dict[str, Any]:
        return {**self._base_params, "s": s, **extra}


class PostApi(_SubApi):
    async def get(self, id: int) -> Any | None:
        """Obtain a single post by its ID."""
        raw = await self._transport.get_bytes(
            BASE_URL, self._params("post", id=id, json=1)
        )
        return self._adapter.parse_post_bytes(raw, client=self._transport.client)

    async def get_count(self, tags: list[str] | None = None) -> int:
        """Get total post count matching the given tags (includes deleted posts)."""
        xml_data = await self._transport.get_text(
            BASE_URL,
            self._params("post", limit=0, json=0, tags=" ".join(tags or ())),
        )
        return parse_count_xml(xml_data)

    async def get_list(
        self,
        amount: int = 1000,
        page: int = 0,
        tags: list[str] | None = None,
        forbidden_tags: list[str] | None = None,
    ) -> list[Any]:
        """Obtain a list of posts matching tags while excluding forbidden tags."""
        validate_list_args(amount, page, max_amount=1000)
        tag_query, forbidden = build_tag_query(tags, forbidden_tags)
        raw = await self._transport.get_bytes(
            BASE_URL,
            self._params("post", limit=amount, pid=page, tags=tag_query, json=1),
        )
        return self._adapter.parse_posts_bytes(
            raw, forbidden=forbidden, client=self._transport.client
        )


class CommentsApi(_SubApi):
    async def get(self, post_id: int) -> list[Any]:
        """Obtain comments for a given post ID."""
        xml_data = await self._transport.get_text(
            BASE_URL, self._params("comment", post_id=post_id, json=0)
        )
        return self._adapter.parse_comments_xml(xml_data)


class TagsApi(_SubApi):
    async def get(self, id: int) -> Any | None:
        """Obtain tag metadata by its ID."""
        xml_data = await self._transport.get_text(
            BASE_URL, self._params("tag", id=id, json=0)
        )
        return self._adapter.parse_tag_xml(xml_data)

    async def get_list(self, amount: int = 100, page: int = 0) -> list[Any]:
        """Obtain a paginated list of tags."""
        validate_list_args(amount, page, max_amount=1000)
        xml_data = await self._transport.get_text(
            BASE_URL, self._params("tag", limit=amount, pid=page, json=0)
        )
        return self._adapter.parse_tags_xml(xml_data)


class AutocompleteApi(_SubApi):
    async def search(self, text: str) -> list[Any]:
        """Search tag autocomplete suggestions for the given text."""
        raw = await self._transport.get_bytes(AUTOCOMPLETE_URL, {"q": text})
        return self._adapter.parse_autocomplete_bytes(raw)


class AsyncRule34Api:
    """Asynchronous Rule34 API client sharing one transport and model adapter."""

    def __init__(
        self,
        user_id: int,
        api_key: str,
        *,
        _adapter: ModelAdapter,
        timeout: float = DEFAULT_TIMEOUT,
        max_connections: int = 15,
        client: httpx.AsyncClient | None = None,
        proxy: ProxyType | None = None,
        **kwargs: Any,
    ) -> None:
        base_params: dict[str, Any] = {
            "user_id": user_id,
            "api_key": api_key,
            "page": "dapi",
            "q": "index",
            **kwargs,
        }
        self._transport = AsyncTransport(
            timeout=timeout, max_connections=max_connections, client=client, proxy=proxy
        )
        self.post = PostApi(self._transport, _adapter, base_params)
        self.comments = CommentsApi(self._transport, _adapter, base_params)
        self.tags = TagsApi(self._transport, _adapter, base_params)
        self.autocomplete = AutocompleteApi(self._transport, _adapter, base_params)

    async def aclose(self) -> None:
        await self._transport.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()
