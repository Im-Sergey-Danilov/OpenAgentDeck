"""
Runs a custom function inside the calling user's sandbox and turns it into an agent tool.
"""
import json
import shutil
import uuid

from app.core.database import database
from app.models import CustomFunction, User
from app.services.agent.tool import Tool, ToolContext
from app.services.sandbox.bubblewrap import sandbox
from app.services.settings_service import settings_service

RESULT_MARK = "<<<AUI_RESULT>>>"

HARNESS = f'''import asyncio, inspect, json, sys, importlib.util
base = sys.argv[1]
spec = importlib.util.spec_from_file_location("custom_function", base + "/function.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
args = json.load(open(base + "/args.json"))
context = json.load(open(base + "/context.json"))
result = module.run(args, context)
if inspect.iscoroutine(result):
    result = asyncio.run(result)
print("\\n{RESULT_MARK}")
print(result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, default=str))
'''


class FunctionRunner:
    async def execute(self, function: CustomFunction, args: dict, user: User, chat_id: str | None) -> str:
        _, tmp = sandbox.user_dirs(user.id)
        folder = f".aui_fn_{uuid.uuid4().hex[:10]}"
        host_dir = tmp / folder
        host_dir.mkdir()
        try:
            (host_dir / "function.py").write_text(function.code)
            (host_dir / "harness.py").write_text(HARNESS)
            (host_dir / "args.json").write_text(json.dumps(args))
            (host_dir / "context.json").write_text(json.dumps({
                "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role},
                "chat_id": chat_id,
            }))
            limits = settings_service.section("sandbox")
            result = await sandbox.run(user.id, f"python3 /tmp/{folder}/harness.py /tmp/{folder}",
                                       int(limits["timeout_seconds"]), function.network, int(limits["memory_mb"]))
        finally:
            shutil.rmtree(host_dir, ignore_errors=True)
        if RESULT_MARK in result.output:
            logs, _, value = result.output.partition(RESULT_MARK)
            return value.strip()
        return f"Function failed ({'timeout' if result.timed_out else f'exit {result.exit_code}'}):\n{result.output[-4000:]}"


function_runner = FunctionRunner()


class CustomFunctionTool(Tool):
    source = "function"

    def __init__(self, function: CustomFunction):
        self.function = function
        self.name = function.name
        self.description = function.description or function.name
        self.parameters = function.parameters or {"type": "object", "properties": {}}
        self.requires_approval = function.requires_approval

    async def run(self, args: dict, ctx: ToolContext) -> str:
        async with database.sessionmaker() as session:
            user = await session.get(User, ctx.user_id)
        return await function_runner.execute(self.function, args, user, ctx.chat_id)
