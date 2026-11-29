import os
import shutil
import sqlite3
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List

from app.core.config import get_settings
from app.db.models import SupportedLanguage


class CodeSandbox:
    def _safe_env(self) -> Dict[str, str]:
        # Strip server secrets (JWT, DB, LLM keys) from child execution process
        allowed_keys = {"PATH", "SYSTEMROOT", "TEMP", "TMP", "WINDIR", "PATHEXT", "COMSPEC"}
        return {k: v for k, v in os.environ.items() if k.upper() in allowed_keys}

    def execute_tests(
        self,
        *,
        language: SupportedLanguage,
        code: str,
        test_cases: List[Dict[str, Any]],
        sql_setup: str = "",
    ) -> Dict[str, Any]:
        settings = get_settings()
        if language.runner_command and language.runner_command[0] == "__BUILTIN_SQL_RUNNER__":
            return self._run_sql_tests(code=code, test_cases=test_cases, sql_setup=sql_setup)

        work_root = Path(settings.SANDBOX_WORK_DIR).resolve()
        run_dir = work_root / str(uuid.uuid4())
        run_dir.mkdir(parents=True, exist_ok=True)
        src_file = run_dir / f"solution{language.file_extension}"
        src_file.write_text(code, encoding="utf-8")

        results: List[Dict[str, Any]] = []
        passed = 0
        total_ms = 0

        try:
            if language.compile_command:
                compile_cmd = [part.replace("{file}", str(src_file)).replace("{dir}", str(run_dir)) for part in language.compile_command]
                comp = subprocess.run(
                    compile_cmd,
                    cwd=str(run_dir),
                    capture_output=True,
                    text=True,
                    timeout=settings.SANDBOX_TIMEOUT_SECONDS,
                    env=self._safe_env(),
                )
                if comp.returncode != 0:
                    return {
                        "compiled": False,
                        "compile_error": comp.stderr[: settings.SANDBOX_MAX_OUTPUT_BYTES],
                        "passed_count": 0,
                        "total_count": len(test_cases),
                        "pass_ratio": 0.0,
                        "results": [],
                    }

            run_cmd = [part.replace("{file}", str(src_file)).replace("{dir}", str(run_dir)) for part in language.runner_command]
            for idx, tc in enumerate(test_cases):
                tc_input = str(tc.get("input", ""))
                expected = str(tc.get("expected_output", "")).strip()
                is_hidden = bool(tc.get("is_hidden", False))

                t0 = time.perf_counter()
                try:
                    proc = subprocess.run(
                        run_cmd,
                        input=tc_input,
                        cwd=str(run_dir),
                        capture_output=True,
                        text=True,
                        timeout=settings.SANDBOX_TIMEOUT_SECONDS,
                        env=self._safe_env(),
                    )
                    elapsed_ms = int((time.perf_counter() - t0) * 1000)
                    total_ms += elapsed_ms
                    actual = proc.stdout[: settings.SANDBOX_MAX_OUTPUT_BYTES].strip()
                    ok = proc.returncode == 0 and actual == expected
                    if ok:
                        passed += 1
                    results.append(
                        {
                            "case_index": idx + 1,
                            "is_hidden": is_hidden,
                            "passed": ok,
                            "runtime_ms": elapsed_ms,
                            "input": None if is_hidden else tc_input,
                            "expected_output": None if is_hidden else expected,
                            "actual_output": None if is_hidden else actual,
                            "stderr": proc.stderr[:1000] if proc.stderr else "",
                        }
                    )
                except subprocess.TimeoutExpired:
                    results.append(
                        {
                            "case_index": idx + 1,
                            "is_hidden": is_hidden,
                            "passed": False,
                            "runtime_ms": settings.SANDBOX_TIMEOUT_SECONDS * 1000,
                            "input": None if is_hidden else tc_input,
                            "expected_output": None if is_hidden else expected,
                            "actual_output": None,
                            "stderr": f"Execution timed out after {settings.SANDBOX_TIMEOUT_SECONDS}s",
                        }
                    )
        finally:
            shutil.rmtree(run_dir, ignore_errors=True)

        total = len(test_cases)
        return {
            "compiled": True,
            "passed_count": passed,
            "total_count": total,
            "pass_ratio": round(passed / total, 4) if total else 0.0,
            "total_runtime_ms": total_ms,
            "results": results,
        }

    def _run_sql_tests(self, *, code: str, test_cases: List[Dict[str, Any]], sql_setup: str) -> Dict[str, Any]:
        results: List[Dict[str, Any]] = []
        passed = 0
        for idx, tc in enumerate(test_cases):
            is_hidden = bool(tc.get("is_hidden", False))
            setup = str(tc.get("setup_sql") or sql_setup)
            expected = str(tc.get("expected_output", "")).strip()
            t0 = time.perf_counter()
            try:
                conn = sqlite3.connect(":memory:")
                conn.executescript(setup)
                cur = conn.execute(code.strip())
                rows = cur.fetchall()
                conn.close()
                actual = "\n".join(",".join(str(col) for col in row) for row in rows).strip()
                ok = actual == expected
                if ok:
                    passed += 1
                results.append(
                    {
                        "case_index": idx + 1,
                        "is_hidden": is_hidden,
                        "passed": ok,
                        "runtime_ms": int((time.perf_counter() - t0) * 1000),
                        "input": None if is_hidden else tc.get("input", ""),
                        "expected_output": None if is_hidden else expected,
                        "actual_output": None if is_hidden else actual,
                        "stderr": "",
                    }
                )
            except Exception as exc:
                results.append(
                    {
                        "case_index": idx + 1,
                        "is_hidden": is_hidden,
                        "passed": False,
                        "runtime_ms": int((time.perf_counter() - t0) * 1000),
                        "input": None if is_hidden else tc.get("input", ""),
                        "expected_output": None if is_hidden else expected,
                        "actual_output": None,
                        "stderr": str(exc),
                    }
                )
        total = len(test_cases)
        return {
            "compiled": True,
            "passed_count": passed,
            "total_count": total,
            "pass_ratio": round(passed / total, 4) if total else 0.0,
            "total_runtime_ms": sum(r["runtime_ms"] for r in results),
            "results": results,
        }
