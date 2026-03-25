from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

import requests


def load_html(source: str, user_agent: Optional[str] = None) -> Dict[str, Any]:
    """
    Load HTML from a URL or local file path.
    Returns dict with keys: html (str), status_code (int), url (str), error (optional).
    """
    ua = user_agent or "SchemaArchitectBot/1.0 (+https://aztekweb.com/bot)"
    candidate_path = Path(source)
    if candidate_path.exists():
        try:
            html = candidate_path.read_text(encoding="utf-8")
            return {"html": html, "status_code": 200, "url": str(candidate_path.resolve())}
        except Exception as exc:
            return {"error": str(exc), "status_code": 0}

    try:
        response = requests.get(source, headers={"User-Agent": ua}, timeout=10)
        return {"html": response.text, "status_code": response.status_code, "url": response.url}
    except Exception as exc:
        return {"error": str(exc), "status_code": 0}
