"""
Web search providers selectable by admins (DuckDuckGo, SearXNG, Brave, Tavily) behind one interface.
"""
from abc import ABC, abstractmethod
import re
from dataclasses import dataclass
from html import unescape
from urllib.parse import parse_qs, unquote, urlparse

import httpx


@dataclass
class SearchHit:
    title: str
    url: str
    snippet: str


class SearchProvider(ABC):
    key: str

    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    @abstractmethod
    async def search(self, query: str, count: int) -> list[SearchHit]: ...


class SearxngProvider(SearchProvider):
    key = "searxng"

    async def search(self, query: str, count: int) -> list[SearchHit]:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(f"{self.base_url}/search", params={"q": query, "format": "json"})
            response.raise_for_status()
        results = response.json().get("results", [])[:count]
        return [SearchHit(r.get("title", ""), r.get("url", ""), r.get("content", "")) for r in results]


class BraveProvider(SearchProvider):
    key = "brave"

    async def search(self, query: str, count: int) -> list[SearchHit]:
        headers = {"X-Subscription-Token": self.api_key, "Accept": "application/json"}
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get("https://api.search.brave.com/res/v1/web/search",
                                        params={"q": query, "count": count}, headers=headers)
            response.raise_for_status()
        results = response.json().get("web", {}).get("results", [])
        return [SearchHit(r.get("title", ""), r.get("url", ""), r.get("description", "")) for r in results]


class TavilyProvider(SearchProvider):
    key = "tavily"

    async def search(self, query: str, count: int) -> list[SearchHit]:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post("https://api.tavily.com/search",
                                         json={"api_key": self.api_key, "query": query, "max_results": count})
            response.raise_for_status()
        return [SearchHit(r.get("title", ""), r.get("url", ""), r.get("content", ""))
                for r in response.json().get("results", [])]


class DuckDuckGoProvider(SearchProvider):
    key = "duckduckgo"
    endpoint = "https://html.duckduckgo.com/html/"
    result = re.compile(r'<a[^>]+class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>.*?'
                        r'(?:<a[^>]+class="result__snippet"[^>]*>(.*?)</a>)?', re.S)

    @staticmethod
    def _clean(html: str) -> str:
        return unescape(re.sub(r"<[^>]+>", "", html or "")).strip()

    @staticmethod
    def _target(href: str) -> str:
        if "uddg=" in href:
            return unquote(parse_qs(urlparse(href if href.startswith("http") else "https:" + href).query)["uddg"][0])
        return href

    async def search(self, query: str, count: int) -> list[SearchHit]:
        headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
        async with httpx.AsyncClient(timeout=20, headers=headers, follow_redirects=True) as client:
            response = await client.post(self.endpoint, data={"q": query, "kl": "wt-wt"})
            response.raise_for_status()
        if "anomaly" in response.text and "result__a" not in response.text:
            raise RuntimeError("DuckDuckGo refused automated searches from this server. Ask an administrator to use "
                               "SearXNG, Brave or Tavily instead.")
        hits = []
        for href, title, snippet in self.result.findall(response.text):
            url = self._target(href)
            if "duckduckgo.com/y.js" in url:
                continue
            hits.append(SearchHit(self._clean(title), url, self._clean(snippet)))
            if len(hits) >= count:
                break
        return hits


PROVIDERS: dict[str, type[SearchProvider]] = {
    p.key: p for p in (DuckDuckGoProvider, SearxngProvider, BraveProvider, TavilyProvider)
}
