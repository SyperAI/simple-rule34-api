# simple_rule34

Simple sync and async API wrapper for `rule34.xxx`.

## Installation

Lite variants (uses `httpx` + stdlib `dataclasses`, no Pydantic):

```bash
pip install simple_rule34
```

With Pydantic model support:

```bash
pip install "simple_rule34[pydantic]"
```

## Variants

| Variant | Mode & Models | Import | Root Alias |
| --- | --- | --- | --- |
| Standard | Sync + Pydantic | `from SimpleRule34.standard import Rule34Api` | `from SimpleRule34 import StandardRule34Api` |
| Standard Lite | Sync + dataclasses | `from SimpleRule34.standard_lite import Rule34Api` | `from SimpleRule34 import StandardLiteRule34Api` |
| Async | Async + Pydantic | `from SimpleRule34.aio import Rule34Api` | `from SimpleRule34 import Rule34Api` *(backwards-compatible)* / `AsyncRule34Api` |
| Async Lite | Async + dataclasses | `from SimpleRule34.aio_lite import Rule34Api` | `from SimpleRule34 import AsyncLiteRule34Api` |

## Usage

Use `with` for sync clients and `async with` for async clients so the underlying `httpx` client is closed cleanly.

### Sync (`standard` / `standard_lite`)

```python
from SimpleRule34.standard_lite import Rule34Api

with Rule34Api(user_id=123456, api_key="your_api_key") as api:
    posts = api.post.get_list(tags=["genshin_impact"], amount=10)
    if posts and posts[0].file:
        posts[0].file.download()
```

### Async (`aio` / `aio_lite`)

```python
import asyncio
from SimpleRule34.aio_lite import Rule34Api

async def main() -> None:
    async with Rule34Api(user_id=123456, api_key="your_api_key") as api:
        posts = await api.post.get_list(tags=["genshin_impact"], amount=10)
        if posts and posts[0].file:
            await posts[0].file.download()

asyncio.run(main())
```

### Proxy

Pass `proxy` (supporting `http://`, `https://`, `socks4://`, `socks4a://`, `socks5://`, `socks5h://`, `httpx.URL`, or `httpx.Proxy`) to any `Rule34Api` variant or `file.download()`:

```python
from SimpleRule34.standard_lite import Rule34Api

with Rule34Api(user_id=123456, api_key="your_api_key", proxy="socks5://127.0.0.1:1080") as api:
    posts = api.post.get_list(tags=["genshin_impact"], amount=5)
    # Inherits the API client's proxy:
    posts[0].file.download()
    # Or override per download (also works on standalone File instances):
    posts[0].file.download(proxy="http://127.0.0.1:8080")
```

Supported schemes: `http://`, `https://`, `socks4://`, `socks4a://`, `socks5://`, `socks5h://` (with optional `user:pass@` credentials).

## Lite Model Migration Note

Lite dataclass models (`standard_lite` and `aio_lite`) provide a lightweight `to_dict()` method (use `json.dumps(obj.to_dict())` for JSON). They also temporarily provide deprecated `model_dump`, `model_dump_json`, and `model_validate` methods that emit `DeprecationWarning` for migration compatibility with Pydantic models.
