from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Set

from .models import GraphNode, Metadata, PageSignals
from .repository import SchemaRepository


class GraphBuilder:
    def __init__(self, base_url: str, brand_name: str, schema_repository: SchemaRepository) -> None:
        self.base_url = base_url
        self.brand_name = brand_name
        self.schema_repository = schema_repository
        self.org_id = f"{self.base_url}/#organization"
        self.website_id = f"{self.base_url}/#website"
        self.logo_url = f"{self.base_url}/assets/aztek-new-logo.png"

    def build(self, metadata: Metadata, extracted_nodes: List[GraphNode], signals: PageSignals) -> List[GraphNode]:
        graph: List[GraphNode] = []

        org_node = self._select_node(extracted_nodes, {"LocalBusiness", "Organization"}) or self._default_org_node(
            metadata
        )
        org_node = self._enrich_org_node(org_node, signals)
        org_id = org_node.get("@id") or self.org_id
        org_node["@id"] = org_id
        graph.append(org_node)

        website_node = self._select_node(extracted_nodes, {"WebSite"}) or self._default_website_node()
        website_node = self._enrich_website_node(website_node, signals)
        website_node["@id"] = website_node.get("@id") or self.website_id
        website_node.setdefault("url", self.base_url)
        website_node.setdefault("name", self.brand_name)
        website_node.setdefault("publisher", {"@id": org_id})
        graph.append(website_node)

        webpage_node = self._select_node(extracted_nodes, {"WebPage"}) or self._default_webpage_node(metadata)
        webpage_id = webpage_node.get("@id") or f"{metadata.canonical}#webpage"
        webpage_node["@id"] = webpage_id
        webpage_node.setdefault("url", metadata.canonical)
        webpage_node.setdefault("name", metadata.title)
        webpage_node.setdefault("description", metadata.description)
        webpage_node.setdefault("inLanguage", metadata.lang)
        webpage_node.setdefault("isPartOf", {"@id": website_node["@id"]})
        webpage_node.setdefault("about", {"@id": org_id})
        if signals.breadcrumb_items:
            webpage_node.setdefault("breadcrumb", {"@id": f"{metadata.canonical}#breadcrumbs"})
        webpage_node.pop("@context", None)
        if signals.primary_image:
            webpage_node["primaryImageOfPage"] = signals.primary_image
        else:
            webpage_node.pop("primaryImageOfPage", None)
        graph.append(webpage_node)

        auxiliary_types = {
            "BreadcrumbList",
            "FAQPage",
            "QAPage",
            "Article",
            "NewsArticle",
            "BlogPosting",
            "Product",
            "Event",
            "VideoObject",
            "Service",
        }
        for node in extracted_nodes:
            if any(self.schema_repository.is_type_or_subtype(t, auxiliary_types) for t in self._node_types(node)):
                graph.append(node)

        if signals.breadcrumb_items and not self._find_node(graph, {"BreadcrumbList"}):
            graph.append(
                {
                    "@type": "BreadcrumbList",
                    "@id": f"{metadata.canonical}#breadcrumbs",
                    "itemListElement": signals.breadcrumb_items,
                }
            )

        if self._strong_service_signals(signals.service_signals) and not self._find_node(graph, {"Service"}) and not self._find_node(
            graph, {"Product"}
        ) and not self._find_node(graph, {"Article", "NewsArticle", "BlogPosting"}):
            service_id = f"{metadata.canonical}#service"
            service_name = self._normalize_service_name(metadata.h1 or metadata.title)
            service_node: GraphNode = {
                "@type": "Service",
                "@id": service_id,
                "name": service_name,
                "description": metadata.description,
                "provider": {"@id": org_id},
                "areaServed": {"@id": org_id},
                "serviceType": "Digital Marketing",
            }
            if "seo" in service_name.lower():
                service_node["sameAs"] = "https://en.wikipedia.org/wiki/Search_engine_optimization"
            webpage_node["about"] = {"@id": service_id}
            webpage_node["mainEntity"] = {"@id": service_id}
            graph.append(service_node)

        return self._deduplicate_graph(graph)

    def _default_org_node(self, metadata: Metadata) -> GraphNode:
        return {
            "@type": "Organization",
            "@id": self.org_id,
            "name": self.brand_name,
            "url": self.base_url,
            "description": metadata.description or metadata.title,
        }

    def _default_website_node(self) -> GraphNode:
        return {"@type": "WebSite", "@id": self.website_id, "url": self.base_url, "name": self.brand_name}

    def _default_webpage_node(self, metadata: Metadata) -> GraphNode:
        return {
            "@type": "WebPage",
            "@id": f"{metadata.canonical}#webpage",
            "url": metadata.canonical,
            "name": metadata.title,
            "description": metadata.description,
            "inLanguage": metadata.lang,
        }

    def _enrich_org_node(self, org_node: GraphNode, signals: PageSignals) -> GraphNode:
        node = dict(org_node)
        node["logo"] = self.logo_url
        if signals.primary_image and signals.primary_image != self.logo_url:
            node["image"] = signals.primary_image
        else:
            node.pop("image", None)
        if signals.phones:
            node.setdefault("telephone", signals.phones[0])
        if signals.emails:
            node.setdefault(
                "contactPoint",
                {"@type": "ContactPoint", "email": signals.emails[0], "contactType": "customer service"},
            )
        if signals.social_links:
            existing_same_as = node.get("sameAs", [])
            if not isinstance(existing_same_as, list):
                existing_same_as = [existing_same_as]
            node["sameAs"] = list(dict.fromkeys(existing_same_as + signals.social_links))
        if signals.address and "address" not in node:
            address_data = signals.address.get("data") if isinstance(signals.address, dict) else None
            if address_data:
                node["address"] = {"@type": "PostalAddress", **address_data}
        if signals.geo and "geo" not in node:
            node["geo"] = {"@type": "GeoCoordinates", **signals.geo}
        node.pop("potentialAction", None)
        return node

    def _enrich_website_node(self, website_node: GraphNode, signals: PageSignals) -> GraphNode:
        node = dict(website_node)
        if signals.search_action and "potentialAction" not in node:
            search_action_url = signals.search_action
            separator = "&" if "?" in search_action_url else "?"
            node["potentialAction"] = {
                "@type": "SearchAction",
                "target": f"{search_action_url}{separator}query={{search_term_string}}",
                "query-input": "required name=search_term_string",
            }
        return node

    def _select_node(self, nodes: List[GraphNode], desired_types: Set[str]) -> Optional[GraphNode]:
        for node in nodes:
            node_types = self._node_types(node)
            if any(self.schema_repository.is_type_or_subtype(t, desired_types) for t in node_types):
                return dict(node)
        return None

    def _deduplicate_graph(self, nodes: List[GraphNode]) -> List[GraphNode]:
        seen: Dict[str, GraphNode] = {}
        for node in nodes:
            node_id = node.get("@id")
            if not node_id:
                continue
            node.pop("@context", None)
            if node_id in seen:
                merged = {**seen[node_id], **node}
                seen[node_id] = {k: v for k, v in merged.items() if v not in (None, "", [])}
            else:
                seen[node_id] = node
        return list(seen.values())

    def _node_types(self, node: GraphNode) -> List[str]:
        raw = node.get("@type")
        if isinstance(raw, list):
            return [self.schema_repository.normalize(t) for t in raw if t]
        if isinstance(raw, str):
            return [self.schema_repository.normalize(raw)]
        return []

    def _find_node(self, graph: List[GraphNode], desired_types: Set[str]) -> Optional[GraphNode]:
        for node in graph:
            node_types = self._node_types(node)
            if any(self.schema_repository.is_type_or_subtype(t, desired_types) for t in node_types):
                return node
        return None

    def _strong_service_signals(self, signals: Dict[str, Any]) -> bool:
        likelihood = signals.get("service_likelihood", 0)
        product_like = signals.get("product_like", False)
        article_like = signals.get("article_like", False)
        return likelihood >= 2.5 and not product_like and not article_like

    @staticmethod
    def _normalize_service_name(name: str) -> str:
        if not name:
            return "Service"
        cleaned = name.strip()
        cleaned = re.sub(r"([a-z])([A-Z])", r"\1 \2", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned)
        if "search engine optimization" in cleaned.lower():
            cleaned = "Search Engine Optimization (SEO)"
        return cleaned
