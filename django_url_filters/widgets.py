from typing import ClassVar

from django import forms


class URLFiltersWidget(forms.Widget):
    """Render URL allowlist / denylist controls with same-domain autofill."""

    template_name = "django_url_filters/url_filters.html"

    class Media:
        css: ClassVar = {"all": ["django_url_filters/url-rules.css"]}
        js: ClassVar = ["django_url_filters/url-rules.js"]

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
        widget_id = context["widget"]["attrs"].get("id", name)
        labels = {"allowlist": "Limit crawl to", "denylist": "Always exclude"}
        context.update(
            widget_id=widget_id,
            source_selector=self.source_selector if self.auto_update_allowlist else None,
            collapse_patterns=self.collapse_patterns,
            preview_url=self.preview_url,
            catalog_url=self.catalog_url,
            same_domain_only=value.get("same_domain_only"),
            subpaths_only=value.get("subpaths_only"),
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
            "same_domain_only": data.get(f"{name}_same_domain_only") in ("1", "on", "true"),
            "subpaths_only": data.get(f"{name}_subpaths_only") in ("1", "on", "true"),
        }
