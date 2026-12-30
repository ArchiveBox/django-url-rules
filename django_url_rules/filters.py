import hashlib
import re
from urllib.parse import urlparse, urlsplit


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


def _pattern_matches_url(url: str, pattern: str, presets, normalize_host=None) -> bool:
    normalized_pattern = str(pattern or "").strip()
    if not normalized_pattern:
        return False

    if normalized_pattern.startswith("preset:"):
        return matches_url_preset(url, normalized_pattern.removeprefix("preset:"), presets, normalize_host)

    if re.fullmatch(r"[\w.*:-]+", normalized_pattern):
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
    for pattern in denylist:
        if _pattern_matches_url(url, pattern, presets, normalize_host):
            return False

    if allowlist:
        return any(_pattern_matches_url(url, pattern, presets, normalize_host) for pattern in allowlist)

    return True


def matches_url_preset(url: str, key: str, presets, normalize_host=None) -> bool:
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
        if regex := rule.get("route"):
            # A long-lived catalog can precompile route expressions once.
            if not isinstance(regex, re.Pattern):
                regex = re.compile(regex["source"], re.ASCII | (re.IGNORECASE if "i" in regex["flags"] else 0))
            if not regex.search(route):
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
