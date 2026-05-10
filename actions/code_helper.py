"""
Code Helper — Write, edit, explain, run code files.
"""
import subprocess
import sys
import tempfile
import os
from pathlib import Path

def code_helper(parameters=None, player=None, speak=None) -> str:
    params = parameters or {}
    action = params.get("action", "").lower()
    description = params.get("description", "")
    language = params.get("language", "python")
    output_path = params.get("output_path", "")
    file_path = params.get("file_path", "")
    code = params.get("code", "")
    args = params.get("args", "")
    timeout = params.get("timeout", 30)

    try:
        if action == "write":
            if not code and not description:
                return "Please provide code or a description."
            if code:
                path = output_path or f"generated_code.{_ext(language)}"
                Path(path).write_text(code, encoding="utf-8")
                return f"Code written to: {path}"
            return f"Code generation requested: {description}"

        elif action == "edit":
            if not file_path:
                return "Please provide a file path to edit."
            if not Path(file_path).exists():
                return f"File not found: {file_path}"
            current = Path(file_path).read_text(encoding="utf-8")
            return f"Current content of {file_path}:\n{current[:2000]}"

        elif action == "run":
            if code:
                with tempfile.NamedTemporaryFile(
                    mode="w", suffix=f".{_ext(language)}", delete=False, encoding="utf-8"
                ) as f:
                    f.write(code)
                    tmp_path = f.name
                cmd = [sys.executable, tmp_path] if language == "python" else [tmp_path]
                result = subprocess.run(
                    cmd, capture_output=True, text=True, timeout=timeout,
                    cwd=str(Path.home())
                )
                os.unlink(tmp_path)
                output = result.stdout.strip()
                error = result.stderr.strip()
                if result.returncode == 0:
                    return output or "Code executed successfully."
                return f"Error:\n{error[:1000]}"
            elif file_path:
                if not Path(file_path).exists():
                    return f"File not found: {file_path}"
                cmd = [sys.executable, file_path] if language == "python" else [file_path]
                result = subprocess.run(
                    cmd, capture_output=True, text=True, timeout=timeout,
                    cwd=str(Path(file_path).parent)
                )
                output = result.stdout.strip()
                error = result.stderr.strip()
                if result.returncode == 0:
                    return output or "Code executed successfully."
                return f"Error:\n{error[:1000]}"
            return "No code or file path provided to run."

        elif action == "explain":
            if not file_path and not code:
                return "Please provide code or a file path to explain."
            content = code
            if file_path and Path(file_path).exists():
                content = Path(file_path).read_text(encoding="utf-8")
            return f"Code explanation requested for:\n{content[:2000]}"

        else:
            return f"Unknown code action: {action}"

    except subprocess.TimeoutExpired:
        return f"Code execution timed out after {timeout} seconds."
    except Exception as e:
        return f"Code helper error: {e}"


def _ext(language: str) -> str:
    exts = {
        "python": "py", "javascript": "js", "typescript": "ts",
        "java": "java", "c": "c", "cpp": "cpp", "csharp": "cs",
        "go": "go", "rust": "rs", "ruby": "rb", "php": "php",
        "swift": "swift", "kotlin": "kt", "bash": "sh", "shell": "sh",
        "sql": "sql", "lua": "lua", "html": "html", "css": "css",
    }
    return exts.get(language.lower(), "txt")
