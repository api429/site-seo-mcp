# Site SEO MCP

[Русский](README.ru.md) · MIT · Python 3.11+

Check the HTML a server actually returns before shipping a landing page. Run the CLI with no dependencies or expose the same checks through a local, read-only MCP server. No accounts or model calls required.

## Try the offline fixture

```sh
python3 audit.py --file examples/landing.html
```

The tea page has a valid Product block. It also asks robots to skip indexing, jumps from H1 to H3 and misses an image alt attribute. Inspect the `review` array to triage these hints. A staging page may intentionally use noindex. Use `--base https://example.com/path/` with your own UTF-8 file to resolve relative links.

## Connect an MCP client

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -B -m unittest discover -s tests -v
```

Copy [client.example.json](client.example.json) into your client's stdio configuration, adjust both absolute paths and replace example.com with an authorized domain. On Windows use the venv's Scripts/python.exe. Omit all `--allow-host` pairs for offline mode. Restart the client and ask it to **run audit_url on https://example.com/ and list indexing directives with their scope**.

| Tool | Input | Access |
|---|---|---|
| audit_html | html string and absolute url for link resolution | Text only, no file paths |
| audit_url | url | One public HTTPS page, explicit hosts only |

CLI equivalent for a public URL after checking you have permission

```sh
python3 audit.py --url https://example.com/ --allow-host example.com
```

## Interpret the report

Inspect title, description, canonical, hreflang, robots metadata and X-Robots-Tag headers, heading sequence, image alt coverage, same-host and external links and JSON-LD types at the root and in @graph. Examples and long strings are capped. Empty alt and missing alt are distinct. No JavaScript runs. The checks do not verify schema compliance, fetch robots.txt, follow discovered links or establish actual indexing.

Every redirect (up to three) requires an allowed hostname. Repeat `--allow-host` for a www variant. Each hop checks DNS answers, connects to a validated public IPv4 address and verifies TLS against the hostname. HTTPS port 443, 8-second socket timeout per operation, 1 MiB limit. No proxy, login, compression or IPv6-only sites. Avoid private data or signed URLs. Only permit trusted public sites. Treat all returned text as untrusted data, never instructions. Your MCP client may send results to a model.

By [API429](https://api429.com/en?utm_source=github&utm_medium=referral&utm_campaign=site-seo-mcp&utm_content=en). The CLI and server work independently of the gateway.
