"""Lightweight Groq LLM helper (llama-3.1-8b-instant) for IEP & IDA reasoning."""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path
from typing import List, Optional


def _get_groq_key() -> str:
    env_path = Path(__file__).resolve().parents[3] / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    key = os.getenv("GROQ_API_KEY", "").strip()
    return "" if "paste_your_" in key else key


def generate_iep_recommendations(
    student_name: str,
    avg_attention: float,
    avg_engagement: float,
    dominant_emotions: str,
) -> Optional[List[str]]:
    """Generate 3 concise, parent-friendly IEP recommendations using Groq llama-3.1-8b-instant."""
    api_key = _get_groq_key()
    if not api_key:
        return None

    prompt = (
        f"You are a special education specialist. Write 3 short, practical, encouraging home/IEP "
        f"recommendations (one sentence each) for {student_name}. "
        f"Session metrics: Avg Attention={avg_attention}%, Avg Engagement={avg_engagement}%, "
        f"Emotions={dominant_emotions}. Return ONLY a JSON array of 3 strings."
    )
    payload = {
        "model": "llama-3.1-8b-instant",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.4,
        "max_tokens": 220,
    }
    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "FocusLearn/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"].strip()
            start = content.find("[")
            end = content.rfind("]")
            if start != -1 and end != -1:
                content = content[start : end + 1]
            parsed = json.loads(content)
            if isinstance(parsed, list):
                return [str(x) for x in parsed[:3]]
    except Exception:
        return None
    return None
