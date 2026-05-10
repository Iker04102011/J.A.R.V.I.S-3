"""
J.A.R.V.I.S ULTIMATE — Agent Executor
Executes multi-step plans with error recovery and replanning.
"""

from __future__ import annotations

import json
import re
import sys
import threading
from pathlib import Path
from typing import Callable, Optional

from agent.planner import create_plan, replan
from agent.error_handler import analyze_error, generate_fix, ErrorDecision
from utils.logger import get_logger

log = get_logger()


def _get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


BASE_DIR = _get_base_dir()
API_CONFIG_PATH = BASE_DIR / "config" / "api_keys.json"


def _get_api_key() -> str:
    try:
        with open(API_CONFIG_PATH, "r", encoding="utf-8") as f:
            return json.load(f).get("gemini_api_key", "")
    except Exception:
        return ""


def _call_tool(tool: str, parameters: dict, speak: Callable | None) -> str:
    """Call a tool by name. Each tool is imported lazily."""
    tool_imports = {
        "open_app": ("actions.open_app", "open_app"),
        "web_search": ("actions.web_search", "web_search"),
        "game_updater": ("actions.game_updater", "game_updater"),
        "browser_control": ("actions.browser_control", "browser_control"),
        "file_controller": ("actions.file_controller", "file_controller"),
        "code_helper": ("actions.code_helper", "code_helper"),
        "dev_agent": ("actions.dev_agent", "dev_agent"),
        "screen_process": ("actions.screen_processor", "screen_process"),
        "send_message": ("actions.send_message", "send_message"),
        "reminder": ("actions.reminder", "reminder"),
        "youtube_video": ("actions.youtube_video", "youtube_video"),
        "weather_report": ("actions.weather_report", "weather_action"),
        "computer_settings": ("actions.computer_settings", "computer_settings"),
        "desktop_control": ("actions.desktop", "desktop_control"),
        "computer_control": ("actions.computer_control", "computer_control"),
        "flight_finder": ("actions.flight_finder", "flight_finder"),
    }

    if tool in tool_imports:
        module_path, func_name = tool_imports[tool]
        import importlib
        module = importlib.import_module(module_path)
        func = getattr(module, func_name)

        # Call with appropriate kwargs
        kwargs = {"parameters": parameters, "player": None}
        if tool in ("game_updater", "code_helper", "dev_agent", "flight_finder"):
            kwargs["speak"] = speak
        if tool in ("send_message",):
            kwargs["response"] = None
            kwargs["session_memory"] = None
        if tool in ("open_app", "weather_report", "reminder", "youtube_video",
                    "computer_settings"):
            kwargs["response"] = None

        result = func(**kwargs)
        return result or "Done."

    elif tool == "generated_code":
        description = parameters.get("description", "")
        if not description:
            raise ValueError("generated_code requires a 'description' parameter.")
        return _run_generated_code(description, speak=speak)

    else:
        log.warn("Executor", f"Unknown tool '{tool}' — falling back to generated_code")
        return _run_generated_code(f"Accomplish this task: {parameters}", speak=speak)


def _run_generated_code(description: str, speak: Callable | None = None) -> str:
    """Generate and execute Python code for a task."""
    import subprocess
    import tempfile
    import os

    api_key = _get_api_key()
    if not api_key:
        return "Cannot generate code: no Gemini API key configured."

    if speak:
        speak("Writing custom code for this task, sir.")

    try:
        import google.generativeai as genai
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(
            model_name="gemini-2.5-flash",
            system_instruction=(
                "You are an expert Python developer. "
                "Write clean, complete, working Python code. "
                "Use standard library + common packages. "
                "Return ONLY the Python code. No explanation, no markdown, no backticks.\n\n"
                f"SYSTEM PATHS:\n"
                f"  Home = r'{Path.home()}'\n"
                f"  Desktop = r'{Path.home() / 'Desktop'}'\n"
                f"  Downloads = r'{Path.home() / 'Downloads'}'\n"
                f"  Documents = r'{Path.home() / 'Documents'}'\n"
            )
        )

        response = model.generate_content(
            f"Write Python code to accomplish this task:\n\n{description}"
        )
        code = response.text.strip()
        code = re.sub(r"```(?:python)?", "", code).strip().rstrip("`").strip()

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as f:
            f.write(code)
            tmp_path = f.name

        log.agent(f"🐍 Running generated code: {tmp_path}")

        result = subprocess.run(
            [sys.executable, tmp_path],
            capture_output=True, text=True,
            timeout=120, cwd=str(Path.home())
        )

        try:
            os.unlink(tmp_path)
        except Exception:
            pass

        output = result.stdout.strip()
        error = result.stderr.strip()

        if result.returncode == 0 and output:
            return output
        elif result.returncode == 0:
            return "Task completed successfully."
        elif error:
            raise RuntimeError(f"Code error: {error[:400]}")
        return "Completed."

    except subprocess.TimeoutExpired:
        raise RuntimeError("Generated code timed out after 120 seconds.")
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"Generated code failed: {e}")


