from __future__ import annotations

from typing import Any, Dict, List, Optional, Set

from .models import GraphNode, PageSignals
from .repository import SchemaRepository


class SchemaAuditor:
    def __init__(self, schema_repository: SchemaRepository) -> None:
        self.schema_repository = schema_repository

    def audit(self, graph: List[GraphNode], signals: PageSignals) -> List[Dict[str, str]]:
        issues: List[Dict[str, str]] = []
        org_node = self._find_node(graph, {"Organization", "LocalBusiness"})
        website_node = self._find_node(graph, {"WebSite"})
        webpage_node = self._find_node(graph, {"WebPage"})
        product_signals = signals.product_signals
        event_signals = signals.event_signals
        service_signals = signals.service_signals

        if not org_node:
            issues.append(
                {
                    "severity": "error",
                    "code": "MISSING_ORGANIZATION",
                    "message": "No Organization or LocalBusiness node detected.",
                    "suggested_fix": "Add an Organization or LocalBusiness with @id for publisher/about links.",
                }
            )
        if not website_node:
            issues.append(
                {
                    "severity": "error",
                    "code": "MISSING_WEBSITE",
                    "message": "No WebSite node detected.",
                    "suggested_fix": "Add a WebSite node that references the Organization/LocalBusiness as publisher.",
                }
            )
        if not webpage_node:
            issues.append(
                {
                    "severity": "error",
                    "code": "MISSING_WEBPAGE",
                    "message": "No WebPage node detected.",
                    "suggested_fix": "Add a WebPage node for the current URL with isPartOf pointing to WebSite.",
                }
            )

        if org_node and not org_node.get("name"):
            issues.append(
                {
                    "severity": "warning",
                    "code": "ORG_NAME_MISSING",
                    "message": "Organization/LocalBusiness node is missing a name.",
                    "suggested_fix": "Provide a name property on the Organization/LocalBusiness.",
                }
            )

        if website_node and org_node:
            publisher = website_node.get("publisher", {})
            publisher_id = publisher.get("@id") if isinstance(publisher, dict) else None
            if publisher_id != org_node.get("@id"):
                issues.append(
                    {
                        "severity": "warning",
                        "code": "WEBSITE_PUBLISHER_MISMATCH",
                        "message": "WebSite.publisher should reference the Organization/LocalBusiness node.",
                        "suggested_fix": "Set WebSite.publisher.@id to the Organization/LocalBusiness @id.",
                    }
                )

        if webpage_node:
            if website_node:
                is_part_of = webpage_node.get("isPartOf", {})
                website_id = website_node.get("@id")
                is_part_of_id = is_part_of.get("@id") if isinstance(is_part_of, dict) else None
                if is_part_of_id != website_id:
                    issues.append(
                        {
                            "severity": "warning",
                            "code": "WEBPAGE_NOT_PART_OF_WEBSITE",
                            "message": "WebPage.isPartOf should reference the WebSite node.",
                            "suggested_fix": "Set WebPage.isPartOf.@id to the WebSite @id.",
                        }
                    )
            if org_node:
                about = webpage_node.get("about", {})
                about_id = about.get("@id") if isinstance(about, dict) else None
                if about_id != org_node.get("@id") and not self._find_node(graph, {"Service"}):
                    issues.append(
                        {
                            "severity": "info",
                            "code": "WEBPAGE_ABOUT_UNLINKED",
                            "message": "WebPage.about should reference the Organization/LocalBusiness node.",
                            "suggested_fix": "Set WebPage.about.@id to the Organization/LocalBusiness @id.",
                        }
                    )

        address_signal = signals.address
        if address_signal:
            address_data = address_signal.get("data") if isinstance(address_signal, dict) else None
            completeness = address_signal.get("completeness") if isinstance(address_signal, dict) else None
            org_address = org_node.get("address") if org_node else None
            if address_data and org_node and "address" not in org_node:
                issues.append(
                    {
                        "severity": "warning" if completeness == "partial" else "info",
                        "code": "ORG_ADDRESS_MISSING",
                        "message": "Address detected in page text but not present on Organization/LocalBusiness.",
                        "suggested_fix": "Add PostalAddress with detected fields; complete missing fields if partial.",
                    }
                )
            if completeness == "partial" and (not org_address or not self._address_complete(org_address)):
                issues.append(
                    {
                        "severity": "info",
                        "code": "ADDRESS_PARTIAL",
                        "message": "Only a partial address could be parsed from the page.",
                        "suggested_fix": "Ensure full street, city, region, and postal code are present in visible text and schema.",
                    }
                )

        if signals.logo and org_node and "logo" not in org_node:
            issues.append(
                {
                    "severity": "info",
                    "code": "ORG_LOGO_MISSING",
                    "message": "Detected a logo image but Organization/LocalBusiness lacks logo/image.",
                    "suggested_fix": "Add logo and image pointing to the detected logo URL.",
                }
            )

        if signals.phones and org_node and not org_node.get("telephone"):
            issues.append(
                {
                    "severity": "info",
                    "code": "ORG_PHONE_MISSING",
                    "message": "Phone number found in page text but not present on Organization/LocalBusiness.",
                    "suggested_fix": "Populate telephone on Organization/LocalBusiness.",
                }
            )

        if signals.emails and org_node:
            contact_point = org_node.get("contactPoint", {})
            has_email = False
            if isinstance(contact_point, dict):
                has_email = bool(contact_point.get("email"))
            elif isinstance(contact_point, list):
                has_email = any(isinstance(item, dict) and item.get("email") for item in contact_point)
            if not has_email:
                issues.append(
                    {
                        "severity": "info",
                        "code": "ORG_EMAIL_MISSING",
                        "message": "Email detected but Organization/LocalBusiness contactPoint lacks email.",
                        "suggested_fix": "Add a ContactPoint with email for customer service.",
                    }
                )

        if signals.social_links and org_node:
            existing = org_node.get("sameAs", [])
            if not isinstance(existing, list):
                existing = [existing]
            missing_social = [link for link in signals.social_links if link not in existing]
            if missing_social:
                issues.append(
                    {
                        "severity": "info",
                        "code": "ORG_SAME_AS_INCOMPLETE",
                        "message": "Social profiles detected that are not linked in Organization.sameAs.",
                        "suggested_fix": "Add detected social profile URLs to sameAs.",
                    }
                )

        if signals.search_action and website_node and "potentialAction" not in website_node:
            issues.append(
                {
                    "severity": "info",
                    "code": "SEARCH_ACTION_MISSING",
                    "message": "Site search form detected but WebSite lacks SearchAction.",
                    "suggested_fix": "Add a SearchAction with the detected search form action URL.",
                }
            )

        if signals.breadcrumbs and not self._find_node(graph, {"BreadcrumbList"}):
            issues.append(
                {
                    "severity": "info",
                    "code": "BREADCRUMB_MISSING",
                    "message": "Breadcrumb navigation detected but BreadcrumbList schema is missing.",
                    "suggested_fix": "Add a BreadcrumbList with ListItems pointing to the navigational trail.",
                }
            )

        if signals.faq and not self._find_node(graph, {"FAQPage", "QAPage"}):
            issues.append(
                {
                    "severity": "info",
                    "code": "FAQ_MISSING",
                    "message": "FAQ-like content detected but FAQPage/QAPage schema is missing.",
                    "suggested_fix": "Add an FAQPage with mainEntity Question/Answer pairs.",
                }
            )

        if signals.video and not self._find_node(graph, {"VideoObject"}):
            issues.append(
                {
                    "severity": "info",
                    "code": "VIDEO_SCHEMA_MISSING",
                    "message": "Video detected but no VideoObject schema present.",
                    "suggested_fix": "Add VideoObject with name, description, thumbnailUrl, uploadDate, and contentUrl/embedUrl.",
                }
            )

        if signals.map_present and org_node and not org_node.get("geo"):
            issues.append(
                {
                    "severity": "info",
                    "code": "GEO_MISSING",
                    "message": "Map detected but Organization/LocalBusiness lacks geo coordinates.",
                    "suggested_fix": "Add geo.latitude and geo.longitude from the embedded map.",
                }
            )

        if signals.geo and org_node:
            geo = org_node.get("geo")
            if not geo or not (isinstance(geo, dict) and geo.get("latitude") and geo.get("longitude")):
                issues.append(
                    {
                        "severity": "info",
                        "code": "GEO_COORDS_AVAILABLE",
                        "message": "Geo coordinates found on page that are not reflected in schema.",
                        "suggested_fix": "Add geo with latitude/longitude to Organization/LocalBusiness.",
                    }
                )

        if webpage_node and not self._find_node(graph, {"Article", "NewsArticle", "BlogPosting"}) and self._likely_article(
            webpage_node, signals.article_signals
        ):
            issues.append(
                {
                    "severity": "info",
                    "code": "ARTICLE_SCHEMA_SUGGESTED",
                    "message": "Page appears to be long-form content but has no Article/BlogPosting schema.",
                    "suggested_fix": "Add Article or BlogPosting with headline, datePublished, and author.",
                }
            )

        if self._strong_product_signals(product_signals) and not self._find_node(graph, {"Product"}):
            issues.append(
                {
                    "severity": "info",
                    "code": "PRODUCT_SCHEMA_SUGGESTED",
                    "message": "Product-like signals detected but no Product schema present.",
                    "suggested_fix": "Add Product with name, description, brand, offers (price/currency), and image.",
                }
            )

        if self._strong_event_signals(event_signals) and not self._find_node(graph, {"Event"}):
            issues.append(
                {
                    "severity": "info",
                    "code": "EVENT_SCHEMA_SUGGESTED",
                    "message": "Event-like signals detected but no Event schema present.",
                    "suggested_fix": "Add Event with name, startDate, location (Place/PostalAddress), and offers for tickets if applicable.",
                }
            )

        if self._strong_service_signals(service_signals) and not self._find_node(graph, {"Service"}) and not product_signals.get(
            "product_meta"
        ):
            issues.append(
                {
                    "severity": "info",
                    "code": "SERVICE_SCHEMA_SUGGESTED",
                    "message": "Service-like signals detected but no Service schema present.",
                    "suggested_fix": "Add Service linked as WebPage.mainEntity/about, with provider pointing to Organization/LocalBusiness.",
                }
            )

        return issues

    def _strong_product_signals(self, signals: Dict[str, Any]) -> bool:
        price_count = signals.get("price_count", 0)
        cart_buttons = signals.get("cart_buttons", 0)
        product_meta = signals.get("product_meta", False)
        return (price_count >= 1 and cart_buttons >= 1) or product_meta or price_count > 2

    def _strong_event_signals(self, signals: Dict[str, Any]) -> bool:
        datetime_tags = signals.get("datetime_tags", 0)
        date_strings = signals.get("date_strings", 0)
        event_words = signals.get("event_words", 0)
        time_strings = signals.get("time_strings", 0)
        return event_words > 0 and ((datetime_tags + date_strings) > 0 or time_strings > 0)

    def _strong_service_signals(self, signals: Dict[str, Any]) -> bool:
        likelihood = signals.get("service_likelihood", 0)
        product_like = signals.get("product_like", False)
        article_like = signals.get("article_like", False)
        return likelihood >= 2.5 and not product_like and not article_like

    def _address_complete(self, address: Any) -> bool:
        if not isinstance(address, dict):
            return False
        required = {"streetAddress", "addressLocality", "addressRegion", "postalCode"}
        return required.issubset({k for k, v in address.items() if v})

    def _likely_article(self, webpage_node: GraphNode, signals: Dict[str, Any]) -> bool:
        description = webpage_node.get("description", "") or ""
        name = webpage_node.get("name", "") or ""
        word_count = signals.get("word_count", 0)
        paragraphs = signals.get("paragraphs", 0)
        headings = signals.get("headings", 0)
        cta_buttons = signals.get("cta_buttons", 0)
        meta_article = signals.get("meta_article", False)
        author_meta = signals.get("author_meta", False)
        date_meta = signals.get("date_meta", False)

        long_form = word_count > 800 and paragraphs > 5 and headings > 2
        has_article_meta = meta_article or (author_meta and date_meta)
        landing_like = cta_buttons >= 4 or (headings <= 2 and paragraphs <= 4)

        if landing_like:
            return False
        if has_article_meta and word_count > 500:
            return True
        if long_form and len(description) > 160 and len(name) > 30 and cta_buttons <= 2:
            return True
        return False

    def _find_node(self, graph: List[GraphNode], desired_types: Set[str]) -> Optional[GraphNode]:
        for node in graph:
            node_types = self._node_types(node)
            if any(self.schema_repository.is_type_or_subtype(t, desired_types) for t in node_types):
                return node
        return None

    def _node_types(self, node: GraphNode) -> List[str]:
        raw = node.get("@type")
        if isinstance(raw, list):
            return [self.schema_repository.normalize(t) for t in raw if t]
        if isinstance(raw, str):
            return [self.schema_repository.normalize(raw)]
        return []
