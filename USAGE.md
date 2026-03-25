# Usage Instructions: Schema Architect

Schema Architect provides several ways to analyze and improve web structured data. This guide covers common usage scenarios and output interpretation.

## Analyzing a Live URL

The most common use case is analyzing a live website to see how its schema is structured and if it has any gaps.

```bash
python main.py --source https://aztekweb.com/services/seo --domain aztekweb.com --brand Aztek
```

### Output Interpretation
The JSON response contains three sections:
1. `page_summary`: High-level metadata (title, H1, description) and confidence scores.
2. `schema_ld_json`: The final generated Schema.org `@graph`.
3. `issues_and_warnings`: Critical errors (missing nodes) and optimization suggestions (missing fields based on page content).

---

## Analyzing Local HTML Files

If you are developing a new page locally, you can analyze the `.html` file directly before deployment.

```bash
python main.py --source ./dist/index.html --domain dev.local --brand "My Brand"
```

---

## Command-Line Reference

### Core Arguments
- `--source`: (Required) The URL or file path.
- `--domain`: The domain name to use for generating `@id` identifiers. Default: `www.aztekweb.com`.
- `--brand`: The organization name. Default: `Aztek`.

### Formatting Arguments
- `--output`, `-o`: File path to save the JSON. If omitted, prints to stdout.
- `--compact`: Removes whitespace from the output JSON.
- `--pretty`: (Default) Indents the output JSON for readability.

### Logging Arguments
- `--verbose`, `-v`: Shows INFO-level logs (e.g., source being loaded).
- `--debug`: Shows detailed DEBUG-level logs (e.g., specific regex matches).

---

## Common Scenarios

### Scenario 1: Checking Organization Schema
Run the tool against your homepage. Look for the `Organization` or `LocalBusiness` node in the output.
- Check `sameAs` for social profiles.
- Check `contactPoint` for emails.
- Check `address` and `geo` for physical location accuracy.

### Scenario 2: Detecting Missing Service Schema
If you have a services page that lacks explicit `Service` schema, the tool's heuristics (`_strong_service_signals`) might automatically suggest adding it. In some cases, it will even generate a base `Service` node for you.

### Scenario 3: Auditing Blog Posts
Run the tool against a blog post. If the tool detects high word count and article metadata but no `Article` schema, it will report `ARTICLE_SCHEMA_SUGGESTED`.

---

## Automation & Pipelines

You can integrate Schema Architect into CI/CD pipelines to audit your production site's schema regularly.

```bash
# Example cron job script
python main.py --source https://example.com --output current_schema.json
if grep -q '"severity": "error"' current_schema.json; then
  echo "Critical Schema Error Detected!" | mail -s "Schema Audit Failed" dev-team@example.com
fi
```
