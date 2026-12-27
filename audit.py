"""Single-document SEO facts. No JavaScript execution or crawling."""
import argparse
import json
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit
from public_html import LIMIT, fetch, hostname


def absolute(base, link):
    try:
        url = urljoin(base, link)
        parsed = urlsplit(url)
        if (parsed.scheme in ("http", "https") and parsed.hostname and
                parsed.username is None and parsed.password is None):
            return url
    except ValueError:
        pass
    return ""


def types(node):
    if isinstance(node, list):
        for x in node:
            yield from types(x)
    elif isinstance(node, dict):
        value = node.get("@type")
        for x in value if isinstance(value, list) else [value]:
            if isinstance(x, str):
                yield x[:100]
        yield from types(node.get("@graph"))


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.base = None
        self.skip = 0
        self.lang = ""
        self.meta, self.links, self.anchors = [], [], []
        self.parts, self.capture, self.values = [], None, []
        self.images = self.missing_alt = self.empty_alt = 0

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        if tag in ("template", "noscript", "svg"):
            self.skip += 1
        if self.skip:
            return
        if tag == "html":
            self.lang = a.get("lang", "")[:50]
        elif tag == "base" and "href" in a and self.base is None:
            self.base = a["href"]
        elif tag == "meta":
            self.meta.append((a.get("name", "").lower(), a.get("content", "")[:400]))
        elif tag == "link":
            self.links.append(a)
        elif tag == "a" and "href" in a:
            self.anchors.append(a)
        elif tag == "img":
            self.images += 1
            self.missing_alt += "alt" not in a
            self.empty_alt += a.get("alt") == ""
        elif tag in ("title", "h1", "h2", "h3", "h4", "h5", "h6") or tag == "script":
            self.capture = tag
            self.parts = []
            self.ld = a.get("type", "").split(";")[0].strip().lower() == "application/ld+json"

    def handle_data(self, data):
        if self.capture and not self.skip:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag in ("template", "noscript", "svg"):
            self.skip = max(0, self.skip - 1)
        elif not self.skip and self.capture == tag:
            if tag != "script" or self.ld:
                self.values.append((tag, "".join(self.parts)))
            self.capture = None


def inspect_html(html, url, headers=()):
    if len(html.encode()) > LIMIT or len(url) > 4096 or not absolute("", url):
        raise ValueError("Use up to 1 MiB of HTML and an absolute public HTTP(S) base URL")
    p = Page()
    p.feed(html)
    p.close()
    base = absolute(url, p.base or "") or url
    findings, titles, headings, structured = [], [], [], []
    invalid = 0
    for tag, text in p.values:
        if tag == "script":
            try:
                structured.extend(types(json.loads(text)))
            except (ValueError, RecursionError):
                invalid += 1
        elif tag == "title":
            titles.append(" ".join(text.split())[:300])
        else:
            headings.append([tag, " ".join(text.split())[:200]])
    canonical, languages = [], []
    for a in p.links:
        rel = a.get("rel", "").lower().split()
        href = absolute(base, a["href"])[:500] if a.get("href") else ""
        if "canonical" in rel:
            canonical.append(href)
        if "alternate" in rel and "hreflang" in a:
            languages.append([a["hreflang"][:40], href])
    robots = [(k, v) for k, v in p.meta if k in ("robots", "googlebot", "bingbot", "yandex")]
    robots += [("X-Robots-Tag", h[:400]) for h in headers[:20]]
    desc = [v for k, v in p.meta if k == "description"]
    for key, values in (("title", titles), ("description", desc), ("canonical", canonical),
                        ("h1", [v for h, v in headings if h == "h1"])):
        if len(values) != 1 or not values[0]:
            findings.append(f"review_{key}")
    levels = [int(tag[1]) for tag, _ in headings]
    if any(current > prev + 1 for prev, current in zip([0] + levels, levels)):
        findings.append("heading_level_skipped")
    if any({"none", "noindex"}.intersection(v.lower().replace(",", " ").split()) for _, v in robots):
        findings.append("check_noindex_scope")
    if invalid:
        findings.append("invalid_json_ld")
    if p.missing_alt:
        findings.append("image_missing_alt")
    counts = dict(same_host=0, other_host=0, other=0, nofollow=0)
    examples = []
    for a in p.anchors:
        href = absolute(base, a["href"])
        if not href:
            counts["other"] += 1
            continue
        same = urlsplit(href).hostname == urlsplit(url).hostname
        counts["same_host" if same else "other_host"] += 1
        counts["nofollow"] += "nofollow" in a.get("rel","").lower().split()
        if len(examples) < 10:
            examples.append(href[:300])
    return dict(url=url, lang=p.lang, titles=titles[:5], descriptions=desc[:5],
                canonical=canonical[:5], hreflang=languages[:25], robots=robots[:30],
                headings=headings[:40], heading_count=len(headings),
                images=dict(total=p.images, missing_alt=p.missing_alt, empty_alt=p.empty_alt),
                links=counts, link_examples=examples, json_ld_types=structured[:40],
                invalid_json_ld=invalid, review=findings)


def online(url, hosts):
    body, final, headers = fetch(url, hosts)
    result = inspect_html(body, final, headers)
    result["requested"] = url
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    g = cli.add_mutually_exclusive_group(required=True)
    g.add_argument("--file", type=argparse.FileType("rb"))
    g.add_argument("--url")
    cli.add_argument("--base", default="https://example.com/tea/")
    cli.add_argument("--allow-host", action="append", type=hostname, default=[])
    args = cli.parse_args()
    try:
        facts = (online(args.url, args.allow_host) if args.url else
                 inspect_html(args.file.read(LIMIT+1).decode("utf-8"), args.base))
        print(json.dumps(facts, ensure_ascii=False, indent=2))
    except ValueError as e:
        cli.error(str(e))
