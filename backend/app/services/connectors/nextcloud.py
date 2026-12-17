"""
Nextcloud files connector: search, list folders, read any document and upload text files over WebDAV.
"""
from urllib.parse import quote, unquote
from xml.etree import ElementTree

import httpx

from app.services.agent.tool import Tool, schema
from app.services.connectors.base import Connector, ConnectorError, Field
from app.services.connectors.http_helpers import call_json
from app.services.documents.reader import document_reader

DAV = "{DAV:}"


class NextcloudConnector(Connector):
    kind = "nextcloud"
    title = "Nextcloud Files"
    description = "Search, list, read (any office format) and upload files in Nextcloud."
    base_url_help = "Nextcloud URL, e.g. https://cloud.example.com"
    credential_fields = [Field("username", "Username"), Field("app_password", "App password", secret=True,
                                                               help="Settings → Security → Devices & sessions")]

    @property
    def _auth(self) -> tuple:
        return self.credentials.get("username", ""), self.credentials.get("app_password", "")

    def _dav(self, path: str) -> str:
        clean = "/".join(quote(p) for p in path.strip("/").split("/") if p and p not in (".", ".."))
        return f"{self.base_url}/remote.php/dav/files/{quote(self._auth[0])}/{clean}"

    async def verify(self) -> str:
        data = await call_json("GET", f"{self.base_url}/ocs/v2.php/cloud/user", auth=self._auth,
                               headers={"OCS-APIRequest": "true"}, params={"format": "json"}, label="Nextcloud")
        return data["ocs"]["data"].get("display-name") or self._auth[0]

    async def search(self, args: dict) -> str:
        data = await call_json("GET", f"{self.base_url}/ocs/v2.php/search/providers/files/search", auth=self._auth,
                               headers={"OCS-APIRequest": "true"}, params={"term": args["query"], "format": "json",
                                                                          "limit": 20}, label="Nextcloud")
        entries = data.get("ocs", {}).get("data", {}).get("entries", [])
        return "\n".join(f"- {e.get('title')} ({e.get('subline', '')})" for e in entries) or "No files found."

    async def list_folder(self, args: dict) -> str:
        body = ('<?xml version="1.0"?><d:propfind xmlns:d="DAV:"><d:prop><d:getlastmodified/>'
                '<d:getcontentlength/><d:resourcetype/></d:prop></d:propfind>')
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.request("PROPFIND", self._dav(args.get("path", "")), auth=self._auth,
                                            headers={"Depth": "1"}, content=body)
        if response.status_code >= 400:
            raise ConnectorError(f"Nextcloud {response.status_code}")
        prefix = f"/remote.php/dav/files/{quote(self._auth[0])}/"
        lines = []
        for item in ElementTree.fromstring(response.content).findall(f"{DAV}response")[1:]:
            href = unquote(item.findtext(f"{DAV}href", "").split(prefix, 1)[-1])
            prop = item.find(f"{DAV}propstat/{DAV}prop")
            folder = prop is not None and prop.find(f"{DAV}resourcetype/{DAV}collection") is not None
            size = prop.findtext(f"{DAV}getcontentlength", "") if prop is not None else ""
            modified = prop.findtext(f"{DAV}getlastmodified", "") if prop is not None else ""
            lines.append(f"{'📁' if folder else '📄'} /{href} {'' if folder else f'({size} bytes)'} {modified}")
        return "\n".join(lines) or "Empty folder."

    async def read(self, args: dict) -> str:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.get(self._dav(args["path"]), auth=self._auth)
        if response.status_code >= 400:
            raise ConnectorError(f"Nextcloud {response.status_code}")
        return (await document_reader.extract_text(args["path"].rsplit("/", 1)[-1], response.content))[:40000]

    async def upload(self, args: dict) -> str:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.put(self._dav(args["path"]), auth=self._auth, content=args["content"].encode())
        if response.status_code >= 400:
            raise ConnectorError(f"Nextcloud {response.status_code}")
        return f"Saved {args['path']}."

    def tools(self) -> list[Tool]:
        return [
            self.tool("search_files", "Search files by name or content.", schema({"query": {"type": "string"}}, ["query"]),
                      self.search),
            self.tool("list_folder", "List a folder (path relative to the user's root, empty for root).",
                      schema({"path": {"type": "string"}}), self.list_folder),
            self.tool("read_file", "Read a file's text (docx, xlsx, pdf, ... are converted).",
                      schema({"path": {"type": "string"}}, ["path"]), self.read),
            self.tool("upload_text_file", "Create or overwrite a text/markdown/csv file.",
                      schema({"path": {"type": "string"}, "content": {"type": "string"}}, ["path", "content"]),
                      self.upload, writes=True),
        ]
