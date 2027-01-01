import os
import re
from pathlib import Path
from secrets import token_urlsafe

from django.test import Client
from playwright.sync_api import expect, sync_playwright

from django_url_rules.filters import (
    compile_url_patterns,
    compile_url_presets,
    derive_filter_toggles,
    normalize_domain,
    split_filter_patterns,
    url_passes_compiled_filters,
)
from django_url_rules.rule_views import compose_url_rules
from django_url_rules.widgets import URLFiltersWidget


def test_domains():
    assert normalize_domain("https://münchen.de/") == "xn--mnchen-3ya.de"
    assert split_filter_patterns("github.com\n\ngithub.com\n  wikipedia.org ") == ["github.com", "wikipedia.org"]
    assert url_passes_compiled_filters("https://docs.djangoproject.com/", allowlist=["djangoproject.com"], denylist=[])
    assert not url_passes_compiled_filters("https://djangoproject.com/", allowlist=["*.djangoproject.com"], denylist=[])
    assert not url_passes_compiled_filters(
        "https://docs.djangoproject.com/", allowlist=["*.djangoproject.com"], denylist=["docs.djangoproject.com"]
    )
    assert url_passes_compiled_filters("https://www.python.org/", allowlist=[], denylist=[])


def test_compile_url_patterns_keeps_inline_flags_on_their_own_line():
    pattern = compile_url_patterns("*.python.org\n(?i)/django/\n/PyPI/")
    assert pattern.search("https://docs.python.org/3/")
    assert not pattern.search("https://python.org/")
    assert pattern.search("https://pypi.org/project/Django/")
    assert not pattern.search("https://github.com/pypi/warehouse")
    assert not compile_url_patterns("").search("https://www.python.org/")


def test_url_presets_match_hosts_and_routes_with_deny_precedence():
    presets = {
        "django": {"rules": [{"hosts": ["djangoproject.com"], "subdomains": False, "route": re.compile("^/en/")}]},
        "admin": {"rules": [{"hosts": [], "route": {"source": "/admin/", "flags": "i"}}]},
    }

    def allowed(url):
        return url_passes_compiled_filters(
            url,
            allowlist=["preset:django"],
            denylist=["preset:admin"],
            presets=presets,
            normalize_host=lambda host: host.removeprefix("docs."),
        )

    assert allowed("https://docs.djangoproject.com/en/5.2/")
    assert not allowed("https://docs.djangoproject.com/en/5.2/ref/contrib/admin/")
    assert not allowed("https://docs.djangoproject.com/fr/5.2/")
    assert not allowed("https://www.djangoproject.com/en/5.2/")
    compile_url_presets(presets)
    assert allowed("https://docs.djangoproject.com/en/5.2/")
    assert not allowed("https://docs.djangoproject.com/en/5.2/ref/contrib/admin/")


def test_preview(admin_client, client):
    def post(**payload):
        return admin_client.post("/preview/", payload, content_type="application/json")

    assert admin_client.get("/preview/").status_code == 405
    assert Client(enforce_csrf_checks=True).post("/preview/").status_code == 403
    assert client.post("/preview/").json()["error"] == "Configuration editing requires an administrator account."
    assert post(entries="javascript:alert(1)").status_code == 400
    assert post(urls=[]).status_code == 400
    assert post(allowlist="[", denylist="preset:unknown").json()["errors"][1]["message"] == "Unknown URL preset."
    urls = "https://github.com/django\nhttps://github.com/django/django\nhttps://docs.github.com/\nhttps://github.com/"
    for mode, expected in [
        ("domain", [True, True, False, True]),
        ("subdomains", [True, True, True, True]),
        ("path", [True, False, False, False]),
        ("descendants", [True, True, False, False]),
    ]:
        rule = post(entries="github.com/django", mode=mode).json()["generated"]
        results = post(allowlist=rule, urls=urls).json()
        assert results["errors"] == []
        assert [r["allowed"] for r in results["results"]] == expected
    result = post(allowlist="github.com", default_denylist="docs.github.com", denylist="/django$", urls=urls).json()["results"]
    assert result[0]["reason"] == "denylist"
    assert result[0]["deny_matches"] == ["/django$"]
    assert result[2]["deny_matches"] == ["docs.github.com"]


def test_without_catalog():
    html = URLFiltersWidget(source_selector=None).render("rules", {"allowlist": "</textarea>"})
    assert "&lt;/textarea&gt;" in html
    assert 'class="config-rule-presets"' not in html
    assert "Test URLs" not in html
    assert "Same domain only" not in html


