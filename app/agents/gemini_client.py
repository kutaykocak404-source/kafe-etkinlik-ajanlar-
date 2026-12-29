"""Gemini Interactions API wrapper for Nano Banana visual generation with Mongel mascot references."""

from __future__ import annotations

import base64
import os
import uuid
from pathlib import Path
from typing import Any, Optional, Type, TypeVar

from google import genai
from pydantic import BaseModel

from app.database import IMAGES_DIR, ensure_dirs
from app.schemas import CafeSettings

T = TypeVar("T", bound=BaseModel)

# Automatic Nano Banana model step-down chain when quota/tier errors occur
NANO_BANANA_FALLBACK_CHAIN = [
    "gemini-nano-banana-3",
    "gemini-nano-banana-2.1",
    "gemini-3.1-flash-lite-image",
]


def resolve_api_key(settings: CafeSettings) -> str:
    """Resolve Gemini API key from settings first, then environment."""
    if settings.gemini_api_key and settings.gemini_api_key.strip():
        return settings.gemini_api_key.strip()
    return (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()


def _mime_for_path(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in (".jpg", ".jpeg"):
        return "image/jpeg"
    if ext == ".webp":
        return "image/webp"
    return "image/png"


class GeminiStudioClient:
    """Thin, current-SDK wrapper around google-genai Interactions API."""

    def __init__(self, api_key: str, text_model: str = "gemini-helium", image_model: str = "gemini-nano-banana-2.1"):
        self.api_key = api_key
        self.text_model = text_model
        self.image_model = image_model
        self._client = genai.Client(api_key=api_key, http_options={"timeout": 180_000})

    def run_grounded_search(
        self,
        *,
        system_instruction: str,
        prompt: str,
    ) -> tuple[str, list[dict[str, str]], list[str]]:
        """Run Gemini with live Google Search grounding and return (text, citations, queries)."""
        interaction = self._client.interactions.create(
            model=self.text_model,
            system_instruction=system_instruction,
            input=prompt,
            tools=[{"type": "google_search"}],
        )
        text = interaction.output_text or ""
        citations: list[dict[str, str]] = []
        seen_urls: set[str] = set()
        queries: list[str] = []

        for step in getattr(interaction, "steps", None) or []:
            step_type = getattr(step, "type", "")
            if step_type == "google_search_call":
                args = getattr(step, "arguments", None)
                step_queries = getattr(args, "queries", None) or []
                for q in step_queries:
                    if isinstance(q, str) and q not in queries:
                        queries.append(q)
            if step_type == "model_output" or hasattr(step, "content"):
                for part in getattr(step, "content", None) or []:
                    for ann in getattr(part, "annotations", None) or []:
                        url = getattr(ann, "url", None)
                        title = getattr(ann, "title", None) or url
                        if url and url not in seen_urls:
                            seen_urls.add(url)
                            citations.append({"title": str(title), "url": str(url)})

        return text, citations, queries

    def run_structured_json(
        self,
        *,
        system_instruction: str,
        prompt: str,
        schema_model: Type[T],
    ) -> T:
        """Run Gemini with strict JSON schema output validated by Pydantic."""
        interaction = self._client.interactions.create(
            model=self.text_model,
            system_instruction=system_instruction,
            input=prompt,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": schema_model.model_json_schema(),
            },
        )
        raw = (interaction.output_text or "").strip()
        if raw.startswith("```"):
            lines = raw.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            raw = "\n".join(lines).strip()
        return schema_model.model_validate_json(raw)

    def _build_image_input(self, prompt: str, reference_paths: Optional[list[str]] = None) -> Any:
        blocks: list[dict[str, Any]] = []
        for p_str in reference_paths or []:
            if not p_str:
                continue
            p = Path(p_str)
            if p.exists() and p.is_file():
                b64 = base64.b64encode(p.read_bytes()).decode("utf-8")
                blocks.append(
                    {
                        "type": "image",
                        "mime_type": _mime_for_path(p),
                        "data": b64,
                    }
                )
        if not blocks:
            return prompt
        blocks.append({"type": "text", "text": prompt})
        return blocks

    def _call_single_image_model(
        self,
        *,
        model_name: str,
        input_payload: Any,
        aspect_ratio: str,
        image_size: str,
    ) -> tuple[bytes, str]:
        if model_name == "gemini-nano-banana-3":
            img_client = genai.Client(
                api_key=self.api_key,
                http_options={"api_version": "v1beta", "timeout": 300_000},
            )
            interaction = img_client.interactions.create(
                model=model_name,
                input=input_payload,
                response_modalities=["image"],
                generation_config={"thinking_level": "medium"},
                response_format={
                    "type": "image",
                    "aspect_ratio": aspect_ratio,
                    "image_size": image_size,
                    "mime_type": "image/png",
                },
            )
        else:
            interaction = self._client.interactions.create(
                model=model_name,
                input=input_payload,
                response_format={
                    "type": "image",
                    "aspect_ratio": aspect_ratio,
                    "image_size": image_size,
                },
            )

        image_b64: Optional[str] = None
        mime_type = "image/png"
        out_img = getattr(interaction, "output_image", None)
        if out_img and getattr(out_img, "data", None):
            image_b64 = out_img.data
            mime_type = getattr(out_img, "mime_type", None) or "image/png"
        else:
            for step in getattr(interaction, "steps", None) or []:
                for part in getattr(step, "content", None) or []:
                    if getattr(part, "type", "") == "image" and getattr(part, "data", None):
                        image_b64 = part.data
                        mime_type = getattr(part, "mime_type", None) or "image/png"
                        break

        if not image_b64:
            raise RuntimeError(f"{model_name} görsel yanıtı boş döndü.")
        return base64.b64decode(image_b64), mime_type

    def generate_image(
        self,
        *,
        prompt: str,
        aspect_ratio: str = "4:5",
        image_size: str = "2K",
        prefix: str = "workshop",
        reference_paths: Optional[list[str]] = None,
        allow_fallback: bool = True,
    ) -> tuple[str, str]:
        """Generate an Instagram visual via Nano Banana with optional mascot references & auto model step-down.

        Returns (media_url, model_used).
        """
        ensure_dirs()
        input_payload = self._build_image_input(prompt, reference_paths)

        # Build ordered candidate list starting from preferred model, then stepping down
        candidates: list[str] = [self.image_model]
        if allow_fallback:
            for m in NANO_BANANA_FALLBACK_CHAIN:
                if m not in candidates:
                    # Only step down to lighter/more available models if preferred is higher tier
                    candidates.append(m)

        errors: list[str] = []
        for model_name in candidates:
            try:
                raw_bytes, mime_type = self._call_single_image_model(
                    model_name=model_name,
                    input_payload=input_payload,
                    aspect_ratio=aspect_ratio,
                    image_size=image_size if model_name != "gemini-3.1-flash-lite-image" else "1K",
                )
                ext = "jpg" if ("jpeg" in mime_type or "jpg" in mime_type) else "png"
                filename = f"{prefix}_{uuid.uuid4().hex[:10]}.{ext}"
                out_path: Path = IMAGES_DIR / filename
                out_path.write_bytes(raw_bytes)
                return f"/media/images/{filename}", model_name
            except Exception as exc:
                errors.append(f"{model_name}: {exc}")
                continue

        raise RuntimeError("Tüm Nano Banana API modelleri hata verdi: " + " | ".join(errors))
