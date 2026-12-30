# django-url-filters

Build a URL allowlist and denylist in a Django form. Enter domains or paths, switch to Regex to edit the generated rules, and test which URLs match. Exclusions take precedence.

![URL filters with domain rules, paths and optional presets](docs/images/rules.png)

```sh
uv add git+https://github.com/ArchiveBox/django-url-filters.git
```

Add `"django_url_filters"` to `INSTALLED_APPS`. Render `{{ form.media }}` and put `{% csrf_token %}` inside the form.

```python
from django import forms
from django_url_filters.widgets import URLFiltersWidget


class URLForm(forms.Form):
    urls = forms.CharField(label="URLs", widget=forms.Textarea)
    filters = forms.Field(
        widget=URLFiltersWidget(source_selector="#id_urls", preview_url="/preview/"),
    )
```

“Same domain only” and “Subpaths only” generate rules from the selected textarea. After submission, `form.cleaned_data["filters"]` contains the multiline `allowlist` and `denylist` strings and the two checkbox values.

To enable “Test URLs”, route the preview to the Django view. It requires an active superuser and evaluates the rules without fetching the URLs.

```python
from django.urls import path
from django_url_filters.rule_views import url_rules_preview

urlpatterns = [path("preview/", url_rules_preview)]
```

![Testing URL inclusion and exclusion with a regular expression](docs/images/preview.png)

The [working form and views](tests/urls.py) also show how to validate rules and supply presets. Set `catalog_url` to your JSON endpoint and pass the same `urlPresets` mapping as `presets` to the preview view.
