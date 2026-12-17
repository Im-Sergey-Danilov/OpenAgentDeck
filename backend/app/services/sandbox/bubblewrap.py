"""
Per-user command sandbox built on bubblewrap: private /workspace and /tmp, unshared namespaces, limits.
"""
import asyncio
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

from app.core.config import get_config


CWD_MARK = "__AUI_CWD__"


@dataclass
class SandboxResult:
    exit_code: int
    output: str
    timed_out: bool
    cwd: str = "/workspace"

    def render(self) -> str:
        status = "timed out" if self.timed_out else f"exit code {self.exit_code}"
        return f"[{status}]\n{self.output}"


class BubblewrapSandbox:
    max_output = 32000
    readonly_binds = ("/usr", "/bin", "/sbin", "/lib", "/lib64", "/lib32", "/etc/alternatives",
                      "/etc/ssl", "/etc/ca-certificates", "/etc/resolv.conf", "/etc/hosts", "/etc/localtime",
                      "/etc/nsswitch.conf", "/etc/ld.so.cache", "/etc/ld.so.conf",
                      "/etc/ld.so.conf.d", "/etc/profile", "/etc/bash.bashrc", "/etc/inputrc", "/etc/mime.types",
                      "/etc/vim", "/etc/nanorc", "/etc/magic")

    def __init__(self, root: Path):
        self.root = root

    def identity_files(self) -> Path:
        folder = self.root / ".identity"
        if not (folder / "group").exists():
            folder.mkdir(parents=True, exist_ok=True)
            uid, gid = os.getuid(), os.getgid()
            (folder / "passwd").write_text(f"root:x:0:0:root:/root:/usr/sbin/nologin\n"
                                           f"sandbox:x:{uid}:{gid}:sandbox:/workspace:/bin/bash\n"
                                           f"nobody:x:65534:65534:nobody:/nonexistent:/usr/sbin/nologin\n")
            (folder / "group").write_text(f"root:x:0:\nsandbox:x:{gid}:\nnogroup:x:65534:\n")
        return folder

    @staticmethod
    def available() -> bool:
        return shutil.which("bwrap") is not None

    def user_dirs(self, user_id: str) -> tuple[Path, Path]:
        base = self.root / user_id
        workspace, tmp = base / "workspace", base / "tmp"
        workspace.mkdir(parents=True, exist_ok=True)
        tmp.mkdir(parents=True, exist_ok=True)
        return workspace, tmp

    @staticmethod
    def shell() -> str:
        return "/bin/bash" if shutil.which("bash") else "/bin/sh"

    def _command(self, user_id: str, command: str, network: bool, memory_mb: int, cpu_seconds: int,
                 cwd: str) -> list[str]:
        workspace, tmp = self.user_dirs(user_id)
        args = ["bwrap", "--die-with-parent", "--new-session", "--unshare-all"]
        if network:
            args.append("--share-net")
        for path in self.readonly_binds:
            args += ["--ro-bind-try", path, path]
        identity = self.identity_files()
        args += ["--ro-bind", str(identity / "passwd"), "/etc/passwd", "--ro-bind", str(identity / "group"), "/etc/group"]
        args += [
            "--proc", "/proc", "--dev", "/dev",
            "--bind", str(workspace), "/workspace",
            "--bind", str(tmp), "/tmp",
            "--chdir", "/workspace",
            "--hostname", "sandbox",
            "--clearenv",
            "--setenv", "PATH", "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
            "--setenv", "HOME", "/workspace",
            "--setenv", "TMPDIR", "/tmp",
            "--setenv", "LANG", "C.UTF-8",
            "--setenv", "TERM", "dumb",
            "--setenv", "AUI_CWD", cwd or "/workspace",
        ]
        script = (
            f"ulimit -v {memory_mb * 1024}; ulimit -t {cpu_seconds}; ulimit -f 1048576; "
            'cd -- "$AUI_CWD" 2>/dev/null || cd /workspace\n'
            f"{command}\n"
            f'__aui_status=$?; printf "\\n{CWD_MARK}%s" "$(pwd)"; exit $__aui_status'
        )
        return args + [self.shell(), "-c", script]

    async def run(self, user_id: str, command: str, timeout: int = 60, network: bool = False,
                  memory_mb: int = 1024, cwd: str = "/workspace") -> SandboxResult:
        if not self.available():
            return SandboxResult(127, "bubblewrap (bwrap) is not installed on the server.", False)
        process = await asyncio.create_subprocess_exec(
            *self._command(user_id, command, network, memory_mb, timeout, cwd),
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
            stdin=asyncio.subprocess.DEVNULL, start_new_session=True,
        )
        timed_out = False
        try:
            stdout, _ = await asyncio.wait_for(process.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            timed_out = True
            process.kill()
            stdout, _ = await process.communicate()
        except asyncio.CancelledError:
            process.kill()
            raise
        text = stdout.decode(errors="replace")
        new_cwd = cwd or "/workspace"
        if CWD_MARK in text:
            text, _, marker = text.rpartition(CWD_MARK)
            new_cwd = marker.strip() or new_cwd
            text = text[:-1] if text.endswith("\n") else text
        if len(text) > self.max_output:
            text = text[: self.max_output // 2] + "\n...[truncated]...\n" + text[-self.max_output // 2:]
        return SandboxResult(process.returncode if process.returncode is not None else -1, text, timed_out, new_cwd)


sandbox = BubblewrapSandbox(Path(get_config().data_dir).resolve() / "sandboxes")
