from __future__ import annotations

from enum import Enum
from importlib import import_module
from typing import TYPE_CHECKING, Any, Protocol

from ..exceptions import ApiException, RequestMoreThanAvailableException

if TYPE_CHECKING:
    from ..aio import (
        File,
        Rule34Autocomplete,
        Rule34Comment,
        Rule34Post,
        Rule34Tag,
    )


class Rule34TagType(Enum):
    GENERAL = "0"
    ARTIST = "1"
    UNKNOWN = "2"
    COPYRIGHT = "3"
    CHARACTER = "4"
    META = "5"


class ModelAdapter(Protocol):
    def parse_post_bytes(self, raw: bytes | None, client: Any = None) -> Any | None: ...

    def parse_posts_bytes(
        self,
        raw: bytes | None,
        forbidden: frozenset[str] = frozenset(),
        client: Any = None,
    ) -> list[Any]: ...

    def parse_comments_xml(self, xml_data: str | None) -> list[Any]: ...

    def parse_tag_xml(self, xml_data: str | None) -> Any | None: ...

    def parse_tags_xml(self, xml_data: str | None) -> list[Any]: ...

    def parse_autocomplete_bytes(self, raw: bytes | None) -> list[Any]: ...


_LAZY_EXPORTS = frozenset(
    {"File", "Rule34Post", "Rule34Comment", "Rule34Tag", "Rule34Autocomplete"}
)


def __getattr__(name: str) -> Any:
    if name not in _LAZY_EXPORTS:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module("..aio", __name__), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(__all__) | set(globals()))


__all__ = [
    "Rule34TagType",
    "ModelAdapter",
    "File",
    "Rule34Post",
    "Rule34Comment",
    "Rule34Tag",
    "Rule34Autocomplete",
    "ApiException",
    "RequestMoreThanAvailableException",
]
