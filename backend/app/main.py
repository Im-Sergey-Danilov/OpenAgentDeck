"""
FastAPI application factory: lifecycle, middleware, error mapping, routers and SPA hosting.
"""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import (
    admin_announcements, admin_budgets, admin_connectors, admin_models, admin_functions, admin_groups, admin_insights,
    admin_providers, admin_settings, admin_users, auth, branding, chats, directory, documents, events, files, me, me_extras,
    knowledge, models, notes, oidc, openai_compat, public, runs, sandbox,
)
from app.core.config import get_config
from app.core.database import database
from app.services.agent.run_manager import run_manager
from app.services.chat_service import ChatService
from app.services.config_bus import config_bus
from app.services.errors import ServiceError
from app.services.memory.ingestor import memory_ingestor
from app.services.settings_service import settings_service
from app.services.telegram.bot import telegram_bot

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("aui")
logging.getLogger("httpx").setLevel(logging.WARNING)

ROUTERS = (
    auth, oidc, public, models, chats, runs, events, files, documents, directory, me, me_extras, notes, knowledge, sandbox,
    openai_compat, admin_users, admin_groups, admin_providers, admin_connectors, admin_settings,
    admin_announcements, admin_insights, admin_functions, admin_budgets, branding, admin_models,
)


class Application:
    def __init__(self) -> None:
        self.config = get_config()
        self.app = FastAPI(title="Agentic UI", lifespan=self.lifespan)
        self._middleware()
        self._errors()
        for module in ROUTERS:
            self.app.include_router(module.router)
        self._spa()

    @asynccontextmanager
    async def lifespan(self, _: FastAPI):
        if self.config.jwt_secret.startswith("change-me") or self.config.vault_master_key.startswith("change-me"):
            log.warning("AUI_JWT_SECRET / AUI_VAULT_MASTER_KEY use default values: set real secrets in production")
        await settings_service.load()
        async with database.sessionmaker() as session:
            await ChatService(session).mark_stale_runs()
        config_bus.start()
        memory_ingestor.start()
        await telegram_bot.reload()
        yield
        await telegram_bot.stop()
        await memory_ingestor.stop()
        await run_manager.shutdown()
        await config_bus.stop()
        await database.dispose()

    def _middleware(self) -> None:
        self.app.add_middleware(CORSMiddleware, allow_origins=self.config.cors_origins, allow_credentials=True,
                                allow_methods=["*"], allow_headers=["*"])

    def _errors(self) -> None:
        @self.app.exception_handler(ServiceError)
        async def service_error(_: Request, exc: ServiceError):
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)

    def _spa(self) -> None:
        static = Path(self.config.static_dir) if self.config.static_dir else None
        if not static or not static.is_dir():
            return
        index = static / "index.html"
        self.app.mount("/_app", StaticFiles(directory=static / "_app"), name="assets")

        @self.app.get("/{path:path}", include_in_schema=False)
        async def spa(path: str):
            candidate = (static / path).resolve()
            if path and candidate.is_file() and static.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(index)


app = Application().app
