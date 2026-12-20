"""Prepare the local Ollama models used by the dashboard and benchmark."""
import subprocess
import time

from runway.settings import MODELS, load_settings


def installed_models():
    """Wait up to one minute if the Ollama CLI is replacing itself."""
    for attempt in range(13):
        result = subprocess.run(["ollama", "list"], capture_output=True, text=True)
        if result.returncode == 0:
            return {line.split()[0] for line in result.stdout.splitlines() if line.strip()}
        message = result.stderr.strip() or result.stdout.strip() or "ollama list failed"
        if "upgrade in progress" not in message.lower():
            raise SystemExit(message)
        if attempt == 12:
            raise SystemExit("Ollama is still upgrading. Retry python models.py once it finishes.")
        if attempt == 0:
            print("Ollama is upgrading. Retrying every 5 seconds for up to 1 minute.", flush=True)
        time.sleep(5)


def main():
    load_settings()
    try:
        installed = installed_models()
        for model in MODELS:
            if model not in installed:
                subprocess.run(["ollama", "pull", model], check=True)
            print(f"Ready: {model}")
    except FileNotFoundError:
        raise SystemExit("Install Ollama and reopen your terminal.")
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"Could not download {exc.cmd[-1]}. Check the Ollama error above.")


if __name__ == "__main__":
    main()
