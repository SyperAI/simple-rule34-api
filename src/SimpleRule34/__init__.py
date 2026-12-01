from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING, Any

from .exceptions import ApiException, RequestMoreThanAvailableException
from .types import Rule34TagType

if TYPE_CHECKING:
    from .aio import Rule34Api as AsyncRule34Api
    from .aio import Rule34Api as Rule34Api
    from .aio_lite import Rule34Api as AsyncLiteRule34Api
    from .standard import Rule34Api as StandardRule34Api
    from .standard_lite import Rule34Api as StandardLiteRule34Api

_LAZY_IMPORTS: dict[str, tuple[str, str]] = {
    "Rule34Api": (".aio", "Rule34Api"),
    "AsyncRule34Api": (".aio", "Rule34Api"),
    "StandardRule34Api": (".standard", "Rule34Api"),
    "StandardLiteRule34Api": (".standard_lite", "Rule34Api"),
    "AsyncLiteRule34Api": (".aio_lite", "Rule34Api"),
}


def __getattr__(name: str) -> Any:
    target = _LAZY_IMPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_name, attr_name = target
    value = getattr(import_module(module_name, __name__), attr_name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(__all__) | set(globals()))


__all__ = [
    "Rule34Api",
    "AsyncRule34Api",
    "StandardRule34Api",
    "StandardLiteRule34Api",
    "AsyncLiteRule34Api",
    "ApiException",
    "RequestMoreThanAvailableException",
    "Rule34TagType",
]
