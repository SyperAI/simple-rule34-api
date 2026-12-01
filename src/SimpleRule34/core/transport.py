from __future__ import annotations

import asyncio
import contextlib
from pathlib import Path
from typing import Any, Self

import httpx
import httpx_socks

from . import (
    DEFAULT_HEADERS,
    DEFAULT_TIMEOUT,
    DOWNLOAD_CHUNK_SIZE,
    resolve_download_path,
)
from ..exceptions import ApiException

ProxyType = str | httpx.URL | httpx.Proxy

_HTTP_PROXY_SCHEMES = frozenset({"http", "https"})
_SOCKS_PROXY_SCHEMES = frozenset({"socks4", "socks4a", "socks5", "socks5h"})
_SUPPORTED_PROXY_SCHEMES = _HTTP_PROXY_SCHEMES | _SOCKS_PROXY_SCHEMES
_SUPPORTED_SCHEMES_MSG = ", ".join(sorted(_SUPPORTED_PROXY_SCHEMES))


def _validate_proxy(proxy: ProxyType) -> tuple[str, httpx.URL | httpx.Proxy]:
    if isinstance(proxy, httpx.Proxy):
        url = proxy.url
        scheme = url.scheme.lower()
        if scheme not in _SUPPORTED_PROXY_SCHEMES or not url.host:
            raise ValueError(
                f"Invalid proxy {proxy!r}: expected a URL with host and supported scheme ({_SUPPORTED_SCHEMES_MSG})"
            )
        if scheme in _HTTP_PROXY_SCHEMES:
            return scheme, proxy
        if proxy.auth is not None:
            url = url.copy_with(username=proxy.auth[0], password=proxy.auth[1])
        return scheme, url

    try:
        url = httpx.URL(proxy)
    except httpx.InvalidURL as exc:
        raise ValueError(
            f"Invalid proxy {proxy!r}: expected a URL with host and supported scheme ({_SUPPORTED_SCHEMES_MSG})"
        ) from exc

    scheme = url.scheme.lower()
    if scheme not in _SUPPORTED_PROXY_SCHEMES or not url.host:
        raise ValueError(
            f"Invalid proxy {proxy!r}: expected a URL with host and supported scheme ({_SUPPORTED_SCHEMES_MSG})"
        )
    return scheme, url


def _proxy_kwargs(
    proxy: ProxyType | None,
    *,
    is_async: bool,
    limits: httpx.Limits | None = None,
) -> dict[str, Any]:
    if proxy is None:
        return {}
    scheme, resolved = _validate_proxy(proxy)
    if scheme in _HTTP_PROXY_SCHEMES:
        return {"proxy": resolved}
    transport_cls = (
        httpx_socks.AsyncProxyTransport if is_async else httpx_socks.SyncProxyTransport
    )
    kwargs: dict[str, Any] = {"limits": limits} if limits is not None else {}
    return {"transport": transport_cls.from_url(str(resolved), **kwargs)}


def _client_kwargs(
    timeout: float,
    max_connections: int,
    *,
    proxy: ProxyType | None = None,
    is_async: bool = False,
) -> dict[str, Any]:
    limits = httpx.Limits(
        max_connections=max_connections,
        max_keepalive_connections=max_connections,
    )
    return {
        "headers": DEFAULT_HEADERS,
        "timeout": timeout,
        "limits": limits,
        "follow_redirects": True,
        **_proxy_kwargs(proxy, is_async=is_async, limits=limits),
    }


def _check_response(response: httpx.Response) -> httpx.Response | None:
    if response.status_code == 404:
        return None
    if not response.is_success:
        raise ApiException(response.text)
    return response


def _download_error(response: httpx.Response) -> ApiException:
    return ApiException(
        f"Api returned status code {response.status_code} with message {response.text}"
    )


class SyncTransport:
    """Synchronous HTTP transport wrapping an httpx.Client."""

    def __init__(
        self,
        timeout: float = DEFAULT_TIMEOUT,
        max_connections: int = 15,
        client: httpx.Client | None = None,
        *,
        proxy: ProxyType | None = None,
    ) -> None:
        if client is not None and proxy is not None:
            raise ValueError("Cannot specify both 'client' and 'proxy'")
        self._owns_client = client is None
        self._client = (
            client
            if client is not None
            else httpx.Client(
                **_client_kwargs(timeout, max_connections, proxy=proxy, is_async=False)
            )
        )

    @property
    def client(self) -> httpx.Client:
        return self._client

    def _get(self, url: str, params: dict[str, Any] | None = None) -> httpx.Response | None:
        return _check_response(self.client.get(url, params=params))

    def get_bytes(self, url: str, params: dict[str, Any] | None = None) -> bytes | None:
        response = self._get(url, params=params)
        return response.content if response is not None else None

    def get_text(self, url: str, params: dict[str, Any] | None = None) -> str | None:
        response = self._get(url, params=params)
        return response.text if response is not None else None

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


