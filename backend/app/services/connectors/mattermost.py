"""
Mattermost connector: search posts, list channels and post messages with the user's access token.
"""
from datetime import datetime, timezone

from app.services.agent.tool import Tool, schema
from app.services.connectors.base import Connector, ConnectorError, Field
from app.services.connectors.http_helpers import call_json, dump


class MattermostConnector(Connector):
    kind = "mattermost"
    title = "Mattermost"
    description = "Search messages, list channels and post to channels."
    base_url_help = "Mattermost URL, e.g. https://chat.example.com"
    credential_fields = [Field("token", "Personal access token", secret=True)]

    async def _call(self, method: str, path: str, **kwargs):
        return await call_json(method, f"{self.base_url}/api/v4{path}", label="Mattermost",
                               headers={"Authorization": f"Bearer {self.credentials.get('token', '')}"}, **kwargs)

    async def _team_ids(self) -> list[str]:
        return [t["id"] for t in await self._call("GET", "/users/me/teams")]

    async def verify(self) -> str:
        return (await self._call("GET", "/users/me"))["username"]

    async def channels(self, args: dict) -> str:
        result = []
        for team in await self._team_ids():
            for c in await self._call("GET", f"/users/me/teams/{team}/channels"):
                if c["type"] in ("O", "P"):
                    result.append({"id": c["id"], "name": c["name"], "display_name": c["display_name"]})
        return dump(result)

    async def search(self, args: dict) -> str:
        posts = []
        for team in await self._team_ids():
            data = await self._call("POST", f"/teams/{team}/posts/search",
                                    json_body={"terms": args["query"], "is_or_search": False, "per_page": 20})
            for post_id in data.get("order", [])[:20]:
                p = data["posts"][post_id]
                posts.append({"at": datetime.fromtimestamp(p["create_at"] / 1000, tz=timezone.utc).isoformat(),
                              "channel_id": p["channel_id"], "user_id": p["user_id"], "message": p["message"][:1000]})
        return dump(posts) if posts else "No messages."

    async def post(self, args: dict) -> str:
        channel_id = args.get("channel_id")
        if not channel_id and args.get("channel"):
            for team in await self._team_ids():
                try:
                    channel_id = (await self._call("GET", f"/teams/{team}/channels/name/{args['channel']}"))["id"]
                    break
                except ConnectorError:
                    continue
        if not channel_id:
            raise ConnectorError("Channel not found")
        await self._call("POST", "/posts", json_body={"channel_id": channel_id, "message": args["message"]})
        return "Posted."

    def tools(self) -> list[Tool]:
        return [
            self.tool("list_channels", "List the user's channels.", schema({}), self.channels),
            self.tool("search_messages", "Search messages (Mattermost search syntax, e.g. from:alice in:town-square).",
                      schema({"query": {"type": "string"}}, ["query"]), self.search),
            self.tool("post_message", "Post a message to a channel (by name or id).",
                      schema({"channel": {"type": "string"}, "channel_id": {"type": "string"},
                              "message": {"type": "string"}}, ["message"]), self.post, writes=True),
        ]