class AgentExecutor:
    """Executes multi-step plans with error recovery."""

    MAX_REPLAN_ATTEMPTS = 2

    def execute(
        self,
        goal: str,
        speak: Callable | None = None,
        cancel_flag: threading.Event | None = None,
    ) -> str:
        log.agent(f"🎯 Goal: {goal}")

        replan_attempts = 0
        completed_steps = []
        step_results = {}
        plan = create_plan(goal)

        while True:
            steps = plan.get("steps", [])

            if not steps:
                msg = "I couldn't create a valid plan for this task, sir."
                if speak:
                    speak(msg)
                return msg

            success = True
            failed_step = None
            failed_error = ""

            for step in steps:
                if cancel_flag and cancel_flag.is_set():
                    if speak:
                        speak("Task cancelled, sir.")
                    return "Task cancelled."

                step_num = step.get("step", "?")
                tool = step.get("tool", "generated_code")
                desc = step.get("description", "")
                params = step.get("parameters", {})

                log.agent(f"▶️ Step {step_num}: [{tool}] {desc}")

                attempt = 1
                step_ok = False

                while attempt <= 3:
                    if cancel_flag and cancel_flag.is_set():
                        break
                    try:
                        result = _call_tool(tool, params, speak)
                        step_results[step_num] = result
                        completed_steps.append(step)
                        log.agent(f"✅ Step {step_num} done: {str(result)[:100]}")
                        step_ok = True
                        break

                    except Exception as e:
                        error_msg = str(e)
                        log.err("Executor", f"❌ Step {step_num} attempt {attempt} failed: {error_msg}")

                        recovery = analyze_error(step, error_msg, attempt=attempt)
                        decision = recovery["decision"]
                        user_msg = recovery.get("user_message", "")

                        if speak and user_msg:
                            speak(user_msg)

                        if decision == ErrorDecision.RETRY:
                            attempt += 1
                            import time
                            time.sleep(2)
                            continue

                        elif decision == ErrorDecision.SKIP:
                            log.agent(f"⏭️ Skipping step {step_num}")
                            completed_steps.append(step)
                            step_ok = True
                            break

                        elif decision == ErrorDecision.ABORT:
                            msg = f"Task aborted, sir. {recovery.get('reason', '')}"
                            if speak:
                                speak(msg)
                            return msg

                        else:
                            fix_suggestion = recovery.get("fix_suggestion", "")
                            if fix_suggestion and tool != "generated_code":
                                try:
                                    fixed_step = generate_fix(step, error_msg, fix_suggestion)
                                    if speak:
                                        speak("Trying an alternative approach, sir.")
                                    res = _call_tool(
                                        fixed_step["tool"],
                                        fixed_step["parameters"],
                                        speak
                                    )
                                    step_results[step_num] = res
                                    completed_steps.append(step)
                                    step_ok = True
                                    break
                                except Exception as fix_err:
                                    log.warn("Executor", f"Fix failed: {fix_err}")

                        failed_step = step
                        failed_error = error_msg
                        success = False
                        break

                if not step_ok and not failed_step:
                    failed_step = step
                    failed_error = "Max retries exceeded"
                    success = False

                if not success:
                    break

            if success:
                return self._summarize(goal, completed_steps, speak)

            if replan_attempts >= self.MAX_REPLAN_ATTEMPTS:
                msg = f"Task failed after {replan_attempts} replan attempts, sir."
                if speak:
                    speak(msg)
                return msg

            if speak:
                speak("Adjusting my approach, sir.")

            replan_attempts += 1
            plan = replan(goal, completed_steps, failed_step, failed_error)

    def _summarize(self, goal: str, completed_steps: list, speak: Callable | None) -> str:
        """Summarize what was accomplished."""
        fallback = f"All done, sir. Completed {len(completed_steps)} steps for: {goal[:60]}."

        api_key = _get_api_key()
        if not api_key:
            if speak:
                speak(fallback)
            return fallback

        try:
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            model = genai.GenerativeModel(model_name="gemini-2.5-flash-lite")
            steps_str = "\n".join(f"- {s.get('description', '')}" for s in completed_steps)
            prompt = (
                f'User goal: "{goal}"\n'
                f"Completed steps:\n{steps_str}\n\n"
                "Write a single natural sentence summarizing what was accomplished. "
                "Address the user as 'sir'. Be direct and positive."
            )
            response = model.generate_content(prompt)
            summary = response.text.strip()
            if speak:
                speak(summary)
            return summary
        except Exception:
            if speak:
                speak(fallback)
            return fallback
