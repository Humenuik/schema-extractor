from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from schema_architect.repository import SchemaRepository


@pytest.fixture
def schema_repo(tmp_path: Path) -> SchemaRepository:
    """Create a minimal SchemaRepository with a small types CSV."""
    csv_file = tmp_path / "schemaorg-current-https-types.csv"
    csv_file.write_text(
        "id,label,comment,subTypeOf,enumerationtype,equivalentClass,properties,subTypes,supersedes,isPartOf\n"
        "https://schema.org/Thing,Thing,The most generic type.,,,,,,,,\n"
        "https://schema.org/Organization,Organization,An organization.,https://schema.org/Thing,,,,,,\n"
        "https://schema.org/LocalBusiness,LocalBusiness,A local business.,https://schema.org/Organization,,,,,,\n"
        "https://schema.org/WebSite,WebSite,A website.,https://schema.org/CreativeWork,,,,,,\n"
        "https://schema.org/WebPage,WebPage,A web page.,https://schema.org/CreativeWork,,,,,,\n"
        "https://schema.org/CreativeWork,CreativeWork,A creative work.,https://schema.org/Thing,,,,,,\n"
        "https://schema.org/Article,Article,An article.,https://schema.org/CreativeWork,,,,,,\n"
        "https://schema.org/BlogPosting,BlogPosting,A blog post.,https://schema.org/Article,,,,,,\n"
        "https://schema.org/NewsArticle,NewsArticle,A news article.,https://schema.org/Article,,,,,,\n"
        "https://schema.org/Product,Product,A product.,https://schema.org/Thing,,,,,,\n"
        "https://schema.org/Event,Event,An event.,https://schema.org/Thing,,,,,,\n"
        "https://schema.org/Service,Service,A service.,https://schema.org/Thing,,,,,,\n"
        "https://schema.org/BreadcrumbList,BreadcrumbList,A breadcrumb list.,https://schema.org/Thing,,,,,,\n"
        "https://schema.org/FAQPage,FAQPage,An FAQ page.,https://schema.org/WebPage,,,,,,\n"
        "https://schema.org/QAPage,QAPage,A QA page.,https://schema.org/WebPage,,,,,,\n"
        "https://schema.org/VideoObject,VideoObject,A video.,https://schema.org/CreativeWork,,,,,,\n",
        encoding="utf-8",
    )
    return SchemaRepository(tmp_path)


MINIMAL_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
    <title>Test Page</title>
    <meta name="description" content="A test description.">
    <link rel="canonical" href="https://example.com/test">
</head>
<body>
    <h1>Test Heading</h1>
    <p>Some content here.</p>
</body>
</html>"""


RICH_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
    <title>SEO Services | Acme Corp</title>
    <meta name="description" content="Professional SEO services to grow your business online.">
    <link rel="canonical" href="https://www.example.com/services/seo">
    <script type="application/ld+json">
    {
        "@context": "https://schema.org",
        "@type": "Organization",
        "@id": "https://www.example.com/#organization",
        "name": "Acme Corp",
        "url": "https://www.example.com"
    }
    </script>
</head>
<body>
    <img src="/images/logo.png" alt="Acme Logo">
    <img src="/images/hero-banner.jpg" alt="Our office">
    <h1>Search Engine Optimization</h1>
    <nav>
        <a href="https://www.example.com/">Home</a> &gt;
        <a href="https://www.example.com/services/">Services</a> &gt;
        SEO
    </nav>
    <p>Contact us at <a href="tel:+1-555-123-4567">555-123-4567</a></p>
    <p>Email: info@example.com</p>
    <a href="https://facebook.com/acme">Facebook</a>
    <a href="https://linkedin.com/company/acme">LinkedIn</a>
    <form role="search" action="/search">
        <input type="search" name="q">
    </form>
    <ul>
        <li>Keyword Research</li>
        <li>On-page SEO</li>
        <li>Link Building</li>
    </ul>
    <a href="/contact">Contact Us</a>
    <a href="/quote">Get a Quote</a>
    <a href="/schedule">Schedule Consultation</a>
    <p>We provide seo, web design, marketing, and development services.</p>
</body>
</html>"""
