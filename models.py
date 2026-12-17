"""Prepare both local evaluation models, skipping downloads for installed tags."""
import subprocess

if __name__ == "__main__":
    installed = subprocess.check_output(["ollama", "list"], text=True).split()
    for model in ("qwen2.5-coder:3b", "qwen3:4b"):
        if model not in installed:
            subprocess.run(["ollama", "pull", model], check=True)
