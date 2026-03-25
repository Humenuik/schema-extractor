from __future__ import annotations

import json
import re
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .models import GraphNode, Metadata, PageSignals
from .repository import SchemaRepository


class StructuredDataExtractor:
    def __init__(self, schema_repository: SchemaRepository) -> None:
        self.schema_repository = schema_repository

    def extract_nodes(self, soup: BeautifulSoup) -> List[GraphNode]:
        nodes: List[GraphNode] = []
        nodes.extend(self._collect_json_ld_nodes(soup))
        nodes.extend(self._collect_microdata_nodes(soup))
        nodes.extend(self._collect_rdfa_nodes(soup))
        return nodes

    def filter_nodes(self, nodes: Iterable[GraphNode], allowed_types: Set[str]) -> List[GraphNode]:
        filtered: List[GraphNode] = []
        for node in nodes:
            node_types = self._node_types(node)
            if any(self.schema_repository.is_type_or_subtype(t, allowed_types) for t in node_types):
                filtered.append(node)
        return filtered

    def _collect_json_ld_nodes(self, soup: BeautifulSoup) -> List[GraphNode]:
        nodes: List[GraphNode] = []
        for script in soup.find_all("script", type="application/ld+json"):
            raw_text = script.string or script.get_text()
            if not raw_text:
                continue
            try:
                payload = json.loads(raw_text)
            except json.JSONDecodeError:
                continue
            nodes.extend(self._collect_nodes(payload))
        return nodes

    def _collect_microdata_nodes(self, soup: BeautifulSoup) -> List[GraphNode]:
        nodes: List[GraphNode] = []
        for item in soup.select("[itemscope]"):
            item_types = item.get("itemtype", "").split()
            normalized_types = [self.schema_repository.normalize(t) for t in item_types if t]
            node: GraphNode = {"@type": normalized_types or ["Thing"]}
            if item.get("itemid"):
                node["@id"] = item["itemid"]
            for prop_el in item.find_all(attrs={"itemprop": True}):
                if prop_el is item:
                    continue
                parent_itemscope = prop_el.find_parent(attrs={"itemscope": True})
                if parent_itemscope is not None and parent_itemscope is not item:
                    continue
                prop_names = prop_el.get("itemprop", "").split()
                value = self._property_value(prop_el)
                for prop in prop_names:
                    if not prop:
                        continue
                    if prop in node:
                        existing = node[prop]
                        if isinstance(existing, list):
                            existing.append(value)
                        else:
                            node[prop] = [existing, value]
                    else:
                        node[prop] = value
            nodes.append(node)
        return nodes

    def _collect_rdfa_nodes(self, soup: BeautifulSoup) -> List[GraphNode]:
        nodes: List[GraphNode] = []
        for element in soup.find_all(attrs={"typeof": True}):
            raw_types = element.get("typeof", "").split()
            normalized_types = [self.schema_repository.normalize(t) for t in raw_types if t]
            if not normalized_types:
                continue
            node: GraphNode = {"@type": normalized_types}
            if element.get("resource"):
                node["@id"] = element["resource"]
            for prop_el in element.find_all(attrs={"property": True}):
                if prop_el is element:
                    continue
                parent_typeof = prop_el.find_parent(attrs={"typeof": True})
                if parent_typeof is not None and parent_typeof is not element:
                    continue
                prop_names = prop_el.get("property", "").split()
                value = self._property_value(prop_el)
                for prop in prop_names:
                    if not prop:
                        continue
                    if prop in node:
                        existing = node[prop]
                        if isinstance(existing, list):
                            existing.append(value)
                        else:
                            node[prop] = [existing, value]
                    else:
                        node[prop] = value
            nodes.append(node)
        return nodes

    def _property_value(self, element: Any) -> Any:
        if element.get("content"):
            return element["content"]
        if element.name in {"a", "link"} and element.get("href"):
            return element["href"]
        if element.name in {"img", "source"} and element.get("src"):
            return element["src"]
        return element.get_text(strip=True)

    def _collect_nodes(self, payload: Any) -> List[GraphNode]:
        if isinstance(payload, dict):
            if "@graph" in payload and isinstance(payload["@graph"], list):
                return [item for item in payload["@graph"] if isinstance(item, dict)]
            return [payload]
        if isinstance(payload, list):
            nodes: List[GraphNode] = []
            for entry in payload:
                nodes.extend(self._collect_nodes(entry))
            return nodes
        return []

    def _node_types(self, node: GraphNode) -> List[str]:
        raw = node.get("@type")
        if isinstance(raw, list):
            return [self.schema_repository.normalize(t) for t in raw if t]
        if isinstance(raw, str):
            return [self.schema_repository.normalize(raw)]
        return []


