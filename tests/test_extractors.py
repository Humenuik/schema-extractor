from __future__ import annotations

from bs4 import BeautifulSoup

from schema_architect.extractors import SignalExtractor, StructuredDataExtractor
from schema_architect.models import Metadata
from schema_architect.repository import SchemaRepository

from .conftest import MINIMAL_HTML, RICH_HTML


class TestStructuredDataExtractor:
    def test_extract_json_ld_nodes(self, schema_repo: SchemaRepository) -> None:
        html = """<html><head>
        <script type="application/ld+json">
        {"@type": "Organization", "name": "Test"}
        </script>
        </head><body></body></html>"""
        soup = BeautifulSoup(html, "html.parser")
        extractor = StructuredDataExtractor(schema_repo)
        nodes = extractor.extract_nodes(soup)
        assert len(nodes) == 1
        assert nodes[0]["@type"] == "Organization"
        assert nodes[0]["name"] == "Test"

    def test_extract_json_ld_graph(self, schema_repo: SchemaRepository) -> None:
        html = """<html><head>
        <script type="application/ld+json">
        {"@context": "https://schema.org", "@graph": [
            {"@type": "Organization", "name": "A"},
            {"@type": "WebSite", "name": "B"}
        ]}
        </script>
        </head><body></body></html>"""
        soup = BeautifulSoup(html, "html.parser")
        extractor = StructuredDataExtractor(schema_repo)
        nodes = extractor.extract_nodes(soup)
        assert len(nodes) == 2

    def test_extract_invalid_json_ld_skipped(self, schema_repo: SchemaRepository) -> None:
        html = """<html><head>
        <script type="application/ld+json">NOT JSON</script>
        </head><body></body></html>"""
        soup = BeautifulSoup(html, "html.parser")
        extractor = StructuredDataExtractor(schema_repo)
        nodes = extractor.extract_nodes(soup)
        assert nodes == []

    def test_extract_microdata_nodes(self, schema_repo: SchemaRepository) -> None:
        html = """<html><body>
        <div itemscope itemtype="https://schema.org/Organization">
            <span itemprop="name">Test Org</span>
        </div>
        </body></html>"""
        soup = BeautifulSoup(html, "html.parser")
        extractor = StructuredDataExtractor(schema_repo)
        nodes = extractor.extract_nodes(soup)
        assert len(nodes) == 1
        assert nodes[0]["name"] == "Test Org"

    def test_filter_nodes(self, schema_repo: SchemaRepository) -> None:
        extractor = StructuredDataExtractor(schema_repo)
        nodes = [
            {"@type": "Organization", "name": "A"},
            {"@type": "Product", "name": "B"},
            {"@type": "WebSite", "name": "C"},
        ]
        filtered = extractor.filter_nodes(nodes, {"Organization", "WebSite"})
        assert len(filtered) == 2
        names = {n["name"] for n in filtered}
        assert names == {"A", "C"}


class TestSignalExtractor:
    def test_find_logo(self) -> None:
        html = '<html><body><img src="/img/logo.png" alt="Logo"></body></html>'
        soup = BeautifulSoup(html, "html.parser")
        extractor = SignalExtractor("https://example.com")
        logo = extractor._find_logo(soup)
        assert logo is not None
        assert "logo.png" in logo

    def test_find_emails(self) -> None:
        html = "<html><body><p>Contact: test@example.com</p></body></html>"
        soup = BeautifulSoup(html, "html.parser")
        extractor = SignalExtractor("https://example.com")
        emails = extractor._find_emails(soup)
        assert "test@example.com" in emails

    def test_find_social_links(self) -> None:
        html = '<html><body><a href="https://facebook.com/test">FB</a></body></html>'
        soup = BeautifulSoup(html, "html.parser")
        extractor = SignalExtractor("https://example.com")
        links = extractor._find_social_links(soup)
        assert "https://facebook.com/test" in links

    def test_find_site_search(self) -> None:
        html = '<html><body><form role="search" action="/search"><input type="search"></form></body></html>'
        soup = BeautifulSoup(html, "html.parser")
        extractor = SignalExtractor("https://example.com")
        search = extractor._find_site_search(soup)
        assert search is not None
        assert "/search" in search

    def test_detect_faq(self) -> None:
        html = '<html><body><div class="faq-section"><details><summary>Q?</summary>A.</details></div></body></html>'
        soup = BeautifulSoup(html, "html.parser")
        extractor = SignalExtractor("https://example.com")
        assert extractor._detect_faq(soup) is True

    def test_detect_video(self) -> None:
        html = '<html><body><iframe src="https://youtube.com/embed/abc"></iframe></body></html>'
        soup = BeautifulSoup(html, "html.parser")
        extractor = SignalExtractor("https://example.com")
        assert extractor._detect_video(soup) is True

    def test_extract_breadcrumbs_from_url(self) -> None:
        extractor = SignalExtractor("https://example.com")
        crumbs = extractor._breadcrumbs_from_url("https://example.com/services/seo")
        assert len(crumbs) == 3
        assert crumbs[0]["name"] == "Home"
        assert crumbs[1]["name"] == "Services"
        assert crumbs[2]["name"] == "Seo"

    def test_detect_address_full(self) -> None:
        html = "<html><body><p>123 Main Street, Springfield, IL 62704</p></body></html>"
        soup = BeautifulSoup(html, "html.parser")
        extractor = SignalExtractor("https://example.com")
        address = extractor._detect_address(soup)
        assert address is not None
        assert address["completeness"] == "full"
        assert address["data"]["postalCode"] == "62704"

    def test_extract_full_signals(self, schema_repo: SchemaRepository) -> None:
        soup = BeautifulSoup(RICH_HTML, "html.parser")
        extractor = SignalExtractor("https://www.example.com")
        metadata = Metadata(
            title="SEO Services | Acme Corp",
            h1="Search Engine Optimization",
            description="Professional SEO services to grow your business online.",
            canonical="https://www.example.com/services/seo",
            lang="en",
            has_existing_schema=True,
        )
        signals = extractor.extract(soup, metadata)
        assert signals.logo is not None
        assert signals.primary_image is not None
        assert len(signals.emails) > 0
        assert len(signals.social_links) >= 2
        assert signals.search_action is not None
