from __future__ import annotations

import json
import re
import warnings
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import urlparse

from ..exceptions import ApiException

DEFAULT_HEADERS: dict[str, str] = {"User-Agent": "rule34-simple-api (Request)"}
BASE_URL = "https://api.rule34.xxx/index.php"
AUTOCOMPLETE_URL = "https://api.rule34.xxx/autocomplete.php"
DEFAULT_TIMEOUT = 30.0
DOWNLOAD_CHUNK_SIZE = 65536

FILE_TYPES: dict[str, str] = {
    "jpg": "photo",
    "jpeg": "photo",
    "png": "photo",
    "webp": "photo",
    "mp4": "video",
    "avi": "video",
    "mov": "video",
    "webm": "video",
    "gif": "animation",
}

_AUTOCOMPLETE_COUNT_RE = re.compile(r"\((\d+)\)\s*$")
_TRUE_STRINGS = frozenset({"true", "1", "yes"})
_FALSE_STRINGS = frozenset({"false", "0", "no"})


def get_file_type(url: str) -> str | None:
    """Infer media category from the URL path extension."""
    ext = PurePosixPath(urlparse(str(url)).path).suffix.lstrip(".").lower()
    return FILE_TYPES.get(ext)


def extract_filename(url: str) -> Path:
    """Extract a safe filename from a URL path."""
    name = PurePosixPath(urlparse(str(url)).path).name
    if not name or name in {".", ".."}:
        raise ValueError("Cannot determine filename from URL")
    return Path(name)


def resolve_download_path(
    url: str,
    path: Path | str,
    file_name: Path | str | None,
) -> Path:
    """Resolve the destination path for a downloaded file without creating directories."""
    base_path = Path(path)
    original = extract_filename(url)
    target_name = original if file_name is None else Path(file_name)
    if target_name.suffix != original.suffix:
        warnings.warn(
            "Provided file name suffix does not match original file name suffix. File can be corrupted.",
            stacklevel=3,
        )
    return base_path / target_name


def build_tag_query(
    tags: list[str] | None,
    forbidden_tags: list[str] | None = None,
) -> tuple[str, frozenset[str]]:
    """Build an API tag query string and normalized forbidden tag set."""
    clean_forbidden = [t.lstrip("-") for t in (forbidden_tags or ())]
    parts = [*(tags or ()), *(f"-{t}" for t in clean_forbidden)]
    return " ".join(parts), frozenset(clean_forbidden)


def validate_list_args(amount: int, page: int, max_amount: int = 1000) -> None:
    """Validate pagination bounds for list endpoints."""
    if amount < 1 or amount > max_amount:
        raise ValueError(f"amount must be between 1 and {max_amount}, got {amount}")
    if page < 0:
        raise ValueError(f"page must be >= 0, got {page}")


def parse_bool(value: Any) -> bool | None:
    """Coerce bool, int, or common truthy/falsy string representations."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().lower()
        if not normalized:
            return None
        if normalized in _TRUE_STRINGS:
            return True
        if normalized in _FALSE_STRINGS:
            return False
    raise ValueError(f"Cannot parse boolean value: {value!r}")


def parse_json_safe(raw: bytes | str | None) -> Any:
    """Decode JSON payload, returning None when empty and raising ApiException on invalid JSON."""
    if raw is None or not raw.strip():
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        msg = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else raw
        raise ApiException(msg) from exc


def parse_count_xml(xml_data: str | None) -> int:
    """Extract the root `count` attribute from an XML response."""
    if not xml_data or not xml_data.strip():
        return 0
    return int(ET.fromstring(xml_data).get("count", 0))


def parse_xml_elements(xml_data: str | None, tag_name: str) -> list[dict[str, str]]:
    """Return attribute dicts for all matching XML child elements."""
    if not xml_data or not xml_data.strip():
        return []
    return [dict(el.attrib) for el in ET.fromstring(xml_data).findall(tag_name)]


def parse_xml_first(xml_data: str | None, tag_name: str) -> dict[str, str] | None:
    """Return the attribute dict of the first matching XML child element, or None."""
    if not xml_data or not xml_data.strip():
        return None
    el = ET.fromstring(xml_data).find(tag_name)
    return dict(el.attrib) if el is not None else None


def parse_autocomplete_count(label: str) -> int:
    """Extract the trailing integer count from an autocomplete label."""
    match = _AUTOCOMPLETE_COUNT_RE.search(label)
    return int(match.group(1)) if match else 0
