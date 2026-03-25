from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import requests
from bs4 import BeautifulSoup

from .audit import SchemaAuditor
from .extractors import SignalExtractor, StructuredDataExtractor
from .graph import GraphBuilder
from .models import GraphNode, Metadata, PageSignals
from .repository import SchemaRepository
from .io_utils import load_html

logger = logging.getLogger(__name__)


class SchemaArchitect:
    def __init__(self, domain: str, brand_name: str, schema_release_dir: Optional[Path] = None) -> None:
        self.domain = domain
        self.brand_name = brand_name
        self.base_url = f"https://{domain}"
        release_dir = schema_release_dir or Path("schema/release/29.3")
        self.schema_repository = SchemaRepository(release_dir)
        self.extractor = StructuredDataExtractor(self.schema_repository)
        self.signals = SignalExtractor(self.base_url)
        self.builder = GraphBuilder(self.base_url, brand_name, self.schema_repository)
        self.auditor = SchemaAuditor(self.schema_repository)

    def fetch_page(self, url: str) -> Dict[str, Any]:
        headers = {"User-Agent": "SchemaArchitectBot/1.0 (+https://aztekweb.com/bot)"}
        try:
            response = requests.get(url, headers=headers, timeout=10)
            return {"html": response.text, "status_code": response.status_code, "url": response.url}
        except Exception as exc:
            return {"error": str(exc), "status_code": 0}

    def analyze_url(self, url: str, html_content: Optional[str] = None) -> Dict[str, Any]:
        status_code = 200
        if html_content is None:
            fetch_data = self.fetch_page(url)
            if fetch_data.get("error"):
                return {"error": fetch_data["error"]}
            html_content = fetch_data["html"]
            status_code = fetch_data["status_code"]

        soup = BeautifulSoup(html_content, "html.parser")
        metadata = self._extract_metadata(soup, url)
        page_signals = self.signals.extract(soup, metadata)

        extracted_nodes = self.extractor.extract_nodes(soup)
        relevant_nodes = self.extractor.filter_nodes(
            extracted_nodes,
            {
                "WebPage",
                "WebSite",
                "Organization",
                "LocalBusiness",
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
            },
        )

        page_signals.service_signals["article_like"] = self.auditor._likely_article(
            {"description": metadata.description, "name": metadata.title}, page_signals.article_signals
        )

        schema_graph = self.builder.build(metadata, relevant_nodes, page_signals)
        issues = self.auditor.audit(schema_graph, page_signals)

        detected_types = sorted({t for node in schema_graph for t in self._node_types(node)})
        primary_type = self._primary_entity_type(schema_graph)
        confidence = self._confidence_score(schema_graph, bool(relevant_nodes), page_signals)

        return {
            "page_summary": {
                "url": url,
                "canonical_url": metadata.canonical,
                "http_status": status_code,
                "detected_page_types": detected_types,
                "primary_entity_type": primary_type,
                "title": metadata.title,
                "h1": metadata.h1,
                "description": metadata.description,
                "language": metadata.lang,
                "existing_schema_found": metadata.has_existing_schema,
                "confidence_score": confidence,
            },
            "schema_ld_json": {"@context": "https://schema.org", "@graph": schema_graph},
            "issues_and_warnings": issues,
        }

    def _extract_metadata(self, soup: BeautifulSoup, url: str) -> Metadata:
        title = soup.title.string.strip() if soup.title and soup.title.string else ""
        h1_tag = soup.find("h1")
        h1 = h1_tag.get_text(strip=True) if h1_tag else ""
        desc_tag = soup.find("meta", attrs={"name": "description"})
        description = desc_tag["content"].strip() if desc_tag and desc_tag.get("content") else ""
        canonical_tag = soup.find("link", rel="canonical")
        canonical = canonical_tag["href"] if canonical_tag and canonical_tag.get("href") else url
        lang = soup.html.get("lang", "en") if soup.html else "en"
        scripts = soup.find_all("script", type="application/ld+json")
        return Metadata(
            title=title,
            h1=h1,
            description=description,
            canonical=canonical,
            lang=lang,
            has_existing_schema=len(scripts) > 0,
        )

    def _primary_entity_type(self, graph: List[GraphNode]) -> str:
        org_node = self._find_node(graph, {"LocalBusiness", "Organization"})
        if org_node:
            org_types = self._node_types(org_node)
            return org_types[0] if org_types else "Organization"
        webpage_node = self._find_node(graph, {"WebPage"})
        if webpage_node:
            return "WebPage"
        return "WebPage"

    def _confidence_score(self, graph: List[GraphNode], has_relevant_nodes: bool, signals: PageSignals) -> float:
        score = 1.0 if has_relevant_nodes else 0.7
        org_node = self._find_node(graph, {"Organization", "LocalBusiness"})
        address_signal = signals.address
        geo_signal = signals.geo

        if address_signal and org_node and "address" not in org_node:
            score -= 0.1
        if geo_signal and org_node and "geo" not in org_node:
            score -= 0.1
        if address_signal and isinstance(address_signal, dict) and address_signal.get("completeness") == "partial":
            score -= 0.05
        return max(0.3, min(1.0, score))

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


def _configure_logging(verbose: bool = False, debug: bool = False) -> None:
    if debug:
        level = logging.DEBUG
    elif verbose:
        level = logging.INFO
    else:
        level = logging.WARNING
    logging.basicConfig(
        level=level,
        format="%(levelname)s: %(name)s: %(message)s",
        stream=sys.stderr,
    )


def run_cli() -> None:
    parser = argparse.ArgumentParser(description="Schema Architect CLI")
    parser.add_argument(
        "--source",
        required=True,
        help="URL to fetch or local HTML file path.",
    )
    parser.add_argument(
        "--domain",
        default="www.aztekweb.com",
        help="Site domain (used for IDs/publisher links).",
    )
    parser.add_argument(
        "--brand",
        default="Aztek",
        help="Brand or organization name.",
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default=None,
        help="Write JSON output to file instead of stdout.",
    )
    parser.add_argument(
        "--pretty",
        action="store_true",
        default=True,
        help="Pretty-print JSON output (default: True).",
    )
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Compact JSON output (no indentation).",
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Enable verbose (INFO-level) logging.",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug-level logging.",
    )
    args = parser.parse_args()

    _configure_logging(verbose=args.verbose, debug=args.debug)

    logger.info("Loading source: %s", args.source)
    fetch_result = load_html(args.source)
    if fetch_result.get("error"):
        raise SystemExit(f"Error loading source: {fetch_result['error']}")

    html_content = fetch_result["html"]
    effective_url = fetch_result.get("url") or args.source
    logger.info("Effective URL: %s", effective_url)

    architect = SchemaArchitect(domain=args.domain, brand_name=args.brand)
    result = architect.analyze_url(effective_url, html_content=html_content)

    indent = None if args.compact else 2
    json_output = json.dumps(result, indent=indent)

    if args.output:
        output_path = Path(args.output)
        output_path.write_text(json_output, encoding="utf-8")
        logger.info("Output written to %s", output_path)
    else:
        print(json_output)


if __name__ == "__main__":
    run_cli()
