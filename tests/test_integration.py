from __future__ import annotations

from pathlib import Path

from schema_architect.orchestrator import SchemaArchitect
from schema_architect.repository import SchemaRepository

from .conftest import MINIMAL_HTML, RICH_HTML


class TestSchemaArchitectIntegration:
    def test_analyze_minimal_html(self, schema_repo: SchemaRepository, tmp_path: Path) -> None:
        architect = SchemaArchitect(
            domain="example.com",
            brand_name="Test",
            schema_release_dir=tmp_path,
        )
        result = architect.analyze_url("https://example.com/test", html_content=MINIMAL_HTML)

        assert "error" not in result
        assert result["page_summary"]["url"] == "https://example.com/test"
        assert result["page_summary"]["title"] == "Test Page"
        assert result["page_summary"]["h1"] == "Test Heading"
        assert "@graph" in result["schema_ld_json"]

        graph = result["schema_ld_json"]["@graph"]
        types = {node.get("@type") for node in graph}
        assert "Organization" in types
        assert "WebSite" in types
        assert "WebPage" in types

    def test_analyze_rich_html(self, schema_repo: SchemaRepository, tmp_path: Path) -> None:
        architect = SchemaArchitect(
            domain="www.example.com",
            brand_name="Acme Corp",
            schema_release_dir=tmp_path,
        )
        result = architect.analyze_url(
            "https://www.example.com/services/seo",
            html_content=RICH_HTML,
        )

        assert "error" not in result
        summary = result["page_summary"]
        assert summary["existing_schema_found"] is True
        assert summary["language"] == "en"

        graph = result["schema_ld_json"]["@graph"]
        org = next(n for n in graph if n.get("@type") == "Organization")
        assert org["name"] == "Acme Corp"
        assert "sameAs" in org
        assert any("facebook.com" in link for link in org["sameAs"])

    def test_analyze_returns_issues(self, schema_repo: SchemaRepository, tmp_path: Path) -> None:
        architect = SchemaArchitect(
            domain="example.com",
            brand_name="Test",
            schema_release_dir=tmp_path,
        )
        result = architect.analyze_url("https://example.com/", html_content=MINIMAL_HTML)
        issues = result["issues_and_warnings"]
        assert isinstance(issues, list)

    def test_confidence_score_in_range(self, schema_repo: SchemaRepository, tmp_path: Path) -> None:
        architect = SchemaArchitect(
            domain="example.com",
            brand_name="Test",
            schema_release_dir=tmp_path,
        )
        result = architect.analyze_url("https://example.com/test", html_content=MINIMAL_HTML)
        score = result["page_summary"]["confidence_score"]
        assert 0.3 <= score <= 1.0
