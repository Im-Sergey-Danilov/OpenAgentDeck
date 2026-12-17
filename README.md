# OpenAgentDeck

OpenAgentDeck is an agentic UI: a self-hosted AI assistant for your company. I built it because I couldn't find a good one, and the existing options come with license problems. This project is Apache 2.0, and that will never change.

It doesn't just chat: it works with your tools, runs code and remembers what matters, and your data never leaves your servers.

## Why it's different

**Every user gets their own workspace.** The assistant has a private Linux sandbox for each person. It can run commands, write scripts, crunch spreadsheets and hand back finished files. You can open the same workspace yourself and use it like a normal terminal.

**It plugs into the open-source tools you already run.** Nextcloud, Paperless, Odoo, GitLab, Gitea, Redmine, OpenProject, BookStack, MediaWiki, Kimai, Mattermost, Zulip, CalDAV and mail all work out of the box. Add an integration, pick who can use it, and the assistant can read and act in it.

**Your in-house systems connect in minutes.** Give it an OpenAPI/Swagger file or the URL of an MCP server. The AI sets the connection up and tests it before saving. Nobody writes code.

**It asks before it changes anything.** Reading is free; creating, editing or deleting waits for your click.

## Also included

- Any model: OpenAI-compatible APIs, vLLM, or LiteLLM with budgets per user.
- Memory: notes about each user, short summaries of past chats, and knowledge from mail and chat tools.
- Knowledge bases: upload documents and the assistant searches them and names its sources.
- Team chats, a document editor with Word/PDF export, and attachments in any office format.
- Web search, a Telegram bot, Keycloak single sign-on, and an OpenAI-compatible API for your own scripts.
- Admin controls for users, groups, models, branding and limits.
- English and German interface.

## Get started

```bash
cp .env.example .env        # replace every "change-me"
docker compose up -d --build
```

Open http://localhost:8080. The first account becomes the admin. Add a model under **Admin → Connections**.

Keep `AUI_VAULT_MASTER_KEY` safe: it encrypts all stored credentials.

Developing or running the tests? See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## License

Apache License 2.0, now and always. See [LICENSE](LICENSE).
