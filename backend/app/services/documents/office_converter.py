"""
Converts between office formats with headless LibreOffice, when it is installed.
"""
import asyncio
import shutil
import tempfile
from pathlib import Path


class OfficeConverter:
    timeout = 120

    @staticmethod
    def binary() -> str | None:
        return shutil.which("soffice") or shutil.which("libreoffice")

    def available(self) -> bool:
        return self.binary() is not None

    async def convert(self, data: bytes, source_ext: str, target_ext: str) -> bytes:
        binary = self.binary()
        if not binary:
            raise RuntimeError("LibreOffice is not installed on the server")
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / f"input.{source_ext}"
            source.write_bytes(data)
            process = await asyncio.create_subprocess_exec(
                binary, f"-env:UserInstallation=file://{tmp}/profile", "--headless", "--convert-to", target_ext,
                "--outdir", tmp, str(source),
                stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
            )
            try:
                await asyncio.wait_for(process.wait(), self.timeout)
            except asyncio.TimeoutError:
                process.kill()
                raise RuntimeError("Conversion timed out")
            target = Path(tmp) / f"input.{target_ext.split(':')[0]}"
            if not target.exists():
                raise RuntimeError(f"Could not convert {source_ext} to {target_ext}")
            return target.read_bytes()


office_converter = OfficeConverter()
