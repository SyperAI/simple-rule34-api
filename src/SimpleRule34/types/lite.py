from __future__ import annotations

import json
import warnings
from collections.abc import Mapping
from dataclasses import dataclass, field, fields, is_dataclass
from enum import Enum
from pathlib import Path
from typing import Any, ClassVar, Self

from . import Rule34TagType
from ..core import (
    get_file_type,
    parse_autocomplete_count,
    parse_bool,
    parse_json_safe,
    parse_xml_elements,
    parse_xml_first,
)
from ..exceptions import ApiException


class PydanticCompatMixin:
    """Deprecated Pydantic-like serialization/validation compatibility for lite models."""

    _FIELD_ALIASES: ClassVar[dict[str, str]] = {}

    @staticmethod
    def _serialize(
        obj: Any,
        *,
        mode: str = "python",
        by_alias: bool = False,
        exclude_none: bool = False,
    ) -> Any:
        if is_dataclass(obj) and not isinstance(obj, type):
            aliases: dict[str, str] = getattr(type(obj), "_FIELD_ALIASES", {})
            result: dict[str, Any] = {}
            for f in fields(obj):
                if f.name.startswith("_"):
                    continue
                val = getattr(obj, f.name)
                if exclude_none and val is None:
                    continue
                key = aliases.get(f.name, f.name) if by_alias else f.name
                result[key] = PydanticCompatMixin._serialize(
                    val, mode=mode, by_alias=by_alias, exclude_none=exclude_none
                )
            return result
        if isinstance(obj, Enum):
            return obj.value if mode == "json" else obj
        if isinstance(obj, (list, tuple)):
            return [
                PydanticCompatMixin._serialize(
                    item, mode=mode, by_alias=by_alias, exclude_none=exclude_none
                )
                for item in obj
            ]
        if isinstance(obj, dict):
            return {
                k: PydanticCompatMixin._serialize(
                    v, mode=mode, by_alias=by_alias, exclude_none=exclude_none
                )
                for k, v in obj.items()
                if not (exclude_none and v is None)
            }
        return obj

    def model_dump(
        self,
        *,
        mode: str = "python",
        by_alias: bool = False,
        exclude_none: bool = False,
        **kwargs: Any,
    ) -> dict[str, Any]:
        warnings.warn(
            "model_dump() is deprecated on lite models; use to_dict() instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        return self._serialize(self, mode=mode, by_alias=by_alias, exclude_none=exclude_none)

    def model_dump_json(
        self,
        *,
        by_alias: bool = False,
        exclude_none: bool = False,
        indent: int | None = None,
        **kwargs: Any,
    ) -> str:
        warnings.warn(
            "model_dump_json() is deprecated on lite models; use json.dumps(obj.to_dict()) instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        data = self._serialize(self, mode="json", by_alias=by_alias, exclude_none=exclude_none)
        return json.dumps(data, indent=indent)

    @classmethod
    def model_validate(cls, obj: Any, **kwargs: Any) -> Self:
        warnings.warn(
            "model_validate() is deprecated on lite models; use from_raw() instead.",
            DeprecationWarning,
            stacklevel=2,
        )
        if isinstance(obj, cls):
            return obj
        return cls.from_raw(obj)  # type: ignore[attr-defined]


def _opt_str(value: Any) -> str | None:
    return None if value is None else str(value)


def _opt_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


def _pick(data: Mapping[str, Any], alias: str, name: str) -> Any:
    if alias in data and data[alias] is not None:
        return data[alias]
    return data.get(name)


def _parse_tags(value: Any) -> list[str] | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value.split()
    return list(value)


def _parse_file_field(
    value: Any,
    file_cls: type[LiteFile],
    client: Any,
) -> LiteFile | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, LiteFile):
        if type(value) is file_cls and (client is None or value._client is client):
            return value
        return file_cls(
            url=value.url,
            type=value.type,
            _client=client if client is not None else value._client,
        )
    if isinstance(value, Mapping):
        url = value.get("url")
        if url is None or (isinstance(url, str) and not url.strip()):
            return None
        return file_cls(url=str(url), type=value.get("type"), _client=client)
    return file_cls(url=str(value), _client=client)


@dataclass(slots=True)
class LiteFile(PydanticCompatMixin):
    url: str
    type: str | None = None
    _client: Any = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.type is None:
            self.type = get_file_type(self.url)

    def to_dict(self) -> dict[str, Any]:
        return {"url": self.url, "type": self.type}

    @classmethod
    def from_raw(cls, data: Mapping[str, Any] | str) -> Self:
        if isinstance(data, str):
            return cls(url=data)
        return cls(url=str(data["url"]), type=data.get("type"))


@dataclass(slots=True)
class SyncLiteFile(LiteFile):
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
        return download_sync(self.url, path=path, file_name=file_name, client=active_client, proxy=proxy)


@dataclass(slots=True)
class AsyncLiteFile(LiteFile):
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
        return await download_async(self.url, path=path, file_name=file_name, client=active_client, proxy=proxy)


@dataclass(slots=True)
class LitePost(PydanticCompatMixin):
    _FIELD_ALIASES: ClassVar[dict[str, str]] = {
        "preview_file": "preview_url",
        "sample_file": "sample_url",
        "file": "file_url",
    }

    id: int
    owner: str | None = None
    status: str | None = None
    rating: str | None = None
    score: int | None = None
    preview_file: LiteFile | None = None
    sample_file: LiteFile | None = None
    file: LiteFile | None = None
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

    @classmethod
    def from_raw(
        cls,
        data: Mapping[str, Any],
        *,
        file_cls: type[LiteFile] = SyncLiteFile,
        client: Any = None,
    ) -> Self:
        return cls(
            id=int(data["id"]),
            owner=_opt_str(data.get("owner")),
            status=_opt_str(data.get("status")),
            rating=_opt_str(data.get("rating")),
            score=_opt_int(data.get("score")),
            preview_file=_parse_file_field(_pick(data, "preview_url", "preview_file"), file_cls, client),
            sample_file=_parse_file_field(_pick(data, "sample_url", "sample_file"), file_cls, client),
            file=_parse_file_field(_pick(data, "file_url", "file"), file_cls, client),
            source=_opt_str(data.get("source")),
            width=_opt_int(data.get("width")),
            height=_opt_int(data.get("height")),
            hash=_opt_str(data.get("hash")),
            image=_opt_str(data.get("image")),
            directory=_opt_int(data.get("directory")),
            change=_opt_int(data.get("change")),
            parent_id=_opt_int(data.get("parent_id")),
            has_notes=parse_bool(data.get("has_notes")),
            comment_count=_opt_int(data.get("comment_count")),
            sample=parse_bool(data.get("sample")),
            sample_height=_opt_int(data.get("sample_height")),
            sample_width=_opt_int(data.get("sample_width")),
            tags=_parse_tags(data.get("tags")),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "owner": self.owner,
            "status": self.status,
            "rating": self.rating,
            "score": self.score,
            "preview_file": self.preview_file.to_dict() if self.preview_file is not None else None,
            "sample_file": self.sample_file.to_dict() if self.sample_file is not None else None,
            "file": self.file.to_dict() if self.file is not None else None,
            "source": self.source,
            "width": self.width,
            "height": self.height,
            "hash": self.hash,
            "image": self.image,
            "directory": self.directory,
            "change": self.change,
            "parent_id": self.parent_id,
            "has_notes": self.has_notes,
            "comment_count": self.comment_count,
            "sample": self.sample,
            "sample_height": self.sample_height,
            "sample_width": self.sample_width,
            "tags": list(self.tags) if self.tags is not None else None,
        }


@dataclass(slots=True)
class LiteComment(PydanticCompatMixin):
    _FIELD_ALIASES: ClassVar[dict[str, str]] = {"message": "body"}

    id: int
    post_id: int
    message: str
    creator: str
    creator_id: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "post_id": self.post_id,
            "message": self.message,
            "creator": self.creator,
            "creator_id": self.creator_id,
        }

    @classmethod
    def from_raw(cls, data: Mapping[str, Any]) -> Self:
        message = data["body"] if "body" in data else data["message"]
        return cls(
            id=int(data["id"]),
            post_id=int(data["post_id"]),
            message=str(message),
            creator=str(data["creator"]),
            creator_id=int(data["creator_id"]),
        )


