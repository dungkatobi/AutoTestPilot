"""Isolated TypeScript @playwright/test runner via asyncio subprocess."""

import asyncio
import base64
import json
import os
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.models.schemas import RunStatus
from app.services.automation.playwright_generator import sanitize_file_name


class PlaywrightRunResult(BaseModel):
    """Structured result from executing a Playwright TypeScript test script."""

    status: RunStatus
    duration_ms: int = 0
    stdout: str = ""
    stderr: str = ""
    error_message: Optional[str] = None
    screenshots: list[str] = Field(default_factory=list)
    report_json: Optional[dict[str, Any]] = None


def _build_playwright_config(base_url: Optional[str], timeout_ms: int) -> str:
    use_block = ["    screenshot: 'only-on-failure'", "    trace: 'retain-on-failure'"]
    if base_url:
        use_block.insert(0, f"    baseURL: {json.dumps(base_url)}")
    use_str = ",\n".join(use_block)

    return (
        "import { defineConfig } from '@playwright/test';\n\n"
        "export default defineConfig({\n"
        "  testDir: './tests',\n"
        "  outputDir: './test-results',\n"
        f"  timeout: {timeout_ms},\n"
        "  retries: 0,\n"
        "  reporter: [['json']],\n"
        "  use: {\n"
        f"{use_str}\n"
        "  },\n"
        "});\n"
    )


def _collect_failure_screenshots(results_dir: Path) -> list[str]:
    if not results_dir.exists():
        return []
    encoded: list[str] = []
    for img_path in sorted(results_dir.rglob("*.png")):
        try:
            raw = img_path.read_bytes()
            b64 = base64.b64encode(raw).decode("ascii")
            encoded.append(f"data:image/png;base64,{b64}")
        except OSError:
            continue
    return encoded


def _parse_json_report(stdout: str) -> Optional[dict[str, Any]]:
    text = (stdout or "").strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(text[start : end + 1])
                return parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                return None
    return None


def _resolve_node_path() -> Optional[str]:
    existing = os.environ.get("NODE_PATH")
    if existing:
        return existing
    candidates = [
        "/usr/local/lib/node_modules",
        "/usr/lib/node_modules",
        "/opt/homebrew/lib/node_modules",
    ]
    found = [c for c in candidates if Path(c).exists()]
    return ":".join(found) if found else None


async def run_playwright_script(
    code: str,
    file_name: str = "generated.spec.ts",
    base_url: Optional[str] = None,
    timeout_seconds: int = 60,
) -> PlaywrightRunResult:
    """Execute a TypeScript @playwright/test file in an isolated temp directory."""
    npx_bin = shutil.which("npx")
    if not npx_bin:
        return PlaywrightRunResult(
            status="error",
            duration_ms=0,
            error_message="npx executable not found. Install Node.js and @playwright/test to run scripts on server.",
        )

    safe_file = sanitize_file_name(file_name)
    start_time = time.monotonic()

    with tempfile.TemporaryDirectory(prefix="testpilot_pw_") as tmp_dir:
        root = Path(tmp_dir)
        tests_dir = root / "tests"
        results_dir = root / "test-results"
        tests_dir.mkdir(parents=True, exist_ok=True)

        (root / "package.json").write_text(
            json.dumps({"name": "testpilot-runner", "private": True, "version": "1.0.0"}),
            encoding="utf-8",
        )
        (root / "playwright.config.ts").write_text(
            _build_playwright_config(base_url=base_url, timeout_ms=timeout_seconds * 1000),
            encoding="utf-8",
        )
        (tests_dir / safe_file).write_text(code, encoding="utf-8")

        env = os.environ.copy()
        node_path = _resolve_node_path()
        if node_path:
            env["NODE_PATH"] = node_path
        env.setdefault("CI", "1")

        try:
            proc = await asyncio.create_subprocess_exec(
                npx_bin,
                "--no-install",
                "playwright",
                "test",
                "--reporter=json",
                cwd=str(root),
                env=env,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError:
            return PlaywrightRunResult(
                status="error",
                duration_ms=int((time.monotonic() - start_time) * 1000),
                error_message="Playwright CLI executable not found on server.",
            )

        try:
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                proc.communicate(),
                timeout=float(timeout_seconds),
            )
        except asyncio.TimeoutError:
            try:
                proc.kill()
                await proc.wait()
            except ProcessLookupError:
                pass
            duration_ms = int((time.monotonic() - start_time) * 1000)
            screenshots = _collect_failure_screenshots(results_dir)
            return PlaywrightRunResult(
                status="timeout",
                duration_ms=duration_ms,
                error_message=f"Playwright execution timed out after {timeout_seconds}s.",
                screenshots=screenshots,
            )

        duration_ms = int((time.monotonic() - start_time) * 1000)
        stdout = stdout_bytes.decode("utf-8", errors="replace")
        stderr = stderr_bytes.decode("utf-8", errors="replace")
        report_json = _parse_json_report(stdout)
        screenshots = _collect_failure_screenshots(results_dir)

        if report_json and isinstance(report_json.get("stats"), dict):
            reported_duration = report_json["stats"].get("duration")
            if isinstance(reported_duration, (int, float)) and reported_duration >= 0:
                duration_ms = int(reported_duration)

        if proc.returncode == 0:
            return PlaywrightRunResult(
                status="passed",
                duration_ms=duration_ms,
                stdout=stdout,
                stderr=stderr,
                screenshots=screenshots,
                report_json=report_json,
            )

        # Non-zero exit: distinguish test failure vs runner/config error
        status: RunStatus = "failed" if report_json is not None else "error"
        error_message = stderr.strip() or f"Playwright exited with code {proc.returncode}"
        if len(error_message) > 1000:
            error_message = error_message[:1000] + "..."

        return PlaywrightRunResult(
            status=status,
            duration_ms=duration_ms,
            stdout=stdout,
            stderr=stderr,
            error_message=error_message,
            screenshots=screenshots,
            report_json=report_json,
        )
