from __future__ import annotations

import json
from typing import Any

from app.config import Settings


class LLMClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.available = bool(settings.llm_enabled and settings.openai_api_key)
        self._client = None

    def _ensure_client(self):
        if not self.available:
            return None
        if self._client is None:
            try:
                from openai import OpenAI

                self._client = OpenAI(
                    api_key=self.settings.openai_api_key,
                    base_url=self.settings.openai_base_url,
                )
            except Exception:
                self.available = False
                return None
        return self._client

    def complete_text(self, system_prompt: str, user_prompt: str, temperature: float = 0.4) -> str | None:
        client = self._ensure_client()
        if client is None:
            return None
        try:
            response = client.chat.completions.create(
                model=self.settings.openai_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
            )
            return response.choices[0].message.content or ""
        except Exception:
            self.available = False
            return None

    def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any] | None:
        text = self.complete_text(system_prompt, user_prompt, temperature=0.2)
        if not text:
            return None
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            cleaned = cleaned.replace("json\n", "", 1).replace("JSON\n", "", 1)
        try:
            parsed = json.loads(cleaned)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None
