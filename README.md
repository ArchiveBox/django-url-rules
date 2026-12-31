# django-url-rules

[![Tests](https://github.com/ArchiveBox/django-url-rules/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ArchiveBox/django-url-rules/actions/workflows/tests.yml)
![Django 5.2+](https://img.shields.io/badge/Django-5.2%2B-0C4B33?logo=django&logoColor=white)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)

🔗 Choose which URLs to keep with a Django form. Use domains, paths or regular expressions to filter incoming links and preview matches before saving. **Limit to** selects allowed addresses. **Always exclude** takes priority when both lists match.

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

```mermaid
flowchart LR
    A["URL"] --> B{"Denylist match?"}
    B -->|Yes| C["Exclude"]
    B -->|No| D{"Allowlist empty or matched?"}
    D -->|Yes| E["Include"]
    D -->|No| C
```

- `source_selector` identifies the text box containing the starting URLs.
- **Same domain only** and **Subpaths only** generate patterns from those URLs. **Regex** lets people edit the patterns directly.
- **Test URLs** checks addresses without fetching them. The preview requires an active Django superuser.

![The two checked options generate one pattern for the documentation and one for the repository](https://raw.githubusercontent.com/ArchiveBox/django-url-rules/main/docs/images/subpaths.png)

`form.cleaned_data["filters"]` contains the multiline `allowlist` and `denylist` strings plus the `same_domain_only` and `subpaths_only` checkbox values. An empty allowlist accepts any URL the denylist permits.

![Testing the Django docs, GitHub pull requests and PyPI package page](https://raw.githubusercontent.com/ArchiveBox/django-url-rules/main/docs/images/preview.png)

1. **Optional [preset catalog](https://github.com/ArchiveBox/django-url-rules/blob/main/tests/urls.py) · `forms.py`**

   ```python
   filters = URLFiltersField(
       presets=PRESETS,
       widget=URLFiltersWidget(
           source_selector="#id_urls",
           preview_url="/preview/",
           catalog_url="/presets/",
       ),
   )
   ```

- The catalog returns `urlPresets`, `presetSources`, `defaultInclusions` and `defaultExclusions`. The last two lists control **Use defaults**.
- The preview and `url_rule_errors` validation accept the same `urlPresets` mapping as `presets`.

[Scrapy link extractor](https://docs.scrapy.org/en/latest/topics/link-extractors.html) · Scrapy ([PyPI](https://pypi.org/project/Scrapy/), [GitHub](https://github.com/scrapy/scrapy))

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

```python
url_passes_compiled_filters(
    url, *, allowlist, denylist, presets=None, normalize_host=None,
)
```

### `url_rules_preview`

[`from django_url_rules.rule_views import url_rules_preview`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/rule_views.py#L75)

Register this Django view at the widget’s `preview_url`. Active superusers can test rules before saving them.

The widget posts URLs and draft patterns as JSON. The view returns each decision, the matching rules
and any errors without visiting the URLs or writing to the database.

```python
url_rules_preview(
    request, *, presets=None, default_denylist='', get_denylist=None,
    normalize_host=None,
)
```

### `URLFiltersWidget`

[`from django_url_rules.widgets import URLFiltersWidget`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/widgets.py#L7)

Use this widget on a [`URLFiltersField`](#urlfiltersfield) to let users generate rules from a text box of URLs.

Point `source_selector` at the text box. The browser updates the allowlist when the user changes the
URL selection. Set `preview_url` to test matches or `catalog_url` to offer presets.

```python
URLFiltersWidget(
    attrs=None, *, source_selector=None, auto_update_allowlist=True,
    collapse_patterns=False, preview_url=None, catalog_url=None,
)
```
