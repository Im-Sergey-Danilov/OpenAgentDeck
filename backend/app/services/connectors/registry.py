"""
Registry of available connector classes, keyed by kind.
"""
from app.services.connectors.base import Connector
from app.services.connectors.bookstack import BookStackConnector
from app.services.connectors.caldav import CalDavConnector
from app.services.connectors.custom_api import CustomApiConnector
from app.services.connectors.gitea import GiteaConnector
from app.services.connectors.gitlab import GitLabConnector
from app.services.connectors.kimai import KimaiConnector
from app.services.connectors.mail import MailConnector
from app.services.connectors.mattermost import MattermostConnector
from app.services.connectors.mcp import McpConnector
from app.services.connectors.mediawiki import MediaWikiConnector
from app.services.connectors.nextcloud import NextcloudConnector
from app.services.connectors.odoo import OdooConnector
from app.services.connectors.openproject import OpenProjectConnector
from app.services.connectors.paperless import PaperlessConnector
from app.services.connectors.redmine import RedmineConnector
from app.services.connectors.zulip import ZulipConnector

ALL_CONNECTORS: list[type[Connector]] = [
    CustomApiConnector, McpConnector, MailConnector, CalDavConnector, NextcloudConnector, MediaWikiConnector, BookStackConnector,
    ZulipConnector, MattermostConnector, GitLabConnector, GiteaConnector, RedmineConnector, OpenProjectConnector,
    KimaiConnector, PaperlessConnector, OdooConnector,
]


class ConnectorRegistry:
    def __init__(self) -> None:
        self._kinds: dict[str, type[Connector]] = {}

    def register(self, connector_cls: type[Connector]) -> None:
        self._kinds[connector_cls.kind] = connector_cls

    def get(self, kind: str) -> type[Connector] | None:
        return self._kinds.get(kind)

    def describe_all(self) -> list[dict]:
        return [cls.describe() for cls in self._kinds.values()]


connector_registry = ConnectorRegistry()
for _connector in ALL_CONNECTORS:
    connector_registry.register(_connector)
