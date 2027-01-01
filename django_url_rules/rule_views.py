"""Stateless helpers for composing and previewing the URL rules."""

import json
import re
from urllib.parse import urlsplit

from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST

from .filters import _DOMAIN_PATTERN, _pattern_matches_url, split_filter_patterns


def compose_url_rules(entries: str, mode: str) -> str:
    """Convert one domain or HTTP URL per line to regular expressions. Choose `domain`, `subdomains`, `path`
    or `descendants` for `mode`.
    """
    if mode not in {"domain", "subdomains", "path", "descendants"}:
        raise ValueError("Choose a domain or path match.")
    patterns = []
    for entry in split_filter_patterns(entries):
        parsed = urlsplit(entry if "://" in entry else f"https://{entry}")
        hostname = parsed.hostname or ""
        if parsed.scheme not in {"http", "https"} or not hostname or re.search(r"[\s/?#@]", hostname) or parsed.username is not None:
            raise ValueError(f"Enter a domain or HTTP URL: {entry}")
        # Accessing .port validates its range and rejects nonnumeric port values.
        port = parsed.port
        hostname = hostname.encode("idna").decode("ascii")
        if ":" in hostname:
            if mode == "subdomains":
                raise ValueError("IP addresses do not have subdomains.")
            hostname = f"[{hostname}]"
        host_pattern = re.escape(hostname)
        if mode == "subdomains":
            host_pattern = r"(?:[a-z0-9-]+\.)*" + host_pattern
        # HTTP schemes and hosts are case insensitive; URL paths are not.
        authority = f"(?i:^https?://{host_pattern})" + (f":{port}" if port is not None else r"(?::[0-9]+)?")
        if mode in {"domain", "subdomains"}:
            pattern = authority + r"(?:[/?#]|$)"
        elif mode == "path":
            path_pattern = r"/?" if parsed.path in {"", "/"} else re.escape(parsed.path)
            pattern = authority + path_pattern + r"(?:[?#]|$)"
        else:
            path = (parsed.path or "/").rstrip("/")
            pattern = authority + re.escape(path) + r"(?:[/?#]|$)"
        if pattern not in patterns:
            patterns.append(pattern)
    if not patterns:
        raise ValueError("Enter at least one domain or URL.")
    return "\n".join(patterns)


def url_rule_errors(allowlist, denylist, *, presets=None) -> list[dict[str, str]]:
    """Return a list of unknown presets and invalid regular expressions, each with its field, pattern and error message."""
    errors = []
    for field, value in (("allowlist", allowlist), ("denylist", denylist)):
        for pattern in split_filter_patterns(value):
            if pattern.startswith("preset:"):
                if pattern.removeprefix("preset:") not in (presets or {}):
                    errors.append({"field": field, "pattern": pattern, "message": "Unknown URL preset."})
                continue
            # Bare domains and *.domain have their own branch in the matcher.
            if _DOMAIN_PATTERN.fullmatch(pattern):
                continue
            try:
                re.compile(pattern)
            except re.error as error:
                errors.append({"field": field, "pattern": pattern, "message": str(error)})
    return errors


@never_cache
@csrf_protect
@require_POST
def url_rules_preview(request, *, presets=None, default_denylist="", get_denylist=None, normalize_host=None):
    """Register this Django view at the widget’s `preview_url`. Active superusers can test rules before saving them.

    The widget posts URLs and draft patterns as JSON. The view returns each decision, the matching rules
    and any errors without visiting the URLs or writing to the database.

    Supply `default_denylist` to include existing exclusions in the preview. Use `get_denylist` to choose
    exclusions from the submitted settings.
    """
    # Only administrators can submit arbitrary regexes for server-side evaluation.
    user = request.user
    if not (user.is_authenticated and user.is_active and user.is_superuser):
        return JsonResponse({"error": "Configuration editing requires an administrator account."}, status=403)
    try:
        payload = json.loads(request.body)
        if not isinstance(payload, dict):
            raise TypeError("Expected an object.")
        for key in ("entries", "mode", "allowlist", "denylist", "default_denylist", "urls"):
            if key in payload and not isinstance(payload[key], str):
                raise TypeError(f"{key} must be text.")
        if "entries" in payload:
            return JsonResponse({"generated": compose_url_rules(payload["entries"], payload.get("mode", "domain"))})
        if get_denylist:
            denylist = get_denylist(payload)
        else:
            defaults = payload.get("default_denylist", default_denylist)
            denylist = split_filter_patterns(defaults) + split_filter_patterns(payload.get("denylist", ""))
    except (ValueError, TypeError) as error:
        return JsonResponse({"error": str(error)}, status=400)

    allowlist = split_filter_patterns(payload.get("allowlist", ""))
    errors = url_rule_errors(allowlist, denylist, presets=presets)
    results = []
    for url in split_filter_patterns(payload.get("urls", "")):
        allow_matches = [pattern for pattern in allowlist if _pattern_matches_url(url, pattern, presets, normalize_host)]
        deny_matches = [pattern for pattern in denylist if _pattern_matches_url(url, pattern, presets, normalize_host)]
        # The matching lists already contain the decision. Re-running every
        # expression here would double the work on every live preview.
        allowed = not deny_matches and (not allowlist or bool(allow_matches))
        results.append(
            {
                "url": url,
                "allowed": allowed,
                "reason": "denylist"
                if deny_matches
                else "allowlist"
                if allow_matches
                else "not_allowlisted"
                if allowlist
                else "unrestricted",
                "allow_matches": allow_matches,
                "deny_matches": deny_matches,
            },
        )
    return JsonResponse({"results": results, "errors": errors})