@dataclass(slots=True)
class LiteTag(PydanticCompatMixin):
    id: int
    type: Rule34TagType
    name: str
    count: int = 0
    ambiguous: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type.value,
            "name": self.name,
            "count": self.count,
            "ambiguous": self.ambiguous,
        }

    @classmethod
    def from_raw(cls, data: Mapping[str, Any]) -> Self:
        raw_type = data["type"]
        tag_type = raw_type if isinstance(raw_type, Rule34TagType) else Rule34TagType(str(raw_type))
        count = _opt_int(data.get("count", 0))
        ambiguous = parse_bool(data.get("ambiguous"))
        return cls(
            id=int(data["id"]),
            type=tag_type,
            name=str(data["name"]),
            count=0 if count is None else count,
            ambiguous=False if ambiguous is None else ambiguous,
        )


@dataclass(slots=True)
class LiteAutocomplete(PydanticCompatMixin):
    label: str
    value: str

    @property
    def count(self) -> int:
        return parse_autocomplete_count(self.label)

    def to_dict(self) -> dict[str, Any]:
        return {"label": self.label, "value": self.value}

    @classmethod
    def from_raw(cls, data: Mapping[str, Any]) -> Self:
        return cls(label=str(data["label"]), value=str(data["value"]))


class _LiteModelAdapter:
    def __init__(self, file_cls: type[LiteFile]) -> None:
        self._file_cls = file_cls

    def parse_post_bytes(self, raw: bytes | None, client: Any = None) -> LitePost | None:
        data = parse_json_safe(raw)
        if not data:
            return None
        if not isinstance(data, list):
            raise ApiException(str(data))
        return LitePost.from_raw(data[0], file_cls=self._file_cls, client=client)

    def parse_posts_bytes(
        self,
        raw: bytes | None,
        forbidden: frozenset[str] = frozenset(),
        client: Any = None,
    ) -> list[LitePost]:
        data = parse_json_safe(raw)
        if data is None:
            return []
        if not isinstance(data, list):
            raise ApiException(str(data))
        if not forbidden:
            return [
                LitePost.from_raw(item, file_cls=self._file_cls, client=client)
                for item in data
            ]
        posts: list[LitePost] = []
        for item in data:
            tags = item.get("tags")
            tag_tokens = tags.split() if isinstance(tags, str) else (tags or ())
            if forbidden.isdisjoint(tag_tokens):
                posts.append(LitePost.from_raw(item, file_cls=self._file_cls, client=client))
        return posts

    def parse_comments_xml(self, xml_data: str | None) -> list[LiteComment]:
        return [LiteComment.from_raw(attrib) for attrib in parse_xml_elements(xml_data, "comment")]

    def parse_tag_xml(self, xml_data: str | None) -> LiteTag | None:
        attrib = parse_xml_first(xml_data, "tag")
        return LiteTag.from_raw(attrib) if attrib is not None else None

    def parse_tags_xml(self, xml_data: str | None) -> list[LiteTag]:
        return [LiteTag.from_raw(attrib) for attrib in parse_xml_elements(xml_data, "tag")]

    def parse_autocomplete_bytes(self, raw: bytes | None) -> list[LiteAutocomplete]:
        data = parse_json_safe(raw)
        if not data:
            return []
        if not isinstance(data, list):
            raise ApiException(str(data))
        return [LiteAutocomplete.from_raw(item) for item in data]


SYNC_LITE_ADAPTER = _LiteModelAdapter(SyncLiteFile)
ASYNC_LITE_ADAPTER = _LiteModelAdapter(AsyncLiteFile)