class SignalExtractor:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url

    def extract(self, soup: BeautifulSoup, metadata: Metadata) -> PageSignals:
        map_present, geo = self._detect_geo(soup)
        breadcrumb_items = self._extract_breadcrumbs(metadata.canonical)
        return PageSignals(
            logo=self._find_logo(soup),
            primary_image=self._find_primary_image(soup),
            phones=self._find_phones(soup),
            emails=self._find_emails(soup),
            social_links=self._find_social_links(soup),
            search_action=self._find_site_search(soup),
            breadcrumbs=bool(breadcrumb_items),
            breadcrumb_items=breadcrumb_items,
            faq=self._detect_faq(soup),
            video=self._detect_video(soup),
            map_present=map_present,
            geo=geo,
            address=self._detect_address(soup),
            article_signals=self._detect_article_signals(soup),
            product_signals=self._detect_product_signals(soup),
            event_signals=self._detect_event_signals(soup),
            service_signals=self._detect_service_signals(soup, metadata),
        )

    def _find_logo(self, soup: BeautifulSoup) -> Optional[str]:
        for img in soup.find_all("img"):
            src = img.get("src") or ""
            alt = img.get("alt") or ""
            if "logo" in src.lower() or "logo" in alt.lower():
                return urljoin(self.base_url, src)
        return None

    def _find_phones(self, soup: BeautifulSoup) -> List[str]:
        text = soup.get_text(" ", strip=True)
        phone_matches = re.findall(r"(\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}", text)
        cleaned = {re.sub(r"\D", "", match) for match in phone_matches if match}
        return [f"+1-{num}" if len(num) == 11 and num.startswith("1") else num for num in cleaned]

    def _find_emails(self, soup: BeautifulSoup) -> List[str]:
        text = soup.get_text(" ", strip=True)
        return list({match.lower() for match in re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)})

    def _find_social_links(self, soup: BeautifulSoup) -> List[str]:
        social_domains = ("facebook.com", "instagram.com", "linkedin.com", "twitter.com", "x.com", "youtube.com")
        links = []
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"]
            if any(domain in href for domain in social_domains):
                links.append(href)
        return list(dict.fromkeys(links))

    def _find_site_search(self, soup: BeautifulSoup) -> Optional[str]:
        for form in soup.find_all("form"):
            if form.get("role") == "search" or form.find("input", attrs={"type": "search"}) or form.find(
                "input", attrs={"name": "q"}
            ):
                action = form.get("action") or ""
                return urljoin(self.base_url, action)
        return None

    def _extract_breadcrumbs(self, canonical_url: Optional[str]) -> List[Dict[str, Any]]:
        if not canonical_url:
            return []
        return self._breadcrumbs_from_url(canonical_url)

    def _breadcrumbs_from_url(self, url: str) -> List[Dict[str, Any]]:
        from urllib.parse import urlparse

        parsed = urlparse(url)
        segments = [seg for seg in parsed.path.split("/") if seg]
        if not segments:
            return []
        crumbs: List[Dict[str, Any]] = [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{parsed.scheme}://{parsed.netloc}/"}
        ]
        cumulative = ""
        position = 2
        for seg in segments:
            cumulative += f"/{seg}"
            name = seg.replace("-", " ").replace("_", " ").title()
            crumbs.append(
                {
                    "@type": "ListItem",
                    "position": position,
                    "name": name,
                    "item": f"{parsed.scheme}://{parsed.netloc}{cumulative}/",
                }
            )
            position += 1
        return crumbs

    def _detect_faq(self, soup: BeautifulSoup) -> bool:
        return bool(soup.find_all(attrs={"class": re.compile(r"faq", re.I)}) or soup.find_all("details"))

    def _detect_video(self, soup: BeautifulSoup) -> bool:
        return bool(soup.find("video") or soup.find("iframe", src=re.compile(r"(youtube|vimeo)", re.I)))

    def _detect_geo(self, soup: BeautifulSoup) -> Tuple[bool, Optional[Dict[str, str]]]:
        iframe = soup.find("iframe", src=re.compile(r"google.com/maps|maps.googleapis", re.I))
        if iframe and iframe.get("src"):
            coords = re.findall(r"@(-?\d+\.\d+),(-?\d+\.\d+)", iframe["src"])
            if coords:
                lat, lon = coords[0]
                return True, {"latitude": lat, "longitude": lon}
        meta_lat = soup.find("meta", attrs={"property": "place:location:latitude"})
        meta_lon = soup.find("meta", attrs={"property": "place:location:longitude"})
        if meta_lat and meta_lon and meta_lat.get("content") and meta_lon.get("content"):
            return True, {"latitude": meta_lat["content"], "longitude": meta_lon["content"]}
        return False, None

    def _detect_address(self, soup: BeautifulSoup) -> Optional[Dict[str, Any]]:
        text = soup.get_text(" ", strip=True)
        patterns = [
            r"(\d{2,5}\s+[A-Za-z0-9.\s]+),?\s+([A-Za-z\s]+),\s*([A-Z]{2})\s+(\d{5}(?:-\d{4})?)",
            r"([A-Za-z\s]+),\s*([A-Z]{2})\s+(\d{5}(?:-\d{4})?)",
            r"([A-Za-z\s]+),\s*([A-Z]{2})",
        ]
        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                groups = match.groups()
                components: Dict[str, Any] = {}
                parts_found: Set[str] = set()
                if len(groups) == 4:
                    street, city, region, postal = groups
                    components.update(
                        {
                            "streetAddress": street.strip(),
                            "addressLocality": city.strip(),
                            "addressRegion": region.strip(),
                            "postalCode": postal.strip(),
                        }
                    )
                    parts_found.update(components.keys())
                elif len(groups) == 3:
                    city, region, postal = groups
                    components.update(
                        {"addressLocality": city.strip(), "addressRegion": region.strip(), "postalCode": postal.strip()}
                    )
                    parts_found.update(components.keys())
                elif len(groups) == 2:
                    city, region = groups
                    components.update({"addressLocality": city.strip(), "addressRegion": region.strip()})
                    parts_found.update(components.keys())
                components["addressCountry"] = "US"
                completeness = "full" if {"streetAddress", "addressLocality", "addressRegion", "postalCode"}.issubset(
                    parts_found
                ) else "partial"
                return {"data": components, "parts_found": parts_found, "completeness": completeness}
        return None

    def _detect_article_signals(self, soup: BeautifulSoup) -> Dict[str, Any]:
        text = soup.get_text(" ", strip=True)
        paragraphs = soup.find_all("p")
        headings = soup.find_all(["h1", "h2", "h3"])
        word_count = len(text.split())
        button_ctas = soup.find_all("a", string=re.compile(r"(contact|quote|buy|get started|schedule|book)", re.I))
        form_ctas = soup.find_all("button", string=re.compile(r"(contact|quote|buy|get started|schedule|book)", re.I))
        meta_article = soup.find("meta", property="og:type", content=re.compile("article", re.I)) is not None
        author_meta = bool(soup.find("meta", attrs={"name": re.compile("author", re.I)}))
        date_meta = bool(
            soup.find("meta", attrs={"property": "article:published_time"})
            or soup.find("meta", attrs={"name": re.compile("date", re.I)})
        )
        return {
            "word_count": word_count,
            "paragraphs": len(paragraphs),
            "headings": len(headings),
            "cta_buttons": len(button_ctas) + len(form_ctas),
            "meta_article": meta_article,
            "author_meta": author_meta,
            "date_meta": date_meta,
        }

    def _detect_product_signals(self, soup: BeautifulSoup) -> Dict[str, Any]:
        text = soup.get_text(" ", strip=True)
        price_hits = re.findall(r"\$\s?\d{1,3}(?:[.,]\d{3})*(?:\.\d{2})?", text)
        cart_buttons = soup.find_all("button", string=re.compile(r"(add to cart|buy now|add to bag)", re.I))
        product_meta = soup.find("meta", property="og:type", content=re.compile("product", re.I)) is not None
        return {"price_count": len(price_hits), "cart_buttons": len(cart_buttons), "product_meta": product_meta}

    def _detect_event_signals(self, soup: BeautifulSoup) -> Dict[str, Any]:
        text = soup.get_text(" ", strip=True)
        datetime_tags = soup.find_all(attrs={"datetime": True})
        date_patterns = re.findall(
            r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4}\b",
            text,
            re.I,
        )
        time_patterns = re.findall(r"\b\d{1,2}:\d{2}\s?(?:AM|PM)\b", text, re.I)
        event_words = re.findall(r"\b(event|conference|webinar|workshop|session|register|tickets?)\b", text, re.I)
        return {
            "datetime_tags": len(datetime_tags),
            "date_strings": len(date_patterns),
            "time_strings": len(time_patterns),
            "event_words": len(event_words),
        }

    def _detect_service_signals(self, soup: BeautifulSoup, metadata: Metadata) -> Dict[str, Any]:
        url = metadata.canonical.lower()
        title = metadata.title.lower()
        h1 = metadata.h1.lower()
        text = soup.get_text(" ", strip=True).lower()
        has_service_path = "/services/" in url or "service" in url
        cta_buttons = soup.find_all(
            ["a", "button"], string=re.compile(r"(contact|quote|schedule|consultation|get started|talk|book)", re.I)
        )
        feature_bullets = soup.find_all(["ul", "ol"])
        product_meta = soup.find("meta", property="og:type", content=re.compile("product", re.I)) is not None
        price_hits = re.findall(r"\$\s?\d{1,3}(?:[.,]\d{3})*(?:\.\d{2})?", text)
        cart_buttons = soup.find_all("button", string=re.compile(r"(add to cart|buy now|add to bag)", re.I))
        service_keywords = re.findall(
            r"\b(seo|search engine optimization|web design|marketing|development|consulting|services?)\b", text
        )

        service_likelihood = 0.0
        if has_service_path:
            service_likelihood += 2.0
        if "service" in title or "service" in h1:
            service_likelihood += 1.5
        if cta_buttons:
            service_likelihood += 1.0
        if feature_bullets:
            service_likelihood += 0.5
        if service_keywords:
            service_likelihood += 1.0

        product_like = product_meta or bool(price_hits) or bool(cart_buttons)

        return {
            "service_likelihood": service_likelihood,
            "product_like": bool(product_like),
            "article_like": False,
        }

    def _find_primary_image(self, soup: BeautifulSoup) -> Optional[str]:
        for img in soup.find_all("img"):
            src = img.get("src") or ""
            alt = img.get("alt") or ""
            if not src:
                continue
            lower_src = src.lower()
            lower_alt = alt.lower()
            if "logo" in lower_src or "logo" in lower_alt:
                continue
            if any(keyword in lower_src for keyword in ("hero", "banner", "featured", "header", "office", "team")):
                return urljoin(self.base_url, src)
        return None
