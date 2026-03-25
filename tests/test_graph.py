from __future__ import annotations

from schema_architect.graph import GraphBuilder
from schema_architect.models import Metadata, PageSignals
from schema_architect.repository import SchemaRepository


def _make_metadata(**overrides: str) -> Metadata:
    defaults = {
        "title": "Test Page",
        "h1": "Test Heading",
        "description": "A test page.",
        "canonical": "https://example.com/test",
        "lang": "en",
        "has_existing_schema": False,
    }
    defaults.update(overrides)
    return Metadata(**defaults)


class TestGraphBuilder:
    def test_build_default_graph(self, schema_repo: SchemaRepository) -> None:
        builder = GraphBuilder("https://example.com", "Test Brand", schema_repo)
        metadata = _make_metadata()
        signals = PageSignals()
        graph = builder.build(metadata, [], signals)

        types = {node.get("@type") for node in graph}
        assert "Organization" in types
        assert "WebSite" in types
        assert "WebPage" in types

    def test_organization_gets_phone_and_email(self, schema_repo: SchemaRepository) -> None:
        builder = GraphBuilder("https://example.com", "Test Brand", schema_repo)
        metadata = _make_metadata()
        signals = PageSignals(phones=["+1-5551234567"], emails=["info@example.com"])
        graph = builder.build(metadata, [], signals)

        org = next(n for n in graph if n.get("@type") == "Organization")
        assert org["telephone"] == "+1-5551234567"
        assert org["contactPoint"]["email"] == "info@example.com"

    def test_website_gets_search_action(self, schema_repo: SchemaRepository) -> None:
        builder = GraphBuilder("https://example.com", "Test Brand", schema_repo)
        metadata = _make_metadata()
        signals = PageSignals(search_action="https://example.com/search")
        graph = builder.build(metadata, [], signals)

        site = next(n for n in graph if n.get("@type") == "WebSite")
        assert "potentialAction" in site
        assert site["potentialAction"]["@type"] == "SearchAction"

    def test_breadcrumbs_added_to_graph(self, schema_repo: SchemaRepository) -> None:
        builder = GraphBuilder("https://example.com", "Test Brand", schema_repo)
        metadata = _make_metadata()
        signals = PageSignals(
            breadcrumbs=True,
            breadcrumb_items=[
                {"@type": "ListItem", "position": 1, "name": "Home", "item": "https://example.com/"},
                {"@type": "ListItem", "position": 2, "name": "Test", "item": "https://example.com/test/"},
            ],
        )
        graph = builder.build(metadata, [], signals)

        crumb_node = next((n for n in graph if n.get("@type") == "BreadcrumbList"), None)
        assert crumb_node is not None
        assert len(crumb_node["itemListElement"]) == 2

    def test_deduplication_merges_by_id(self, schema_repo: SchemaRepository) -> None:
        builder = GraphBuilder("https://example.com", "Test Brand", schema_repo)
        metadata = _make_metadata()
        extracted = [
            {"@type": "Organization", "@id": "https://example.com/#organization", "name": "Extracted Org"}
        ]
        signals = PageSignals()
        graph = builder.build(metadata, extracted, signals)

        org_nodes = [n for n in graph if n.get("@type") == "Organization"]
        assert len(org_nodes) == 1
        assert org_nodes[0]["name"] == "Extracted Org"

    def test_service_node_added_for_strong_signals(self, schema_repo: SchemaRepository) -> None:
        builder = GraphBuilder("https://example.com", "Test Brand", schema_repo)
        metadata = _make_metadata(
            h1="Search Engine Optimization",
            canonical="https://example.com/services/seo",
        )
        signals = PageSignals(
            service_signals={
                "service_likelihood": 5.0,
                "product_like": False,
                "article_like": False,
            }
        )
        graph = builder.build(metadata, [], signals)

        service_node = next((n for n in graph if n.get("@type") == "Service"), None)
        assert service_node is not None
        assert "SEO" in service_node["name"]
