# Code Guidance: Schema Architect Developers

This document provides a technical overview of the Schema Architect codebase and guidance for extending its capabilities.

## Architecture & Design

Schema Architect is designed with **SOLID** principles and a clear separation of concerns. The core workflow is managed by the `SchemaArchitect` class in `orchestrator.py`.

### 1. Data Models (`models.py`)
- **Metadata**: Stores core page information (`title`, `description`, etc.).
- **PageSignals**: A central data structure for all heuristic findings (e.g., detected phones, emails, logos).
- **GraphNode**: A type alias for `Dict[str, Any]` representing a single Schema.org entity.

### 2. Extractor Layer (`extractors.py`)
- **StructuredDataExtractor**: Parses standard schema formats (JSON-LD, Microdata, RDFa).
- **SignalExtractor**: Uses regex and DOM traversal to detect visual/textual signals.
    - **Extension Tip**: To add new signal detection (e.g., finding social proof/reviews), add a method to `SignalExtractor` and a field to `PageSignals`.

### 3. Repository Layer (`repository.py`)
- **SchemaRepository**: Handles type normalization and hierarchy checks.
    - **Tip**: It uses `schemaorg-current-https-types.csv` to know that `LocalBusiness` is a subtype of `Organization`.

### 4. Graph Builder (`graph.py`)
- **GraphBuilder**: The core logic for creating the final `@graph`. It merges extracted nodes with enriched data.
- **Node Merging**: `_deduplicate_graph` ensures that nodes with the same `@id` are merged.
- **Auto-Enrichment**: It uses `PageSignals` to add properties like `telephone`, `email`, and `address` to the `Organization` node if they are missing.

### 5. Auditor Layer (`audit.py`)
- **SchemaAuditor**: A rules engine that checks the final graph against detected signals.
- **Rule Example**: `BREADCRUMB_MISSING` is triggered if `signals.breadcrumbs` is true but no `BreadcrumbList` is in the graph.
    - **Extension Tip**: To add a new audit rule (e.g., "Review schema missing on Product page"), implement a check in `SchemaAuditor.audit`.

---

## Coding Standards

1. **Type Hinting**: All function signatures and variable declarations MUST use Python type hints.
2. **SRP (Single Responsibility Principle)**: Keep extractors, builders, and auditors in their respective modules.
3. **Immutability**: Prefer returning new dictionaries or objects rather than mutating inputs.
4. **Documentation**: Use clear docstrings for public methods.

---

## Common Development Tasks

### How to Add a New Detected Entity (e.g., FAQ)
1. In `extractors.py`: Update `_detect_faq` to find relevant DOM patterns.
2. In `models.py`: Ensure `PageSignals` has a `faq` boolean field.
3. In `audit.py`: Add a rule to check if `faq` is true but `FAQPage` is missing from the graph.
4. In `graph.py`: (Optional) Automatically generate an `FAQPage` skeleton based on detected content.

### Updating Schema.org Versions
The tool is designed to work with official Schema.org releases. To update:
1. Download the latest CSV files (e.g., `schemaorg-current-https-types.csv`) from [schema.org/docs/developers.html](https://schema.org/docs/developers.html).
2. Place them in `schema/release/<version>/`.
3. Update the default `release_dir` in `orchestrator.py` or specify it at runtime.

---

## Testing Strategy

- **Unit Tests**: Test individual extractors and builder methods in isolation.
- **Integration Tests**: Test the full `analyze_url` pipeline with mock HTML.
- **Mocking**: Use the `schema_repo` fixture (in `conftest.py`) to avoid loading large CSV files repeatedly during tests.

Run all tests with:
```bash
pytest tests/
```
