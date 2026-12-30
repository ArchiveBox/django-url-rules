from django import forms

from .filters import split_filter_patterns
from .rule_views import url_rule_errors
from .widgets import URLFiltersWidget


class URLFiltersField(forms.Field):
    """Validate allowlist and denylist entries and normalize submitted patterns."""

    widget = URLFiltersWidget

    def __init__(self, *, presets=None, **kwargs):
        self.presets = presets
        super().__init__(**kwargs)

    def get_presets(self):
        return self.presets

    def to_python(self, value):
        value = value if isinstance(value, dict) else {}
        errors = url_rule_errors(value.get("allowlist", ""), value.get("denylist", ""), presets=self.get_presets())
        if errors:
            raise forms.ValidationError([f"URL_{error['field'].upper()}: {error['message']}" for error in errors])
        return {
            "allowlist": "\n".join(split_filter_patterns(value.get("allowlist", ""))),
            "denylist": "\n".join(split_filter_patterns(value.get("denylist", ""))),
            **{key: bool(value.get(key)) for key in self.widget.toggles},
        }
