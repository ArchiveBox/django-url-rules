# django-url-rules

[![Tests](https://github.com/ArchiveBox/django-url-rules/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ArchiveBox/django-url-rules/actions/workflows/tests.yml)
![Django 5.2+](https://img.shields.io/badge/Django-5.2%2B-0C4B33?logo=django&logoColor=white)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)

🔗 **Choose which links a Django app should keep.** For example, import documentation links from a project’s website and GitHub repository while skipping pull requests.

- **Limit to** selects the addresses to keep. An empty list allows any URL that **Always exclude** permits. An exclusion always wins.
- **Normal** accepts one domain or URL per line. Use `github.com/django/django/*` for a repository and its subpaths, or switch to **Regex** for more precise matches.
- **Presets** let people search your catalog of sites, turn groups of rules on or off and apply your defaults.
- **Test URLs** marks each address **Included** or **Excluded** before saving. The preview checks addresses without visiting the sites.

![URL filters with domain rules, paths and optional presets](https://raw.githubusercontent.com/ArchiveBox/django-url-rules/main/docs/images/rules.png)

1. **Install**

   ```sh
   uv add git+https://github.com/ArchiveBox/django-url-rules.git
   ```

2. **`settings.py`**

   ```python
   INSTALLED_APPS += ["django_url_rules"]
   ```

3. **`forms.py`**

   ```python
   from django import forms
   from django_url_rules.fields import URLFiltersField
   from django_url_rules.widgets import URLFiltersWidget


   class URLForm(forms.Form):
       urls = forms.CharField(label="URLs", widget=forms.Textarea)
       filters = URLFiltersField(
           widget=URLFiltersWidget(source_selector="#id_urls", preview_url="/preview/"),
       )
   ```

4. **[Form template](https://github.com/ArchiveBox/django-url-rules/blob/main/tests/templates/filters.html)**

   ```html
   {{ form.media }}
   <form method="post">
     {% csrf_token %}
     {{ form.urls }}
     {{ form.filters }}
     {{ form.errors }}
     <button type="submit">Save filters</button>
   </form>
   ```

5. **`urls.py` · optional preview**

   ```python
   from django.urls import path
   from django_url_rules.rule_views import url_rules_preview

   urlpatterns += [path("preview/", url_rules_preview)]
   ```

- `source_selector` identifies the text box containing the starting URLs.
- **Same domain only** and **Subpaths only** generate patterns from those URLs. **Regex** lets people edit the patterns directly.
- **Test URLs** is available to active Django superusers. The form flags invalid expressions and unknown presets.

![The two checked options generate one pattern for the documentation and one for the repository](https://raw.githubusercontent.com/ArchiveBox/django-url-rules/main/docs/images/subpaths.png)

`form.cleaned_data["filters"]` contains the multiline `allowlist` and `denylist` strings plus the `same_domain_only` and `subpaths_only` checkbox values. Apply the same rules to each incoming link.

```python
from django_url_rules.filters import url_passes_compiled_filters

if form.is_valid():
    rules = form.cleaned_data["filters"]
    allowed = rules["allowlist"].splitlines()
    excluded = rules["denylist"].splitlines()
    links = [
        url
        for url in form.cleaned_data["urls"].splitlines()
        if url and url_passes_compiled_filters(url, allowlist=allowed, denylist=excluded)
    ]
```

![Testing the Django docs, GitHub pull requests and PyPI package page](https://raw.githubusercontent.com/ArchiveBox/django-url-rules/main/docs/images/preview.png)

1. **Optional [preset catalog](https://github.com/ArchiveBox/django-url-rules/blob/main/tests/urls.py) · `forms.py`**

   ```python
   PRESETS = {
       "pypi": {"title": "PyPI", "rules": [{"hosts": ["pypi.org"], "subdomains": True}]},
       "github": {"title": "GitHub", "rules": [{"hosts": ["github.com"], "subdomains": False}]},
   }


   class URLForm(forms.Form):
       urls = forms.CharField(label="URLs", widget=forms.Textarea)
       filters = URLFiltersField(
           presets=PRESETS,
           widget=URLFiltersWidget(
               source_selector="#id_urls",
               preview_url="/preview/",
               catalog_url="/presets/",
           ),
       )
   ```

- [Serve the catalog](https://github.com/ArchiveBox/django-url-rules/blob/main/tests/urls.py) at `/presets/` with `urlPresets`, `presetSources`, `defaultInclusions` and `defaultExclusions`. The last two lists control **Use defaults**.
- Pass the same catalog to the preview route with `path("preview/", url_rules_preview, {"presets": PRESETS})` and to `url_passes_compiled_filters(..., presets=PRESETS)`.
- To restrict a preset to part of a site, give its rule a `route` such as `{"source": "^/project/", "flags": ""}` for PyPI project pages.

[Scrapy link extractor](https://docs.scrapy.org/en/latest/topics/link-extractors.html) · Scrapy ([PyPI](https://pypi.org/project/Scrapy/), [GitHub](https://github.com/scrapy/scrapy))

[ArchiveBox preset catalog](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/config/url_presets.py) · [Preview view](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/config/rule_views.py)

## API Reference

[`django_url_rules/url_filters.html`](#django_url_rulesurl_filtershtml) · [`django_url_rules/url_rules_control.html`](#django_url_rulesurl_rules_controlhtml) · [`URLFiltersField`](#urlfiltersfield) · [`url_passes_compiled_filters`](#url_passes_compiled_filters) · [`url_rules_preview`](#url_rules_preview) · [`URLFiltersWidget`](#urlfilterswidget)

### `django_url_rules/url_filters.html`

Django renders this [template](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/templates/django_url_rules/url_filters.html)
for `URLFiltersWidget`. Its `fields` list contains the allowlist and denylist with their labels,
input names, IDs and saved values. Extend `extra_toggles` to add controls below the checkboxes.

### `django_url_rules/url_rules_control.html`

Each list uses the [rule editor](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/templates/django_url_rules/url_rules_control.html).
Set `control_template` in the widget context to use your own template extending this one.
Override `editor_footer` to add content below each editor. The hidden `field.input_name` input
holds the edited patterns. **Test URLs** posts the draft to `preview_url` when configured.

### `URLFiltersField`

[`from django_url_rules.fields import URLFiltersField`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/fields.py#L8)

Add this field to a form that saves URL filters. Pass `presets` to allow named groups of rules.

When the form is submitted, Django checks the patterns and stores the multiline `allowlist` and
`denylist` strings and checkbox values in `cleaned_data`. Your app decides when to save those rules.

`URLFiltersField(*, presets=None, **kwargs)`

### `url_passes_compiled_filters`

[`from django_url_rules.filters import url_passes_compiled_filters`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/filters.py#L100)

Call for each incoming URL to decide whether to keep it. Pass the saved patterns as lists, using
`splitlines()` on the form’s cleaned strings.

A denylist match always returns `False`. Otherwise the URL passes if the allowlist is empty or one
of its rules matches.

For stored patterns, `djangoproject.com` matches the domain and its subdomains. `*.djangoproject.com` matches only subdomains. A regular expression such as `/pull/\d+` can exclude individual GitHub pull requests.

### `url_rules_preview`

[`from django_url_rules.rule_views import url_rules_preview`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/rule_views.py#L75)

Register this Django view at the widget’s `preview_url`. Active superusers can test rules before saving them.

The widget posts URLs and draft patterns as JSON. The view returns each decision, the matching rules
and any errors without visiting the URLs or writing to the database.

Supply `default_denylist` to include existing exclusions in the preview. Use `get_denylist` to choose exclusions from the submitted settings.

### `URLFiltersWidget`

[`from django_url_rules.widgets import URLFiltersWidget`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/widgets.py#L7)

Use this widget on a [`URLFiltersField`](#urlfiltersfield) to let users generate rules from a text box of URLs.

Point `source_selector` at the text box. The browser updates the allowlist when the user changes the
URL selection. Set `auto_update_allowlist=False` to manage the patterns separately. `collapse_patterns=True` puts both editors behind a **URL filters** disclosure.

Set `preview_url` for **Test URLs** and `catalog_url` for searchable presets.
