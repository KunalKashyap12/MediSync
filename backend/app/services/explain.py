"""Grounded explanations: structured facts JSON, deterministic template, and optional Gemini."""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.config import Settings
from app.core.utils import extract_numeric_tokens
from app.schemas import ExplanationFacts, ExplanationOut

logger = logging.getLogger(__name__)


def render_template_explanation(facts: ExplanationFacts) -> str:
    """Render a deterministic, hallucination-free explanation directly from facts JSON."""
    if facts.alert_type == "TRANSFER" and len(facts.affected_facilities) >= 2:
        qty = facts.metrics.get("qty", 0)
        averted = facts.metrics.get("stockout_averted_days", 0)
        return (
            f"Send {qty} units of {facts.medicine_name} from "
            f"{facts.affected_facilities[0]} to {facts.affected_facilities[1]}. "
            f"This prevents a stockout for {averted} more days."
        )
    drivers = "; ".join(facts.cause_drivers) if facts.cause_drivers else "supply-demand imbalance"
    alts = "; ".join(facts.alternatives) if facts.alternatives else "monitor daily consumption"
    return (
        f"[{facts.alert_type}] {facts.medicine_name} at {facts.facility_name}: "
        f"Drivers: {drivers}. "
        f"Recommended action: {facts.recommended_action}. "
        f"Expected impact: {facts.expected_impact}. "
        f"Alternatives: {alts}."
    )


def _collect_allowed_numbers(obj: Any, bucket: set[float]) -> None:
    """Recursively collect all numeric values (and numbers inside strings) from facts JSON."""
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        val = float(obj)
        bucket.add(val)
        bucket.add(round(val))
        bucket.add(round(val, 1))
        bucket.add(round(val, 2))
    elif isinstance(obj, str):
        for num in extract_numeric_tokens(obj):
            bucket.add(num)
            bucket.add(round(num))
            bucket.add(round(num, 1))
            bucket.add(round(num, 2))
    elif isinstance(obj, list):
        for item in obj:
            _collect_allowed_numbers(item, bucket)
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect_allowed_numbers(v, bucket)


def validate_rephrased_text(text: str, facts: ExplanationFacts) -> bool:
    """Verify every numeric figure in LLM output exists in the structured facts JSON."""
    cleaned = text.strip()
    if not cleaned or len(cleaned) < 20:
        return False

    allowed: set[float] = set()
    _collect_allowed_numbers(facts.model_dump(mode="json"), allowed)

    found_numbers = extract_numeric_tokens(cleaned)
    for num in found_numbers:
        if not any(abs(num - ref) <= 0.05 for ref in allowed):
            logger.warning("LLM output rejected due to ungrounded number: %s", num)
            return False
    return True


def _rephrase_with_gemini(facts: ExplanationFacts, settings: Settings) -> str | None:
    """Call Gemini REST API to rephrase facts JSON without adding any external facts."""
    if not settings.gemini_api_key:
        return None

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_model}:generateContent"
    )
    prompt = (
        "You are a logistics supply-chain assistant. Rephrase ONLY the JSON facts below into "
        "2-3 concise plain-English sentences for a hospital logistics coordinator. "
        "STRICT RULES: (1) Do NOT invent, round differently, or add any numbers, dates, or "
        "quantities not already in the JSON. (2) Do NOT give medical or dosage advice. "
        "(3) Keep all numbers exact.\n\n"
        f"FACTS_JSON:\n{json.dumps(facts.model_dump(mode='json'), indent=2)}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 220},
    }

    try:
        with httpx.Client(timeout=settings.gemini_timeout_seconds) as client:
            resp = client.post(
                url,
                params={"key": settings.gemini_api_key},
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
        candidates = data.get("candidates", [])
        if not candidates:
            return None
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(str(p.get("text", "")) for p in parts).strip()
        return text or None
    except Exception as exc:
        logger.warning("Gemini rephrase failed; falling back to template: %s", exc)
        return None


def build_explanation(facts: ExplanationFacts, settings: Settings) -> ExplanationOut:
    """Produce a verified explanation using Gemini (if configured and valid) or template."""
    template_text = render_template_explanation(facts)
    if settings.ai_explanations_enabled and settings.gemini_api_key:
        candidate = _rephrase_with_gemini(facts, settings)
        if candidate and validate_rephrased_text(candidate, facts):
            return ExplanationOut(
                alert_id=facts.alert_id,
                facts=facts,
                explanation_text=candidate,
                source="gemini",
                validated=True,
            )

    return ExplanationOut(
        alert_id=facts.alert_id,
        facts=facts,
        explanation_text=template_text,
        source="template",
        validated=True,
    )
