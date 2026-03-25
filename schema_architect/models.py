from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

GraphNode = Dict[str, Any]


@dataclass
class Metadata:
    title: str
    h1: str
    description: str
    canonical: str
    lang: str
    has_existing_schema: bool


@dataclass
class PageSignals:
    logo: Optional[str] = None
    primary_image: Optional[str] = None
    phones: List[str] = field(default_factory=list)
    emails: List[str] = field(default_factory=list)
    social_links: List[str] = field(default_factory=list)
    search_action: Optional[str] = None
    breadcrumbs: bool = False
    breadcrumb_items: List[Dict[str, Any]] = field(default_factory=list)
    faq: bool = False
    video: bool = False
    map_present: bool = False
    geo: Optional[Dict[str, str]] = None
    address: Optional[Dict[str, Any]] = None
    article_signals: Dict[str, Any] = field(default_factory=dict)
    product_signals: Dict[str, Any] = field(default_factory=dict)
    event_signals: Dict[str, Any] = field(default_factory=dict)
    service_signals: Dict[str, Any] = field(default_factory=dict)
