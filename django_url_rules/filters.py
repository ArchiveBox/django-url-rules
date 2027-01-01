import hashlib
import json
import re
from urllib.parse import urlparse, urlsplit

_DOMAIN_PATTERN = re.compile(r"[\w.*:-]+")


def normalize_domain(value: str) -> str:
    candidate = (value or "").strip().lower()
    if not candidate:
        return ""
    if "://" not in candidate and "/" not in candidate:
        candidate = f"https://{candidate.lstrip('.')}"
    try:
        # münchen.de and xn--mnchen-3ya.de are one domain; compare as IDNA.
        parsed = urlparse(candidate)
        hostname = parsed.hostname or ""
        if not hostname:
            return ""
        if not hostname.isascii():
            from pydantic_core import Url

            hostname = Url(f"https://{hostname}/").host
        if parsed.port:
            return f"{hostname}_{parsed.port}"
        return hostname
    except ValueError:
        return ""


def split_filter_patterns(value) -> list[str]:
    """Read rules from a list or multiline string. Return trimmed, nonempty entries in their original order with duplicates removed."""
    patterns = []
    seen = set()
    if isinstance(value, list):
        raw_values = value
    elif isinstance(value, str):
        raw_values = value.splitlines()
    else:
        raw_values = []

    for raw_value in raw_values:
        pattern = str(raw_value or "").strip()
        if not pattern or pattern in seen:
            continue
        seen.add(pattern)
        patterns.append(pattern)
    return patterns


def compile_url_patterns(value: str, flags: int = 0) -> re.Pattern:
    """Combine domain rules and regular expressions into one compiled pattern. Empty input matches nothing."""
    patterns = []
    for pattern in split_filter_patterns(value):
        # Each rule is independent. A leading (?i) is illegal after an
        # alternation and must stay scoped to the line that supplied it.
        if inline := re.match(r"^\(\?([aimsux]+)\)", pattern):
            pattern = f"(?{inline[1]}:{pattern[inline.end() :]})"
        elif _DOMAIN_PATTERN.fullmatch(pattern):
            prefix = "+" if pattern.startswith("*.") else "*"
            pattern = rf"^https?://(?:[^/?#:.]+\.){prefix}{re.escape(pattern.removeprefix('*.'))}(?::\d+)?(?:[/?#]|$)"
        patterns.append(pattern)
    return re.compile("|".join(patterns) or "(?!)", flags)


def _pattern_matches_url(url: str, pattern: str, presets, normalize_host=None) -> bool:
    normalized_pattern = str(pattern or "").strip()
    if not normalized_pattern:
        return False

    if normalized_pattern.startswith("preset:"):
        return matches_url_preset(url, normalized_pattern.removeprefix("preset:"), presets, normalize_host)

    if _DOMAIN_PATTERN.fullmatch(normalized_pattern):
        wildcard_only_subdomains = normalized_pattern.startswith("*.")
        normalized_domain = normalize_domain(
            normalized_pattern[2:] if wildcard_only_subdomains else normalized_pattern,
        )
        normalized_url_domain = normalize_domain(url)
        if not normalized_domain or not normalized_url_domain:
            return False

        pattern_host = normalized_domain.split("_", 1)[0]
        url_host = normalized_url_domain.split("_", 1)[0]

        if wildcard_only_subdomains:
            return url_host.endswith(f".{pattern_host}")

        if normalized_url_domain == normalized_domain:
            return True
        return url_host == pattern_host or url_host.endswith(f".{pattern_host}")

    try:
        return bool(re.search(normalized_pattern, url))
    except re.error:
        return False


def url_passes_compiled_filters(url: str, *, allowlist: list[str], denylist: list[str], presets=None, normalize_host=None) -> bool:
    r"""Call for each incoming URL to decide whether to keep it. Pass the saved patterns as lists, using
    `splitlines()` on the form’s cleaned strings.

    A denylist match always returns `False`. Otherwise the URL passes if the allowlist is empty or one
    of its rules matches.

    For stored patterns, `djangoproject.com` matches the domain and its subdomains. `*.djangoproject.com` matches
    only subdomains. A regular expression such as `/pull/\d+` can exclude individual GitHub pull requests.
    """
    for pattern in denylist:
        if _pattern_matches_url(url, pattern, presets, normalize_host):
            return False

    if allowlist:
        return any(_pattern_matches_url(url, pattern, presets, normalize_host) for pattern in allowlist)

    return True


def _compile_route(route):
    if isinstance(route, re.Pattern):
        return route
    return re.compile(route["source"], re.ASCII | (re.IGNORECASE if "i" in route["flags"] else 0))


def compile_url_presets(presets):
    """Prepare a preset catalog in place for repeated URL checks by converting host lists to sets and compiling route patterns."""
    for preset in presets.values():
        for rule in preset["rules"]:
            rule["hosts"] = frozenset(rule["hosts"])
            if route := rule.get("route"):
                rule["route"] = _compile_route(route)


