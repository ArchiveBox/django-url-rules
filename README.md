# django-url-rules

[![Tests](https://github.com/ArchiveBox/django-url-rules/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ArchiveBox/django-url-rules/actions/workflows/tests.yml)
![Django 5.2+](https://img.shields.io/badge/Django-5.2%2B-0C4B33?logo=django&logoColor=white)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)

🔗 Choose which URLs to keep with a Django form. Use domains, paths or regular expressions to filter incoming links and preview matches before saving. **Limit to** selects allowed addresses. **Always exclude** takes priority when both lists match.

![URL filters with domain rules, paths and optional presets](docs/images/rules.png)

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
   from django_url_rules.widgets import URLFiltersWidget


   class URLForm(forms.Form):
       urls = forms.CharField(label="URLs", widget=forms.Textarea)
       filters = forms.Field(
           widget=URLFiltersWidget(source_selector="#id_urls", preview_url="/preview/"),
       )
   ```

4. **[Form template](tests/templates/filters.html)**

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

![The two checked options generate one pattern for the documentation and one for the repository](docs/images/subpaths.png)

`form.cleaned_data["filters"]` contains the multiline `allowlist` and `denylist` strings plus the `same_domain_only` and `subpaths_only` checkbox values. An empty allowlist accepts any URL the denylist permits.

![Testing the Django docs, GitHub pull requests and PyPI package page](docs/images/preview.png)

1. **Optional [preset catalog](tests/urls.py) · `forms.py`**

   ```python
   widget = URLFiltersWidget(
       source_selector="#id_urls",
       preview_url="/preview/",
       catalog_url="/presets/",
   )
   ```

- The catalog returns `urlPresets`, `presetSources`, `defaultInclusions` and `defaultExclusions`. The last two lists control **Use defaults**.
- The preview and `url_rule_errors` validation accept the same `urlPresets` mapping as `presets`.

[Scrapy link extractor](https://docs.scrapy.org/en/latest/topics/link-extractors.html) · [ArchiveBox presets](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/config/url_presets.py) · [Rule preview](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/config/rule_views.py) · Scrapy ([PyPI](https://pypi.org/project/Scrapy/), [GitHub](https://github.com/scrapy/scrapy))
