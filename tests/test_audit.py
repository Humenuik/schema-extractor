from __future__ import annotations

from schema_architect.audit import SchemaAuditor
from schema_architect.models import PageSignals
from schema_architect.repository import SchemaRepository


class TestSchemaAuditor:
    def test_missing_org_is_error(self, schema_repo: SchemaRepository) -> None:
        auditor = SchemaAuditor(schema_repo)
        graph = [
            {"@type": "WebSite", "@id": "#website"},
            {"@type": "WebPage", "@id": "#webpage", "isPartOf": {"@id": "#website"}},
        ]
        issues = auditor.audit(graph, PageSignals())
        codes = {i["code"] for i in issues}
        assert "MISSING_ORGANIZATION" in codes

    def test_missing_website_is_error(self, schema_repo: SchemaRepository) -> None:
        auditor = SchemaAuditor(schema_repo)
        graph = [
            {"@type": "Organization", "@id": "#org", "name": "Test"},
            {"@type": "WebPage", "@id": "#webpage"},
        ]
        issues = auditor.audit(graph, PageSignals())
        codes = {i["code"] for i in issues}
        assert "MISSING_WEBSITE" in codes

    def test_missing_webpage_is_error(self, schema_repo: SchemaRepository) -> None:
        auditor = SchemaAuditor(schema_repo)
        graph = [
            {"@type": "Organization", "@id": "#org", "name": "Test"},
            {"@type": "WebSite", "@id": "#website", "publisher": {"@id": "#org"}},
        ]
        issues = auditor.audit(graph, PageSignals())
        codes = {i["code"] for i in issues}
        assert "MISSING_WEBPAGE" in codes

    def test_clean_graph_no_errors(self, schema_repo: SchemaRepository) -> None:
        auditor = SchemaAuditor(schema_repo)
        graph = [
            {"@type": "Organization", "@id": "#org", "name": "Test"},
            {"@type": "WebSite", "@id": "#website", "publisher": {"@id": "#org"}},
            {
                "@type": "WebPage",
                "@id": "#webpage",
                "isPartOf": {"@id": "#website"},
                "about": {"@id": "#org"},
                "name": "Test",
                "description": "Test desc",
            },
        ]
        issues = auditor.audit(graph, PageSignals())
        error_issues = [i for i in issues if i["severity"] == "error"]
        assert len(error_issues) == 0

    def test_publisher_mismatch_warning(self, schema_repo: SchemaRepository) -> None:
        auditor = SchemaAuditor(schema_repo)
        graph = [
            {"@type": "Organization", "@id": "#org", "name": "Test"},
            {"@type": "WebSite", "@id": "#website", "publisher": {"@id": "#wrong"}},
            {"@type": "WebPage", "@id": "#webpage", "isPartOf": {"@id": "#website"}, "about": {"@id": "#org"}},
        ]
        issues = auditor.audit(graph, PageSignals())
        codes = {i["code"] for i in issues}
        assert "WEBSITE_PUBLISHER_MISMATCH" in codes

    def test_social_links_not_in_sameas(self, schema_repo: SchemaRepository) -> None:
        auditor = SchemaAuditor(schema_repo)
        graph = [
            {"@type": "Organization", "@id": "#org", "name": "Test"},
            {"@type": "WebSite", "@id": "#website", "publisher": {"@id": "#org"}},
            {"@type": "WebPage", "@id": "#webpage", "isPartOf": {"@id": "#website"}, "about": {"@id": "#org"}},
        ]
        signals = PageSignals(social_links=["https://facebook.com/test"])
        issues = auditor.audit(graph, signals)
        codes = {i["code"] for i in issues}
        assert "ORG_SAME_AS_INCOMPLETE" in codes

    def test_likely_article_detection(self, schema_repo: SchemaRepository) -> None:
        auditor = SchemaAuditor(schema_repo)
        webpage = {"name": "A really interesting blog post title here", "description": "x" * 200}
        signals = {
            "word_count": 1200,
            "paragraphs": 10,
            "headings": 4,
            "cta_buttons": 1,
            "meta_article": True,
            "author_meta": True,
            "date_meta": True,
        }
        assert auditor._likely_article(webpage, signals) is True

    def test_landing_page_not_article(self, schema_repo: SchemaRepository) -> None:
        auditor = SchemaAuditor(schema_repo)
        webpage = {"name": "Services", "description": "Our services."}
        signals = {
            "word_count": 300,
            "paragraphs": 3,
            "headings": 2,
            "cta_buttons": 5,
            "meta_article": False,
            "author_meta": False,
            "date_meta": False,
        }
        assert auditor._likely_article(webpage, signals) is False
