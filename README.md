# django-url-filters

[![Tests](https://github.com/ArchiveBox/django-url-filters/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ArchiveBox/django-url-filters/actions/workflows/tests.yml)
![Django 5.2+](https://img.shields.io/badge/Django-5.2%2B-0C4B33?logo=django&logoColor=white)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-306998?logo=python&logoColor=white)

🔗 Suppose you’re collecting links for a Django reading list. You want the documentation, the source code and the package page on PyPI. How do you keep the GitHub repository and skip its long list of proposed changes?

For a handful of links, delete the unwanted ones by hand. For a list that gets new links every day, let the person maintaining it set two rules in a web form. **Limit to** is the allowlist of addresses to keep. **Always exclude** is the denylist of exceptions and wins when an address matches both.

![URL filters with domain rules, paths and optional presets](docs/images/rules.png)

```sh
uv add git+https://github.com/ArchiveBox/django-url-filters.git
```

```mermaid
flowchart LR
    A["URL"] --> B{"Denylist match?"}
    B -->|Yes| C["Exclude"]
    B -->|No| D{"Allowlist empty or matched?"}
    D -->|Yes| E["Include"]
    D -->|No| C
```

Add `"django_url_filters"` to `INSTALLED_APPS` in your Django project’s `settings.py`. A widget is the control people use to edit a form field. Here the widget reads the URLs from the text box identified by `#id_urls`.

```python
from django import forms
from django_url_filters.widgets import URLFiltersWidget


class URLForm(forms.Form):
    urls = forms.CharField(label="URLs", widget=forms.Textarea)
    filters = forms.Field(
        widget=URLFiltersWidget(source_selector="#id_urls", preview_url="/preview/"),
    )
```

In the [page template](tests/templates/filters.html), include `{{ form.media }}` for the styles and scripts. Put Django’s request protection token `{% csrf_token %}`, `{{ form.urls }}` and `{{ form.filters }}` inside the form.

**Same domain only** limits matches to the listed sites. Check **Subpaths only** to narrow the documentation to version 5.2 and GitHub to the Django repository. The **Regex** tab shows the regular expressions, or text patterns, generated from those URLs.

![The two checked options generate one pattern for the documentation and one for the repository](docs/images/subpaths.png)

Connect **Test URLs** to the preview function in your project’s `urls.py`. An active Django superuser can check which addresses match without visiting the sites.

```python
from django.urls import path
from django_url_filters.rule_views import url_rules_preview

urlpatterns = [path("preview/", url_rules_preview)]
```

The reading list below accepts the Django docs and the PyPI package page. The rule for `/pulls` excludes the list of proposed changes even though the repository itself matches.

![Testing the Django docs, GitHub pull requests and PyPI package page](docs/images/preview.png)

After validation, `form.cleaned_data["filters"]` holds the multiline `allowlist` and `denylist` strings and both checkbox values. The lists start empty. The [example form](tests/urls.py) checks the patterns with `url_rule_errors` and supplies the optional presets shown above. To offer your own, pass `catalog_url` and return `urlPresets`, `presetSources`, `defaultInclusions` and `defaultExclusions`. The last two lists control **Use defaults**. Pass the same `urlPresets` mapping to the preview as `presets`.

For similar rules applied directly in Python, [Scrapy on PyPI](https://pypi.org/project/Scrapy/) ([GitHub](https://github.com/scrapy/scrapy)) documents how its [link extractor](https://docs.scrapy.org/en/latest/topics/link-extractors.html) includes and excludes links. ArchiveBox supplies its own [site presets](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/config/url_presets.py) and [rule preview](https://github.com/ArchiveBox/ArchiveBox/blob/dev/archivebox/config/rule_views.py) so administrators can check which links to save.