def matches_url_preset(url: str, key: str, presets, normalize_host=None) -> bool:
    """Check a URL against the named preset’s host and route rules. An unknown preset returns `False`."""
    if not presets or key not in presets:
        return False
    try:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname:
            return False
        host = parts.hostname.removesuffix(".").encode("idna").decode("ascii")
    except ValueError:
        return False
    if normalize_host:
        host = normalize_host(host)
    route = (parts.path or "/") + ("?" + parts.query if parts.query else "") + ("#" + parts.fragment if parts.fragment else "")
    for rule in presets[key]["rules"]:
        if (regex := rule.get("route")) and not _compile_route(regex).search(route):
            continue
        hosts = rule["hosts"]
        if not hosts:
            return True
        # Walk host suffixes, not the thousands of sites in a preset. Never
        # treat a digest as a literal host or retain a cache of visited sites.
        suffix = host
        while suffix:
            if suffix in hosts and not re.fullmatch("[0-9a-f]{64}", suffix):
                return True
            if rule.get("hasHashes") and hashlib.sha256(suffix.encode()).hexdigest() in hosts:
                return True
            if not rule["subdomains"]:
                break
            suffix = suffix.partition(".")[2]
    return False


def extract_url_line(line):
    line = str(line or "").strip()
    if not line or line.startswith("#"):
        return ""
    if line.startswith("{"):
        try:
            return str(json.loads(line).get("url", "")).strip()
        except (TypeError, ValueError, json.JSONDecodeError):
            return ""
    return line


# Keep these patterns byte-for-byte identical to the browser. The checkbox
# state is inferred from the saved allowlist, including its exact escaping.
def regex_escape(text):
    escaped = ""
    for char in str(text or ""):
        escaped += f"\\{char}" if char in r".*+?^${}()|[]\\" else char
    return escaped


def generated_host_allowlist(urls):
    """Build a regular expression that allows the hosts in a multiline list of URLs."""
    seen = set()
    domains = []
    for raw_line in str(urls or "").splitlines():
        url = extract_url_line(raw_line)
        if not url:
            continue
        parsed = urlparse(url)
        domain = (parsed.hostname or "").lower()
        # URL authorities include brackets around IPv6 literals, while
        # urllib's hostname strips them; match the actual URL spelling.
        domain = f"[{domain}]" if ":" in domain else domain
        if not domain or domain in seen:
            continue
        seen.add(domain)
        domains.append(domain)
    if not domains:
        return ""
    return "^https?://(" + "|".join(regex_escape(domain) for domain in domains) + ")([:/]|$)"


def subpath_prefix(pathname):
    path = str(pathname or "/")
    while "//" in path:
        path = path.replace("//", "/")
    if not path or path == "/":
        return "/"
    if path.endswith("/"):
        return path
    last_slash = path.rfind("/")
    last_part = path[last_slash + 1 :]
    if "." in last_part:
        return path[: last_slash + 1] or "/"
    return path


def parsed_host_and_port(parsed):
    host = (parsed.hostname or "").lower()
    if not host:
        return ""
    try:
        port = parsed.port
    except ValueError:
        port = None
    return f"{host}:{port}" if port is not None else host


def generated_subpath_allowlist(urls):
    """Generate rules for the hosts and path prefixes in a multiline list of URLs."""
    seen = set()
    paths = []
    for raw_line in str(urls or "").splitlines():
        url = extract_url_line(raw_line)
        if not url:
            continue
        parsed = urlparse(url)
        domain = (parsed.hostname or "").lower()
        if domain:
            seen.add(domain)
        host = parsed_host_and_port(parsed)
        path = subpath_prefix(parsed.path)
        path_key = f"{host}{path}"
        if not host or path_key in seen:
            continue
        seen.add(path_key)
        paths.append((host, path))
    if not paths:
        return ""
    patterns = []
    for host, path in paths:
        if path == "/":
            patterns.append(f"^https?://{regex_escape(host)}([/?#]|$)")
        elif path.endswith("/"):
            patterns.append(f"^https?://{regex_escape(host)}{regex_escape(path)}")
        else:
            patterns.append(f"^https?://{regex_escape(host)}{regex_escape(path)}([/?#]|$)")
    return "\n".join(patterns)


def derive_filter_toggles(urls, allowlist):
    """Return the checkbox values for a saved allowlist by comparing it with the rules generated from the original URLs."""
    normalized_allowlist = "\n".join(split_filter_patterns(allowlist))
    if not normalized_allowlist:
        return {"same_domain_only": False, "subpaths_only": False}
    if normalized_allowlist == generated_subpath_allowlist(urls):
        return {"same_domain_only": True, "subpaths_only": True}
    if normalized_allowlist == generated_host_allowlist(urls):
        return {"same_domain_only": True, "subpaths_only": False}
    return {"same_domain_only": False, "subpaths_only": False}
