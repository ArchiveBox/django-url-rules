# django-url-rules

[![Tests](https://github.com/ArchiveBox/django-url-rules/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ArchiveBox/django-url-rules/actions/workflows/tests.yml)
![Django 5.2+](https://img.shields.io/badge/Django-5.2%2B-0C4B33?logo=django&logoColor=white)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)

🔗 **Choose which links a Django app accepts and preview the results.**

- Include or exclude domains and URL paths.
- Restrict links to the same site or section.
- Apply saved groups of rules.
- Match URL patterns with regular expressions.
- Test links before saving.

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
- **Test URLs** gives Django superusers a preview of matching links.

![The two checked options generate one pattern for the documentation and one for the repository](https://raw.githubusercontent.com/ArchiveBox/django-url-rules/main/docs/images/subpaths.png)

Apply the rules from `form.cleaned_data["filters"]` to each incoming link.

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
- `route` restricts a preset to part of a site.

[Scrapy link extractor](https://docs.scrapy.org/en/latest/topics/link-extractors.html) · Scrapy ([PyPI](https://pypi.org/project/Scrapy/), [GitHub](https://github.com/scrapy/scrapy))

[ArchiveBox preset catalog](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/config/url_presets.py) · [Preview view](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/config/rule_views.py)

## API Reference

[`django_url_rules/url_filters.html`](#django_url_rulesurl_filtershtml) · [`django_url_rules/url_rules_control.html`](#django_url_rulesurl_rules_controlhtml)

- `fields` · [`URLFiltersField`](#urlfiltersfield)
- `filters` · [`normalize_domain`](#normalize_domain) · [`split_filter_patterns`](#split_filter_patterns) · [`compile_url_patterns`](#compile_url_patterns) · [`url_passes_compiled_filters`](#url_passes_compiled_filters) · [`compile_url_presets`](#compile_url_presets) · [`matches_url_preset`](#matches_url_preset) · [`extract_url_line`](#extract_url_line) · [`regex_escape`](#regex_escape) · [`generated_host_allowlist`](#generated_host_allowlist) · [`subpath_prefix`](#subpath_prefix) · [`parsed_host_and_port`](#parsed_host_and_port) · [`generated_subpath_allowlist`](#generated_subpath_allowlist) · [`derive_filter_toggles`](#derive_filter_toggles)
- `rule_views` · [`compose_url_rules`](#compose_url_rules) · [`url_rule_errors`](#url_rule_errors) · [`url_rules_preview`](#url_rules_preview)
- `widgets` · [`URLFiltersWidget`](#urlfilterswidget)

### `django_url_rules/url_filters.html`

Django renders this [template](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/templates/django_url_rules/url_filters.html)
for `URLFiltersWidget`. Its `fields` list contains the allowlist and denylist with their labels,
input names, IDs and saved values. Extend `extra_toggles` to add controls below the checkboxes.

### `django_url_rules/url_rules_control.html`

Each list uses the [rule editor](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/templates/django_url_rules/url_rules_control.html).
Set `control_template` in the widget context to use a custom template that extends this one.
Override `editor_footer` to add content below each editor. The hidden `field.input_name` input
holds the edited patterns. **Test URLs** posts the draft to `preview_url` when configured.

### `URLFiltersField`

[`from django_url_rules.fields import URLFiltersField`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/fields.py#L8)

```python
class URLFiltersField(forms.Field):
    def __init__(self, *, presets=None, **kwargs): ...

    def get_presets(self): ...

    def to_python(self, value): ...
```

Add this field to a form that saves URL filters. Pass `presets` to allow named groups of rules.

When the form is submitted, Django checks the patterns and stores the multiline `allowlist` and
`denylist` strings and checkbox values in `cleaned_data`. Save the rules with the form’s other settings.

### `normalize_domain`

[`from django_url_rules.filters import normalize_domain`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/filters.py#L9)

```python
def normalize_domain(value: str) -> str: ...
```

### `split_filter_patterns`

[`from django_url_rules.filters import split_filter_patterns`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/filters.py#L32)

```python
def split_filter_patterns(value) -> list[str]: ...
```

Read rules from a list or multiline string. Return trimmed, nonempty entries in their original order with duplicates removed.

### `compile_url_patterns`

[`from django_url_rules.filters import compile_url_patterns`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/filters.py#L52)

```python
def compile_url_patterns(value: str, flags: int = 0) -> re.Pattern: ...
```

Combine domain rules and regular expressions into one compiled pattern. Empty input matches nothing.

### `url_passes_compiled_filters`

[`from django_url_rules.filters import url_passes_compiled_filters`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/filters.py#L100)

```python
def url_passes_compiled_filters(url: str, *, allowlist: list[str], denylist: list[str], presets=None, normalize_host=None) -> bool: ...
```

Call for each incoming URL to decide whether to keep it. Pass the saved patterns as lists, using
`splitlines()` on the form’s cleaned strings.

A denylist match always returns `False`. Otherwise the URL passes if the allowlist is empty or one
of its rules matches.

For stored patterns, `djangoproject.com` matches the domain and its subdomains. `*.djangoproject.com` matches
only subdomains. A regular expression such as `/pull/\d+` can exclude individual GitHub pull requests.

### `compile_url_presets`

[`from django_url_rules.filters import compile_url_presets`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/filters.py#L126)

```python
def compile_url_presets(presets): ...
```

Prepare a preset catalog in place for repeated URL checks by converting host lists to sets and compiling route patterns.

### `matches_url_preset`

[`from django_url_rules.filters import matches_url_preset`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/filters.py#L135)

```python
def matches_url_preset(url: str, key: str, presets, normalize_host=None) -> bool: ...
```

Check a URL against the named preset’s host and route rules. An unknown preset returns `False`.

### `extract_url_line`

[`from django_url_rules.filters import extract_url_line`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/filters.py#L169)

```python
def extract_url_line(line): ...
```

### `regex_escape`

[`from django_url_rules.filters import regex_escape`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/filters.py#L183)

```python
def regex_escape(text): ...
```

### `generated_host_allowlist`

[`from django_url_rules.filters import generated_host_allowlist`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/filters.py#L190)

```python
def generated_host_allowlist(urls): ...
```

Build a regular expression that allows the hosts in a multiline list of URLs.

### `subpath_prefix`

[`from django_url_rules.filters import subpath_prefix`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/filters.py#L212)

```python
def subpath_prefix(pathname): ...
```

### `parsed_host_and_port`

[`from django_url_rules.filters import parsed_host_and_port`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/filters.py#L227)

```python
def parsed_host_and_port(parsed): ...
```

### `generated_subpath_allowlist`

[`from django_url_rules.filters import generated_subpath_allowlist`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/filters.py#L238)

```python
def generated_subpath_allowlist(urls): ...
```

Generate rules for the hosts and path prefixes in a multiline list of URLs.

### `derive_filter_toggles`

[`from django_url_rules.filters import derive_filter_toggles`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/filters.py#L270)

```python
def derive_filter_toggles(urls, allowlist): ...
```

Return the checkbox values for a saved allowlist by comparing it with the rules generated from the original URLs.

### `compose_url_rules`

[`from django_url_rules.rule_views import compose_url_rules`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/rule_views.py#L15)

```python
def compose_url_rules(entries: str, mode: str) -> str: ...
```

Convert one domain or HTTP URL per line to regular expressions. Choose `domain`, `subdomains`, `path`
or `descendants` for `mode`.

### `url_rule_errors`

[`from django_url_rules.rule_views import url_rule_errors`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/rule_views.py#L54)

```python
def url_rule_errors(allowlist, denylist, *, presets=None) -> list[dict[str, str]]: ...
```

Return a list of unknown presets and invalid regular expressions, each with its field, pattern and error message.

### `url_rules_preview`

[`from django_url_rules.rule_views import url_rules_preview`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/rule_views.py#L76)

```python
@never_cache
@csrf_protect
@require_POST
def url_rules_preview(request, *, presets=None, default_denylist="", get_denylist=None, normalize_host=None): ...
```

Register this Django view at the widget’s `preview_url`. Active superusers can test rules before saving them.

The widget posts URLs and draft patterns as JSON. The view returns each decision, the matching rules
and any errors without visiting the URLs or writing to the database.

Supply `default_denylist` to include existing exclusions in the preview. Use `get_denylist` to choose
exclusions from the submitted settings.

### `URLFiltersWidget`

[`from django_url_rules.widgets import URLFiltersWidget`](https://github.com/ArchiveBox/django-url-rules/blob/main/django_url_rules/widgets.py#L7)

```python
class URLFiltersWidget(forms.Widget):
    def __init__(
        self, attrs=None, *, source_selector=None, auto_update_allowlist=True, collapse_patterns=False, preview_url=None, catalog_url=None
    ): ...

    def get_context(self, name, value, attrs): ...

    def value_from_datadict(self, data, files, name): ...
```

Use this widget on a [`URLFiltersField`](#urlfiltersfield) to let users generate rules from a text box of URLs.

Point `source_selector` at the text box. The browser updates the allowlist when the user changes the
URL selection. Set `auto_update_allowlist=False` to manage the patterns separately. `collapse_patterns=True`
puts both editors behind a **URL filters** disclosure.

Set `preview_url` for **Test URLs** and `catalog_url` for searchable presets.
