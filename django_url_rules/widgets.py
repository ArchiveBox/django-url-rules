import re
from typing import ClassVar

from django import forms


class URLFiltersWidget(forms.Widget):
    """Use this widget on a `URLFiltersField` to let users generate rules from a text box of URLs.

    Point `source_selector` at the text box. The browser updates the allowlist when the user changes the
    URL selection. Set `auto_update_allowlist=False` to manage the patterns separately. `collapse_patterns=True`
    puts both editors behind a **URL filters** disclosure.

    Set `preview_url` for **Test URLs** and `catalog_url` for searchable presets.
    """

    template_name = "django_url_rules/url_filters.html"

    allowlist_label = "Limit to"
    toggles = ("same_domain_only", "subpaths_only")

    class Media:
        css: ClassVar = {"all": ["django_url_rules/url-rules.css"]}
        js: ClassVar = ["django_url_rules/patterns.js", "django_url_rules/url-rules.js"]

    def __init__(
        self,
        attrs=None,
        *,
        source_selector=None,
        auto_update_allowlist=True,
        collapse_patterns=False,
        preview_url=None,
        catalog_url=None,
    ):
        self.source_selector = source_selector
        self.auto_update_allowlist = auto_update_allowlist
        self.collapse_patterns = collapse_patterns
        self.preview_url = preview_url
        self.catalog_url = catalog_url
        super().__init__(attrs)

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        value = value if isinstance(value, dict) else {}
        widget_id = re.sub(r"[^A-Za-z0-9_]", "_", str(context["widget"]["attrs"].get("id", name))) or name
        labels = {"allowlist": self.allowlist_label, "denylist": "Always exclude"}
        context.update(
            widget_id=widget_id,
            source_selector=self.source_selector if self.auto_update_allowlist else None,
            collapse_patterns=self.collapse_patterns,
            preview_url=self.preview_url,
            catalog_url=self.catalog_url,
            show_toggles=bool(self.source_selector),
            **{key: value.get(key) for key in self.toggles},
            fields=[
                {
                    "key": f"URL_{key.upper()}",
                    "default_denylist": value.get("default_denylist"),
                    "label": label,
                    "input_name": f"{name}_{key}",
                    "input_id": f"{widget_id}_{key}",
                    "value": value.get(key, "") or "",
                }
                for key, label in labels.items()
            ],
        )
        return context

    def value_from_datadict(self, data, files, name):
        return {
            "allowlist": data.get(f"{name}_allowlist", ""),
            "denylist": data.get(f"{name}_denylist", ""),
            **{key: data.get(f"{name}_{key}") in ("1", "on", "true") for key in self.toggles},
        }
