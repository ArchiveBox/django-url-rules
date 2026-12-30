from django import forms
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import path

from django_url_filters.rule_views import url_rule_errors, url_rules_preview
from django_url_filters.widgets import URLFiltersWidget

PRESETS = {
    "pypi": {"title": "PyPI", "rules": [{"hosts": ["pypi.org"], "subdomains": True}]},
    "github": {"title": "GitHub", "rules": [{"hosts": ["github.com"], "subdomains": False}]},
    "djangoForum": {"title": "Django Forum", "rules": [{"hosts": ["forum.djangoproject.com"], "subdomains": False}]},
    "pythonDocs": {"title": "Python docs", "rules": [{"hosts": ["docs.python.org"], "subdomains": False}]},
}


def catalog(request):
    return JsonResponse(
        {
            "urlPresets": PRESETS,
            "defaultInclusions": ["pypi", "github"],
            "defaultExclusions": ["djangoForum"],
            "presetSources": {key: "https://" + item["rules"][0]["hosts"][0] + "/" for key, item in PRESETS.items()},
        }
    )


class URLForm(forms.Form):
    urls = forms.CharField(label="URLs", widget=forms.Textarea(attrs={"rows": 2}))
    filters = forms.Field(widget=URLFiltersWidget(source_selector="#id_urls", preview_url="/preview/", catalog_url="/presets/"))

    def clean_filters(self):
        rules = self.cleaned_data["filters"]
        errors = url_rule_errors(rules["allowlist"], rules["denylist"], presets=PRESETS)
        if errors:
            raise forms.ValidationError([e["message"] for e in errors])
        return rules


@login_required
def index(request):
    form = URLForm(request.POST or None)
    return render(request, "filters.html", {"form": form, "valid": form.is_valid()})


urlpatterns = [
    path("", index),
    path("accounts/login/", LoginView.as_view(template_name="login.html")),
    path("preview/", url_rules_preview, {"presets": PRESETS}),
    path("presets/", catalog),
]
