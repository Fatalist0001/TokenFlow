import json
import os
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass(frozen=True)
class TokenFragment:
    token_id: int
    data: bytes


class TokenFragmentResolver(ABC):
    @abstractmethod
    def resolve(self, token_id: int) -> Optional[TokenFragment]:
        ...


class VocabularyResolver(TokenFragmentResolver):
    def __init__(self, vocab_path: Optional[str] = None):
        self._token_map: Dict[int, bytes] = {}
        if vocab_path and os.path.exists(vocab_path):
            self._load_vocab(vocab_path)

    def _load_vocab(self, path: str):
        _, ext = os.path.splitext(path)
        if ext == ".json":
            self._load_json_vocab(path)
        elif ext == ".txt":
            self._load_txt_vocab(path)

    def _load_json_vocab(self, path: str):
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list):
                for i, item in enumerate(data):
                    if isinstance(item, str):
                        self._token_map[i] = item.encode("utf-8")
                    elif isinstance(item, dict) and "content" in item:
                        self._token_map[i] = item["content"].encode("utf-8")
            elif isinstance(data, dict):
                for key, value in data.items():
                    try:
                        tid = int(key)
                        content = value if isinstance(value, str) else value.get("content", "")
                        self._token_map[tid] = content.encode("utf-8")
                    except (ValueError, TypeError):
                        pass

    def _load_txt_vocab(self, path: str):
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split(None, 1)
                if parts:
                    try:
                        tid = int(parts[0])
                        content = parts[1] if len(parts) > 1 else ""
                        self._token_map[tid] = content.encode("utf-8")
                    except ValueError:
                        pass

    def add_token(self, token_id: int, fragment: bytes):
        self._token_map[token_id] = fragment

    def resolve(self, token_id: int) -> Optional[TokenFragment]:
        data = self._token_map.get(token_id)
        if data is not None:
            return TokenFragment(token_id=token_id, data=data)
        return None
