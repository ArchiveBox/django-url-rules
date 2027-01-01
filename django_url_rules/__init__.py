"""### `django_url_rules/url_filters.html`

Django renders this [template](django_url_rules/templates/django_url_rules/url_filters.html)
for `URLFiltersWidget`. Its `fields` list contains the allowlist and denylist with their labels,
input names, IDs and saved values. Extend `extra_toggles` to add controls below the checkboxes.

### `django_url_rules/url_rules_control.html`

Each list uses the [rule editor](django_url_rules/templates/django_url_rules/url_rules_control.html).
Set `control_template` in the widget context to use a custom template that extends this one.
Override `editor_footer` to add content below each editor. The hidden `field.input_name` input
holds the edited patterns. **Test URLs** posts the draft to `preview_url` when configured.
"""
