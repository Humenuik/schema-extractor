# Schema Architect

**Schema Architect** is a robust Python-based CLI tool designed to analyze web pages and generate high-quality, linked [schema.org](https://schema.org) structured data in JSON-LD format.

Unlike simple extractors, Schema Architect combines **multi-format parsing**, **heuristic signal detection**, and a **semantic graph builder** to create a unified `@graph` that follows modern SEO best practices (e.g., Google's preference for linked entities over isolated blocks).

## Key Features

- **Hybrid Extraction Engine**: Parses JSON-LD, Microdata, and RDFa simultaneously, merging them into a consistent internal representation.
- **Advanced Signal Detection**: Uses heuristics and regex to identify:
    - Organization details (Logos, Phones, Emails, Social Links, Addresses, Geo-coordinates).
    - Page features (Breadcrumbs, FAQs, Videos, Search Forms).
    - Content intent (Articles vs. Product pages vs. Services).
- **Automated Graph Building**: Automatically links `Organization`, `WebSite`, and `WebPage` entities using `@id` references.
- **Smart Enrichment**: Infers missing properties (like `primaryImageOfPage` or `breadcrumb`) based on page content.
- **Semantic Audit System**: Validates the generated graph against common SEO issues and provides actionable suggestions.
- **Type Hierarchy Awareness**: Leverages official Schema.org release files for intelligent subtype matching and validation.

---

## Installation

### Prerequisites
- Python 3.12 or higher.
- A virtual environment is highly recommended.

### Setup
```bash
# Clone the repository
git clone <repository-url>
cd SchemaExtractor

# Create and activate virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Schema.org Definitions
The tool requires the `schemaorg-current-https-types.csv` file from the official Schema.org releases to perform hierarchical type checks.
Default location: `schema/release/29.3/`

---

## Usage

### Basic Command
Analyze a URL and output pretty-printed JSON-LD:
```bash
python main.py --source https://example.com
```

### Advanced Options
| Option | Description | Example |
|---|---|---|
| `--source` | URL or local `.html` file path | `--source page.html` |
| `--domain` | Set the site domain for ID generation | `--domain mydomain.com` |
| `--brand` | Set the Organization/Brand name | `--brand "Acme Corp"` |
| `--output`, `-o` | Save results to a JSON file | `-o results.json` |
| `--compact` | Disable indentation in JSON output | `--compact` |
| `--verbose`, `-v` | Enable INFO logging to stderr | `-v` |
| `--debug` | Enable DEBUG logging to stderr | `--debug` |

### Analyzing Local Files
```bash
python main.py --source ./data/sample.html --domain example.com
```

---

## Architecture Overview

Schema Architect follows a modular, pipeline-based architecture:

1. **IO Layer (`io_utils.py`)**: Fetches HTML from URLs or reads from the local filesystem.
2. **Metadata Layer (`orchestrator.py`)**: Extracts basic page metadata (title, H1, description, canonical, lang).
3. **Extraction Layer (`extractors.py`)**:
    - `StructuredDataExtractor`: Extracts existing schema from the HTML.
    - `SignalExtractor`: Scans the DOM for visual/textual cues (e.g., "Contact Us" buttons, price patterns).
4. **Repository Layer (`repository.py`)**: Provides a normalized interface to Schema.org type hierarchies.
5. **Graph Layer (`graph.py`)**: Constructs the final JSON-LD `@graph`, merging extracted nodes with enriched data and linking them via `@id`.
6. **Audit Layer (`audit.py`)**: Analyzes the final graph and signals to report warnings, errors, and optimization suggestions.

---

## Audit Codes & Severity

The tool reports issues in the `issues_and_warnings` section of the output.

| Code | Severity | Description |
|---|---|---|
| `MISSING_ORGANIZATION` | **Error** | No Organization or LocalBusiness node found. |
| `WEBSITE_PUBLISHER_MISMATCH` | **Warning** | The WebSite publisher ID does not match the Organization ID. |
| `ORG_ADDRESS_MISSING` | **Warning** | Address text found on page but not in the Schema. |
| `ARTICLE_SCHEMA_SUGGESTED` | **Info** | Heuristics suggest this is an Article, but no Article schema exists. |
| `BREADCRUMB_MISSING` | **Info** | Navigation found but no BreadcrumbList schema exists. |

---

## Development & Testing

### Running Tests
The project uses `pytest` for unit and integration testing.
```bash
pytest tests/
```

### Adding New Extractors
To add detection for a new signal (e.g., "Review" stars):
1. Add a field to the `PageSignals` dataclass in `models.py`.
2. Implement a detection method in `SignalExtractor` within `extractors.py`.
3. Update `GraphBuilder` and `SchemaAuditor` to utilize the new signal.

---

## License
[Insert License Here]

## Authors
- Aztek Team
