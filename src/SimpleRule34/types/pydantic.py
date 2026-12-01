from __future__ import annotations

from pathlib import Path
from typing import Any

try:
    from pydantic import (
        BaseModel,
        ConfigDict,
        Field,
        HttpUrl,
        PrivateAttr,
        TypeAdapter,
        ValidationError,
        field_validator,
        model_validator,
    )
except ImportError as exc:
    raise ImportError(
        "pydantic is required for this variant. Install with: pip install simple_rule34[pydantic]"
    ) from exc

from . import Rule34TagType
from ..core import (
    get_file_type,
    parse_autocomplete_count,
    parse_xml_elements,
    parse_xml_first,
)
from ..exceptions import ApiException


class BaseFile(BaseModel):
    url: HttpUrl
    type: str | None = None
    _client: Any = PrivateAttr(default=None)

    @model_validator(mode="after")
    def _set_file_type(self) -> BaseFile:
        if self.type is None:
            self.type = get_file_type(str(self.url))
        return self


class SyncFile(BaseFile):
    def download(
        self,
        path: Path | str = "./rule34_downloads",
        file_name: Path | str | None = None,
        client: Any = None,
        proxy: Any = None,
    ) -> Path | None:
        from ..core.transport import download_sync

        if client is not None and proxy is not None:
            raise ValueError("Cannot specify both 'client' and 'proxy'")
        active_client = None if proxy is not None else (client if client is not None else self._client)
        return download_sync(str(self.url), path=path, file_name=file_name, client=active_client, proxy=proxy)


class AsyncFile(BaseFile):
    async def download(
        self,
        path: Path | str = "./rule34_downloads",
        file_name: Path | str | None = None,
        client: Any = None,
        proxy: Any = None,
    ) -> Path | None:
        from ..core.transport import download_async

        if client is not None and proxy is not None:
            raise ValueError("Cannot specify both 'client' and 'proxy'")
        active_client = None if proxy is not None else (client if client is not None else self._client)
        return await download_async(str(self.url), path=path, file_name=file_name, client=active_client, proxy=proxy)


def _coerce_file(value: Any, file_cls: type[BaseFile]) -> Any:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, (str, HttpUrl)):
        return file_cls(url=value)
    return value


class _Rule34PostBase(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int
    owner: str | None = None
    status: str | None = None
    rating: str | None = None
    score: int | None = None
    source: str | None = None
    width: int | None = None
    height: int | None = None
    hash: str | None = None
    image: str | None = None
    directory: int | None = None
    change: int | None = None
    parent_id: int | None = None
    has_notes: bool | None = None
    comment_count: int | None = None
    sample: bool | None = None
    sample_height: int | None = None
    sample_width: int | None = None
    tags: list[str] | None = None

    @field_validator("tags", mode="before")
    @classmethod
    def _split_tags(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.split()
        return value


class SyncRule34Post(_Rule34PostBase):
    preview_file: SyncFile | None = Field(default=None, validation_alias="preview_url")
    sample_file: SyncFile | None = Field(default=None, validation_alias="sample_url")
    file: SyncFile | None = Field(default=None, validation_alias="file_url")

    @field_validator("preview_file", "sample_file", "file", mode="before")
    @classmethod
    def _wrap_file(cls, value: Any) -> Any:
        return _coerce_file(value, SyncFile)


class AsyncRule34Post(_Rule34PostBase):
    preview_file: AsyncFile | None = Field(default=None, validation_alias="preview_url")
    sample_file: AsyncFile | None = Field(default=None, validation_alias="sample_url")
    file: AsyncFile | None = Field(default=None, validation_alias="file_url")

    @field_validator("preview_file", "sample_file", "file", mode="before")
    @classmethod
    def _wrap_file(cls, value: Any) -> Any:
        return _coerce_file(value, AsyncFile)


class Rule34Comment(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: int
    post_id: int
    message: str = Field(alias="body")
    creator: str
    creator_id: int


class Rule34Tag(BaseModel):
    id: int
    type: Rule34TagType
    name: str
    count: int = 0
    ambiguous: bool = False


class Rule34Autocomplete(BaseModel):
    label: str
    value: str

    @property
    def count(self) -> int:
        return parse_autocomplete_count(self.label)


_SYNC_POSTS_ADAPTER: TypeAdapter[list[SyncRule34Post]] = TypeAdapter(list[SyncRule34Post])
_ASYNC_POSTS_ADAPTER: TypeAdapter[list[AsyncRule34Post]] = TypeAdapter(list[AsyncRule34Post])
_AUTOCOMPLETE_ADAPTER: TypeAdapter[list[Rule34Autocomplete]] = TypeAdapter(list[Rule34Autocomplete])


def _validate_json_list(adapter: TypeAdapter[list[Any]], raw: bytes | str) -> list[Any]:
    try:
        return adapter.validate_json(raw)
    except ValidationError as exc:
        errors = exc.errors()
        if errors and errors[0].get("type") in {"json_invalid", "list_type"}:
            msg = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else raw
            raise ApiException(msg) from exc
        raise


def _bind_post_client(post: _Rule34PostBase, client: Any) -> None:
    for attr in ("preview_file", "sample_file", "file"):
        file_obj = getattr(post, attr)
        if file_obj is not None:
            file_obj._client = client


class _PydanticModelAdapter:
    def __init__(self, posts_adapter: TypeAdapter[list[Any]]) -> None:
        self._posts_adapter = posts_adapter

    def parse_post_bytes(self, raw: bytes | None, client: Any = None) -> Any | None:
        if raw is None or not raw.strip():
            return None
        posts = _validate_json_list(self._posts_adapter, raw)
        if not posts:
            return None
        post = posts[0]
        if client is not None:
            _bind_post_client(post, client)
        return post

    def parse_posts_bytes(
        self,
        raw: bytes | None,
        forbidden: frozenset[str] = frozenset(),
        client: Any = None,
    ) -> list[Any]:
        if raw is None or not raw.strip():
            return []
        posts = _validate_json_list(self._posts_adapter, raw)
        if forbidden:
            posts = [p for p in posts if not p.tags or forbidden.isdisjoint(p.tags)]
        if client is not None:
            for post in posts:
                _bind_post_client(post, client)
        return posts

    def parse_comments_xml(self, xml_data: str | None) -> list[Rule34Comment]:
        return [Rule34Comment(**attrib) for attrib in parse_xml_elements(xml_data, "comment")]

    def parse_tag_xml(self, xml_data: str | None) -> Rule34Tag | None:
        attrib = parse_xml_first(xml_data, "tag")
        return Rule34Tag(**attrib) if attrib is not None else None

    def parse_tags_xml(self, xml_data: str | None) -> list[Rule34Tag]:
        return [Rule34Tag(**attrib) for attrib in parse_xml_elements(xml_data, "tag")]

    def parse_autocomplete_bytes(self, raw: bytes | None) -> list[Rule34Autocomplete]:
        if raw is None or not raw.strip():
            return []
        return _validate_json_list(_AUTOCOMPLETE_ADAPTER, raw)


SYNC_PYDANTIC_ADAPTER = _PydanticModelAdapter(_SYNC_POSTS_ADAPTER)
ASYNC_PYDANTIC_ADAPTER = _PydanticModelAdapter(_ASYNC_POSTS_ADAPTER)
