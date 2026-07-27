import subprocess
import json
import sys
import tempfile
import os
from typing import Iterator, Optional, List

from .stream import TokenEvent, TokenStream


class LlamaCppTokenStream(TokenStream):
    def __init__(
        self,
        model_path: str,
        prompt: str,
        llama_cli_path: str = None,
        n_predict: int = -1,
        temp: float = 0.0,
    ):
        self._model_path = model_path
        self._prompt = prompt
        self._llama_cli_path = llama_cli_path or self._find_llama_cli()
        self._n_predict = n_predict
        self._temp = temp
        self._process: Optional[subprocess.Popen] = None

    def _find_llama_cli(self) -> str:
        candidates = [
            r"D:\llama.cpp\build\bin\Release\llama-cli.exe",
            r"D:\llama.cpp\llama-cli.exe",
            "llama-cli",
            "llama-cli.exe",
        ]
        for c in candidates:
            if os.path.exists(c):
                return c
        return "llama-cli"

    def __iter__(self) -> Iterator[TokenEvent]:
        cmd = [
            self._llama_cli_path,
            "-m", self._model_path,
            "-p", self._prompt,
            "--temp", str(self._temp),
            "--no-display-prompt",
        ]
        if self._n_predict > 0:
            cmd.extend(["-n", str(self._n_predict)])

        self._process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

        position = 0
        try:
            for line in self._process.stdout:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                    if "token_id" in data:
                        yield TokenEvent(
                            token_id=data["token_id"],
                            position=position,
                        )
                        position += 1
                    elif "content" in data:
                        pass
                except json.JSONDecodeError:
                    pass
        finally:
            if self._process and self._process.poll() is None:
                self._process.terminate()

    def close(self):
        if self._process and self._process.poll() is None:
            self._process.terminate()
            self._process.wait()