def test_url_filters(live_server, admin_user):
    password = token_urlsafe()
    admin_user.set_password(password)
    admin_user.save()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 880})
        assert page.goto(live_server.url).ok
        page.get_by_label("Username").fill(admin_user.username)
        page.get_by_label("Password").fill(password)
        page.get_by_role("button", name="Log in").click()
        page.locator("#id_urls").fill("https://docs.djangoproject.com/en/5.2/\nhttps://github.com/django/django")
        allow, deny = page.locator(".config-url-rules").all()
        page.get_by_label("Same domain only").check()
        allow.get_by_role("tab", name="Regex").click()
        regex = allow.locator("[data-rule-regex]")
        expect(regex).to_have_value(r"^https?://(docs\.djangoproject\.com|github\.com)([:/]|$)")
        urls = page.locator("#id_urls").input_value()
        assert derive_filter_toggles(urls, regex.input_value()) == {"same_domain_only": True, "subpaths_only": False}
        page.get_by_label("Subpaths only").check()
        expect(regex).to_have_value(r"^https?://docs\.djangoproject\.com/en/5\.2/" + "\n" + r"^https?://github\.com/django/django([/?#]|$)")
        assert derive_filter_toggles(urls, regex.input_value()) == {"same_domain_only": True, "subpaths_only": True}
        if output := os.environ.get("SCREENSHOT_DIR"):
            page.locator("html").screenshot(path=Path(output) / "subpaths.png")
        page.get_by_label("Subpaths only").uncheck()
        page.get_by_label("Same domain only").uncheck()
        expect(regex).to_have_value("")
        allow.get_by_role("tab", name="Regex").press("ArrowLeft")
        entries = allow.locator("[data-rule-entries]")
        entries.fill("*.djangoproject.com\ngithub.com/django/*")
        generated = compose_url_rules("djangoproject.com", "subdomains") + "\n" + compose_url_rules("github.com/django", "descendants")
        expect(allow.locator(".config-rule-raw")).to_have_value(generated)
        allow.get_by_role("button", name="Use defaults (2)").click()
        allow.get_by_role("button", name="Remove GitHub").click()
        deny.locator("[data-rule-entries]").fill("github.com/django/django/pulls/*")
        deny.get_by_role("switch", name="Django Forum").click()
        expect(allow.locator(".config-rule-raw")).to_have_value(generated + "\npreset:pypi")
        page.get_by_role("button", name="Validate rules").click()
        expect(page.locator("output")).to_have_text("Valid rules")
        expect(allow.get_by_role("switch", name="PyPI")).to_be_checked()
        expect(deny.get_by_role("switch", name="Django Forum")).to_be_checked()
        if output:
            page.locator("html").screenshot(path=Path(output) / "rules.png")

        deny.get_by_role("tab", name="Regex").click()
        deny.locator("[data-rule-regex]").fill("(?i)/pulls(?:/|$)")
        allow.locator("summary").click()
        allow.locator("[data-rule-urls]").fill(
            "https://docs.djangoproject.com/en/5.2/\nhttps://github.com/django/django/pulls\nhttps://pypi.org/project/Django/"
        )
        allow.get_by_role("button", name="Test URLs").click()
        expect(allow.locator(".config-rule-results strong")).to_have_text(["Included", "Excluded", "Included"])
        if output:
            page.locator("html").screenshot(path=Path(output) / "preview.png")
        page.get_by_role("button", name="Validate rules").click()
        expect(deny.get_by_role("tab", name="Normal")).to_have_attribute("aria-selected", "true")
        expect(deny.get_by_role("tab", name="Regex")).to_have_text("Regex (1)")
        deny.locator("[data-rule-entries]").fill("docs.djangoproject.com")
        deny.get_by_role("tab", name="Regex").click()
        expect(deny.locator("[data-rule-regex]")).to_have_value(
            "(?i)/pulls(?:/|$)\n" + compose_url_rules("docs.djangoproject.com", "domain")
        )
        expect(deny.get_by_role("switch", name="Django Forum")).to_be_checked()
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.locator("html").evaluate("root => root.scrollWidth <= root.clientWidth")
        deny.get_by_role("searchbox").fill("github")
        expect(deny.get_by_role("switch")).to_have_count(1)
        deny.locator("[data-rule-regex]").fill("[")
        page.get_by_role("button", name="Validate rules").click()
        expect(page.locator(".errorlist")).to_contain_text("unterminated character set")
        browser.close()


def test_url_rule_composer_uses_filter_semantics(admin_client):
    def post(**payload):
        response = admin_client.post("/preview/", payload, content_type="application/json")
        assert response.status_code == 200
        return response.json()

    # A bare domain also matches subdomains, while a literal path keeps its case.
    result = post(
        allowlist="github.com",
        denylist="/Django",
        urls="https://docs.github.com/\nhttps://github.com/Django\nhttps://github.com/django\nhttps://www.djangoproject.com/",
    )
    assert [row["allowed"] for row in result["results"]] == [True, False, True, False]
    assert result["results"][1]["reason"] == "denylist"
    assert result["results"][1]["deny_matches"] == ["/Django"]
    generated = post(entries="github.com/django", mode="path")["generated"]
    result = post(allowlist=generated, urls="https://github.com/django?tab=repositories\nhttps://github.com/Django")
    assert [row["allowed"] for row in result["results"]] == [True, False]
