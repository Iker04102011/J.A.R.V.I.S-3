"""
J.A.R.V.I.S ULTIMATE — Setup Script
Improved with better error handling and cross-platform support.
"""

import subprocess
import sys
import os
from pathlib import Path


def main():
    print("=" * 60)
    print("  J.A.R.V.I.S ULTIMATE — Setup")
    print("=" * 60)
    print()

    # Check Python version
    if sys.version_info < (3, 11):
        print("[ERROR] Python 3.11 or higher is required.")
        print(f"  Current version: {sys.version}")
        sys.exit(1)

    print(f"[✓] Python {sys.version_info.major}.{sys.version_info.minor} OK")

    # Install requirements
    print("\n[i] Installing requirements...")
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
            check=True,
        )
        print("[✓] Requirements installed.")
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] Failed to install requirements: {e}")
        print("  Try running: pip install -r requirements.txt manually")
        sys.exit(1)

    # Install Playwright browsers
    print("\n[i] Installing Playwright browsers...")
    try:
        subprocess.run(
            [sys.executable, "-m", "playwright", "install"],
            check=True,
        )
        print("[✓] Playwright browsers installed.")
    except subprocess.CalledProcessError:
        print("[WARN] Playwright browser install failed — browser_control may not work.")
        print("  Try running: playwright install manually")

    # Check for Ollama
    print("\n[i] Checking for Ollama...")
    try:
        result = subprocess.run(
            ["ollama", "--version"],
            capture_output=True, text=True, timeout=5,
        )
        if result.returncode == 0:
            print(f"[✓] Ollama found: {result.stdout.strip()}")
        else:
            print("[WARN] Ollama not found. Install from: https://ollama.ai")
    except (FileNotFoundError, subprocess.TimeoutExpired):
        print("[WARN] Ollama not found. Install from: https://ollama.ai")
        print("  JARVIS requires Ollama with a tool-calling model (e.g., qwen2.5:14b)")

    # Create config directory
    config_dir = Path(__file__).parent / "config"
    config_dir.mkdir(parents=True, exist_ok=True)
    config_file = config_dir / "api_keys.json"

    if not config_file.exists():
        print("\n[i] Creating default config...")
        import json
        default_config = {
            "ollama_model": "qwen2.5:14b",
            "ollama_base_url": "http://localhost:11434",
            "os_system": "",
            "gemini_api_key": ""
        }
        config_file.write_text(json.dumps(default_config, indent=2), encoding="utf-8")
        print("[✓] Config created at config/api_keys.json")

    # Create memory directory
    memory_dir = Path(__file__).parent / "memory"
    memory_dir.mkdir(parents=True, exist_ok=True)

    print()
    print("=" * 60)
    print("  ✅ Setup complete!")
    print()
    print("  To start JARVIS:")
    print("    python main.py")
    print()
    print("  Or use start.bat (Windows)")
    print("=" * 60)


if __name__ == "__main__":
    main()