class AsyncTransport:
    """Asynchronous HTTP transport with lazy httpx.AsyncClient initialization."""

    def __init__(
        self,
        timeout: float = DEFAULT_TIMEOUT,
        max_connections: int = 15,
        client: httpx.AsyncClient | None = None,
        *,
        proxy: ProxyType | None = None,
    ) -> None:
        if client is not None and proxy is not None:
            raise ValueError("Cannot specify both 'client' and 'proxy'")
        if proxy is not None:
            _validate_proxy(proxy)
        self._timeout = timeout
        self._max_connections = max_connections
        self._proxy = proxy
        self._client: httpx.AsyncClient | None = client
        self._owns_client = client is None

    @property
    def client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                **_client_kwargs(
                    self._timeout,
                    self._max_connections,
                    proxy=self._proxy,
                    is_async=True,
                )
            )
        return self._client

    async def _get(
        self, url: str, params: dict[str, Any] | None = None
    ) -> httpx.Response | None:
        return _check_response(await self.client.get(url, params=params))

    async def get_bytes(
        self, url: str, params: dict[str, Any] | None = None
    ) -> bytes | None:
        response = await self._get(url, params=params)
        return response.content if response is not None else None

    async def get_text(
        self, url: str, params: dict[str, Any] | None = None
    ) -> str | None:
        response = await self._get(url, params=params)
        return response.text if response is not None else None

    async def aclose(self) -> None:
        if self._owns_client and self._client is not None:
            await self._client.aclose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()


def download_sync(
    url: str,
    path: Path | str = "./rule34_downloads",
    file_name: Path | str | None = None,
    client: httpx.Client | None = None,
    *,
    proxy: ProxyType | None = None,
) -> Path | None:
    """Download a file synchronously via streaming."""
    if client is not None and proxy is not None:
        raise ValueError("Cannot specify both 'client' and 'proxy'")
    url_str = str(url)
    client_ctx = (
        contextlib.nullcontext(client)
        if client is not None
        else httpx.Client(
            headers=DEFAULT_HEADERS,
            timeout=DEFAULT_TIMEOUT,
            follow_redirects=True,
            **_proxy_kwargs(proxy, is_async=False),
        )
    )
    with client_ctx as active_client:
        with active_client.stream("GET", url_str) as response:
            if response.status_code == 404:
                return None
            if response.status_code != 200:
                response.read()
                raise _download_error(response)

            save_path = resolve_download_path(url_str, path, file_name)
            save_path.parent.mkdir(parents=True, exist_ok=True)
            with save_path.open("wb") as f:
                for chunk in response.iter_bytes(DOWNLOAD_CHUNK_SIZE):
                    f.write(chunk)
            return save_path


async def download_async(
    url: str,
    path: Path | str = "./rule34_downloads",
    file_name: Path | str | None = None,
    client: httpx.AsyncClient | None = None,
    *,
    proxy: ProxyType | None = None,
) -> Path | None:
    """Download a file asynchronously via streaming."""
    if client is not None and proxy is not None:
        raise ValueError("Cannot specify both 'client' and 'proxy'")
    url_str = str(url)
    client_ctx = (
        contextlib.nullcontext(client)
        if client is not None
        else httpx.AsyncClient(
            headers=DEFAULT_HEADERS,
            timeout=DEFAULT_TIMEOUT,
            follow_redirects=True,
            **_proxy_kwargs(proxy, is_async=True),
        )
    )
    async with client_ctx as active_client:
        async with active_client.stream("GET", url_str) as response:
            if response.status_code == 404:
                return None
            if response.status_code != 200:
                await response.aread()
                raise _download_error(response)

            save_path = resolve_download_path(url_str, path, file_name)
            save_path.parent.mkdir(parents=True, exist_ok=True)
            with save_path.open("wb") as f:
                async for chunk in response.aiter_bytes(DOWNLOAD_CHUNK_SIZE):
                    await asyncio.to_thread(f.write, chunk)
            return save_path
