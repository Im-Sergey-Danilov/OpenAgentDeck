"""
Fetches a web page or document by URL and returns readable text, refusing private network addresses by default.
"""
import asyncio
import ipaddress
import socket
from urllib.parse import urlparse

import httpx

from app.services.documents.reader import document_reader


class PageFetcher:
    max_bytes = 5 * 1024 * 1024

    async def _is_private(self, host: str) -> bool:
        try:
            infos = await asyncio.get_running_loop().getaddrinfo(host, None, type=socket.SOCK_STREAM)
        except socket.gaierror:
            return False
        for info in infos:
            address = ipaddress.ip_address(info[4][0])
            if address.is_private or address.is_loopback or address.is_link_local or address.is_reserved:
                return True
        return False

    async def fetch(self, url: str, allow_private: bool) -> str:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return "Error: only http(s) URLs are supported"
        if not allow_private and await self._is_private(parsed.hostname):
            return "Error: this address is in a private network and is blocked"
        headers = {"User-Agent": "Mozilla/5.0 (compatible; AgenticUI/1.0)"}
        async with httpx.AsyncClient(timeout=30, follow_redirects=True, headers=headers) as client:
            async with client.stream("GET", url) as response:
                if response.status_code >= 400:
                    return f"Error: HTTP {response.status_code}"
                data = b""
                async for chunk in response.aiter_bytes():
                    data += chunk
                    if len(data) > self.max_bytes:
                        break
                content_type = response.headers.get("content-type", "")
        name = parsed.path.rsplit("/", 1)[-1] or "page"
        if "html" in content_type or "." not in name:
            name = "page.html" if "html" in content_type else name + ".txt"
        text = await document_reader.extract_text(name, data)
        return text[:40000]


page_fetcher = PageFetcher()
