// One fetch per catalog. Each editor still has exactly one submitted multiline
// field, shared by the preset switches, regex edits, drafts and Test URLs.
(() => {
    const rules = window.URLRules ??= {};
    document.addEventListener('DOMContentLoaded', () => {
        const catalogs = new Map();
        for (const widget of document.querySelectorAll('.config-url-rules')) {
            const raw = widget.querySelector('.config-rule-raw');
            setupEditor(widget, raw);
            const panel = widget.querySelector('.config-rule-presets');
            if (!panel) continue;
            const url = panel.dataset.catalog;
            if (!catalogs.has(url)) {
                catalogs.set(url, fetch(url).then(response => {
                    if (!response.ok) throw new Error('Unable to load presets.');
                    return response.json();
                }));
            }
            catalogs.get(url).then(data => setup(panel, raw, data)).catch(() => {
                panel.textContent = 'Unable to load presets.';
            });
        }
        for (const widget of document.querySelectorAll('.url-filters-widget[data-source-selector]')) {
            setupSource(widget);
        }
    });

    const subdomains = '(?:[a-z0-9-]+\\.)*';
    const anyPort = '(?::[0-9]+)?';
    const domainEnd = '(?:[/?#]|$)';
    const pathEnd = '(?:[?#]|$)';
    const escape = text => text.replace(/[.*+?^$()|[\]\\-]/g, '\\$&');

    function patternFor(entry) {
        const text = entry.trim().replace(/^https?:\/\//i, '');
        if (!text || /[\s\\]/.test(text) || text.includes('://')) return null;
        const nested = text.startsWith('*.');
        const tree = text.endsWith('/*');
        if (nested && text.includes('/')) return null;
        let url;
        try { url = new URL('https://' + text.replace(/^\*\./, '').replace(/\/\*$/, '')); }
        catch { return null; }
        if (!url.hostname || url.username || url.password || url.hostname.includes('*')) return null;
        const authority = '(?i:^https?://' + (nested ? subdomains : '') + escape(url.hostname) + ')' + (url.port ? ':' + url.port : anyPort);
        if (tree) return authority + escape(url.pathname.replace(/\/+$/, '')) + domainEnd;
        if (!text.includes('/')) return authority + domainEnd;
        return authority + (url.pathname === '/' ? '/?' : escape(url.pathname)) + pathEnd;
    }

    function entryFor(pattern) {
        // Existing bare domains and wildcards keep their native matching semantics.
        if (pattern.startsWith('preset:')) return null;
        if (rules.isSimpleFilterPattern(pattern)) return pattern;
        if (!pattern.startsWith('(?i:^https?://')) return null;
        let rest = pattern.slice('(?i:^https?://'.length);
        const nested = rest.startsWith(subdomains);
        if (nested) rest = rest.slice(subdomains.length);
        const close = rest.indexOf(')');
        const host = rest.slice(0, close);
        const path = rest.slice(close + 1).replace(anyPort, '');
        const tree = path.endsWith(domainEnd);
        const tail = path.slice(0, -(tree ? domainEnd : pathEnd).length);
        const text = (nested ? '*.' : '') + (host + (tail === '/?' ? '/' : tail)).replace(/\\(.)/g, '$1') + (tree && tail.includes('/') ? '/*' : '');
        // A regex that happens to look like a generated rule must round-trip
        // exactly before it is safe to edit in Normal.
        return patternFor(text) === pattern ? text : null;
    }

    function setupEditor(widget, raw) {
        const tabs = [...widget.querySelectorAll('[role="tab"]')];
        const panels = [...widget.querySelectorAll('[role="tabpanel"]')];
        const entries = widget.querySelector('[data-rule-entries]');
        const regex = widget.querySelector('[data-rule-regex]');
        // Settings links should land on a focusable control. URL filters
        // use the submitted field ID for syncing scope with the URL list.
        const inputId = entries.id || raw.id;
        const isPreset = line => line.trim().startsWith('preset:');
        const message = widget.querySelector('.config-rule-message');
        const patterns = () => raw.value.split(/\r?\n/).filter(line => line.trim());
        let displayed;
        const original = new Map();
        const resetError = () => {
            entries.setCustomValidity('');
            message.textContent = '';
        };
        function refresh() {
            // A switch must never inject internal preset keys into the editable
            // text or reset the caret / original spelling of a typed URL.
            const manual = patterns().filter(line => !isPreset(line)).join('\n');
            if (displayed === manual) return;
            displayed = manual;
            regex.value = manual;
            original.clear();
            // Normal can only edit rules that round-trip. Keep the other
            // expressions visible as a count on the tab that can edit them.
            let remaining = 0;
            for (const pattern of patterns()) {
                if (isPreset(pattern)) continue;
                const entry = entryFor(pattern);
                if (entry) original.set(entry, pattern);
                else remaining++;
            }
            tabs[1].textContent = remaining ? `Regex (${remaining})` : 'Regex';
            entries.value = [...original.keys()].join('\n');
        }
        function select(index) {
            tabs.forEach((tab, i) => {
                tab.setAttribute('aria-selected', String(i === index));
                tab.tabIndex = i === index ? 0 : -1;
                panels[i].hidden = i !== index;
            });
            resetError();
            refresh();
        }
        tabs.forEach((tab, i) => {
            const panel = panels[i];
            panel.id = inputId + (i ? '_regex' : '_normal');
            tab.id = panel.id + '_tab';
            tab.setAttribute('aria-controls', panel.id);
            panel.setAttribute('aria-labelledby', tab.id);
            tab.addEventListener('click', () => select(i));
            tab.addEventListener('keydown', event => {
                if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
                event.preventDefault();
                const next = event.key === 'Home' ? 0 : event.key === 'End' ? 1 : 1 - i;
                select(next);
                tabs[next].focus();
            });
        });
        select(0);
        // Both tabs submit the same multiline value. Replacing a regex should
        // leave the switches untouched, even on an immediate form submission.
        function commit(text) {
            const presets = patterns().filter(isPreset);
            raw.value = [text, ...presets].filter(Boolean).join('\n');
            displayed = text.split(/\r?\n/).filter(line => line.trim() && !isPreset(line)).join('\n');
            raw.dispatchEvent(new Event('input', {bubbles: true}));
            raw.dispatchEvent(new Event('change', {bubbles: true}));
        }
        regex.addEventListener('input', () => {
            commit(regex.value);
            // Rebuild Normal from edited regexes when switching back.
            displayed = undefined;
        });
        entries.addEventListener('input', () => {
            const next = new Set(patterns().filter(line => !isPreset(line) && !entryFor(line)));
            resetError();
            for (const line of entries.value.split(/\r?\n/).map(line => line.trim()).filter(Boolean)) {
                const pattern = original.get(line) || patternFor(line);
                if (!pattern) {
                    message.textContent = 'Enter a domain or URL: ' + line;
                    displayed = undefined;
                    entries.setCustomValidity(message.textContent);
                    return;
                }
                next.add(pattern);
            }
            regex.value = [...next].join('\n');
            commit(regex.value);
        });
        raw.addEventListener('change', () => {
            if (!entries.validationMessage) refresh();
        });
    }

    function setup(panel, raw, {urlPresets, presetSources, defaultInclusions, defaultExclusions}) {
        const defaults = raw.dataset.configKey === 'URL_ALLOWLIST' ? defaultInclusions : defaultExclusions;
        const list = panel.querySelector('.config-preset-list');
        const search = panel.querySelector('input');
        const group = panel.querySelector('[data-preset-defaults]');
        const buttons = new Map();
        const chips = raw.closest('.config-url-rules').querySelector('.config-rule-chips');
        const lines = () => raw.value.split(/\r?\n/);
        function update() {
            const selected = new Set(lines().map(line => line.trim()));
            chips.replaceChildren();
            for (const [key, button] of buttons) {
                const active = selected.has('preset:' + key);
                button.setAttribute('aria-checked', String(active));
                if (!active) continue;
                const chip = document.createElement('button');
                chip.type = 'button';
                chip.dataset.preset = key;
                chip.textContent = urlPresets[key].title + ' ×';
                chip.setAttribute('aria-label', 'Remove ' + urlPresets[key].title);
                chip.addEventListener('click', () => toggle([key], false));
                chips.append(chip);
            }
            const all = defaults.every(key => selected.has('preset:' + key));
            group.textContent = (all ? 'Clear defaults' : 'Use defaults') + ' (' + defaults.length + ')';
            group.setAttribute('aria-pressed', String(all));
        }
        function toggle(keys, enabled) {
            const patterns = keys.map(key => 'preset:' + key);
            const next = lines().filter(line => !patterns.includes(line.trim()));
            if (enabled) next.push(...patterns);
            raw.value = next.join('\n').replace(/^\n|\n$/g, '');
            raw.dispatchEvent(new Event('input', {bubbles: true}));
            raw.dispatchEvent(new Event('change', {bubbles: true}));
        }
        group.title = defaults.map(key => urlPresets[key].title).join(', ');
        group.addEventListener('click', () => toggle(defaults, group.getAttribute('aria-pressed') !== 'true'));
        for (const key of new Set([...defaults, ...Object.keys(urlPresets)])) {
            const {title, rules} = urlPresets[key];
            const button = document.createElement('button');
            button.type = 'button';
            button.setAttribute('role', 'switch');
            button.setAttribute('aria-label', title);
            button.textContent = title;
            // Keep the source link outside the switch so inspecting a list
            // never changes which URLs are included.
            const row = document.createElement('div');
            const preview = document.createElement('a');
            preview.href = presetSources[key];
            preview.target = '_blank';
            preview.rel = 'noopener noreferrer';
            preview.title = title;
            const count = new Set(rules.flatMap(rule => rule.hosts)).size;
            if (count > 1) preview.append(count + ' sites · ');
            // Never put the hashed list in tooltips, search or accessible text.
            if (rules.some(rule => rule.hasHashes)) {
                const mask = document.createElement('span');
                mask.className = 'config-preset-private';
                mask.setAttribute('aria-hidden', 'true');
                mask.textContent = '•••••••••• ••••••••••• •••••••';
                preview.append(mask);
            } else {
                const patterns = rules.map(rule => {
                    const sites = rule.hosts.map(host => (rule.subdomains ? '*.' : '') + host).join(', ');
                    return [sites, rule.route?.source.replaceAll('\\/', '/')].filter(Boolean).join('  ');
                });
                preview.append(panel.examples?.[key] || patterns.join(' · ').slice(0, 150));
                button.title = patterns.join('\n');
            }
            row.append(button, preview);
            button.addEventListener('click', () => toggle([key], button.getAttribute('aria-checked') !== 'true'));
            buttons.set(key, button);
            list.append(row);
        }
        const empty = document.createElement('span');
        empty.textContent = 'No matching presets';
        empty.hidden = true;
        list.append(empty);
        search.addEventListener('input', () => {
            const query = search.value.trim().toLowerCase();
            for (const button of buttons.values()) {
                const row = button.parentElement;
                row.hidden = !(row.textContent + ' ' + button.title).toLowerCase().includes(query);
            }
            empty.hidden = !!list.querySelector('div:not([hidden])');
            list.scrollTop = 0;
        });
        search.addEventListener('keydown', event => {
            if (event.key === 'Enter') event.preventDefault();
        });
        raw.addEventListener('input', update);
        raw.addEventListener('change', update);
        // Restoring a draft and Same domain only can rewrite
        // both fields together without focusing the regex editor.
        raw.form?.addEventListener('reset', () => queueMicrotask(update));

        update();
    }

    function escapeRegex(text) {
        return String(text || '').replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    }

    function patternsForURL(url) {
        let extension = '';
        try {
            extension = new URL(url).pathname.match(/(\.[A-Za-z0-9]{1,16})$/)?.[1].toLowerCase() || '';
        } catch {
            // Pasted URLs may be incomplete. An exact match is still possible.
        }
        return {
            exactPattern: `^${escapeRegex(url)}$`,
            domainPattern: normalizeDomain(url),
            extension,
            extensionPattern: extension ? `^https?://.+${escapeRegex(extension)}(?:[?#].*)?$` : '',
        };
    }

    function normalizeDomain(value) {
        let candidate = String(value || '').trim().toLowerCase();
        if (!candidate) {
            return '';
        }
        if (!candidate.includes('://') && !candidate.includes('/')) {
            candidate = 'https://' + candidate.replace(/^\.+/, '');
        }
        try {
            const parsed = new URL(candidate);
            if (!parsed.hostname) {
                return '';
            }
            return parsed.port ? `${parsed.hostname}_${parsed.port}` : parsed.hostname;
        } catch (error) {
            return '';
        }
    }

    function patternMatchesURL(url, pattern) {
        const normalizedPattern = String(pattern || '').trim();
        if (!normalizedPattern || normalizedPattern.startsWith('preset:')) {
            return false;
        }

        if (rules.isSimpleFilterPattern(normalizedPattern)) {
            const wildcardOnlySubdomains = normalizedPattern.startsWith('*.');
            const normalizedDomain = normalizeDomain(
                wildcardOnlySubdomains ? normalizedPattern.slice(2) : normalizedPattern
            );
            const normalizedURLDomain = normalizeDomain(url);
            if (!normalizedDomain || !normalizedURLDomain) {
                return false;
            }

            const patternHost = normalizedDomain.split('_', 1)[0];
            const urlHost = normalizedURLDomain.split('_', 1)[0];

            if (wildcardOnlySubdomains) {
                return urlHost.endsWith(`.${patternHost}`);
            }
            if (normalizedURLDomain === normalizedDomain) {
                return true;
            }
            return urlHost === patternHost || urlHost.endsWith(`.${patternHost}`);
        }

        try {
            return rules.compilePattern(normalizedPattern).test(url);
        } catch (error) {
            return false;
        }
    }

    function setFilterPatternEntry(field, pattern, add) {
        if (!pattern) {
            return;
        }
        const existingPatterns = rules.splitFilterPatterns(field.value);
        const nextPatterns = add
            ? (existingPatterns.includes(pattern) ? existingPatterns : [...existingPatterns, pattern])
            : existingPatterns.filter(existingPattern => existingPattern !== pattern);
        field.value = nextPatterns.join('\n');
        field.dispatchEvent(new Event('input', {bubbles: true}));
        field.dispatchEvent(new Event('change', {bubbles: true}));
    }

    async function preview(widget, urls, signal) {
        const form = widget.closest('form');
        const scope = widget.closest('.url-filters-widget') || form;
        const setting = key => scope.querySelector(`.config-rule-raw[data-config-key="${key}"]`)?.value || '';
        const payload = {
            allowlist: setting('URL_ALLOWLIST'), denylist: setting('URL_DENYLIST'),
            default_denylist: widget.dataset.defaultDenylist, urls,
        };
        // A settings page can preview unsaved inherited rules from another control.
        widget.dispatchEvent(new CustomEvent('url-rules-preview', {bubbles: true, detail: payload}));
        if (!widget.dataset.previewUrl) {
            // A form can offer local filters to users without permission to
            // evaluate arbitrary expressions on the server.
            const allow = rules.splitFilterPatterns(payload.allowlist);
            const deny = [...rules.splitFilterPatterns(payload.default_denylist), ...rules.splitFilterPatterns(payload.denylist)];
            const results = rules.splitFilterPatterns(urls).map(url => {
                const allow_matches = allow.filter(pattern => patternMatchesURL(url, pattern));
                const deny_matches = deny.filter(pattern => patternMatchesURL(url, pattern));
                const reason = deny_matches.length ? 'denylist' : allow_matches.length ? 'allowlist' : allow.length ? 'not_allowlisted' : 'unrestricted';
                return {url, allow_matches, deny_matches, reason, allowed: !deny_matches.length && (!allow.length || !!allow_matches.length)};
            });
            return {results, errors: []};
        }
        const csrf = form?.querySelector('[name="csrfmiddlewaretoken"]')?.value;
        const response = await fetch(widget.dataset.previewUrl, {
            method: 'POST', signal, credentials: 'same-origin',
            headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf || ''},
            body: JSON.stringify(payload),
        });
        if (!response.headers.get('content-type')?.includes('application/json')) throw new Error('Unable to test rules. Refresh this page and try again.');
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Unable to update rules.');
        return data;
    }

    Object.assign(rules, {preview, patternsForURL, setFilterPatternEntry});

    document.addEventListener('click', async event => {
        const button = event.target.closest('[data-rule-action]');
        if (!button) return;
        const widget = button.closest('.config-url-rules');
        if (!widget) return;
        const message = widget.querySelector('.config-rule-message');
        const results = widget.querySelector('.config-rule-results');
        message.textContent = '';
        button.disabled = true;
        try {
            const data = await preview(widget, widget.querySelector('[data-rule-urls]').value);
            results.replaceChildren();
            for (const row of data.results) {
                const item = document.createElement('li');
                const status = document.createElement('strong');
                item.dataset.allowed = String(row.allowed);
                status.textContent = row.allowed ? 'Included' : 'Excluded';
                item.append(status, document.createTextNode(row.url));
                const matches = row.deny_matches.length ? row.deny_matches : row.allow_matches;
                item.title = matches.length ? matches.join('\n') : row.allowed ? 'All URLs' : 'Outside scope';
                results.append(item);
            }
            message.textContent = data.errors.map(error => `${error.field === 'allowlist' ? 'Limit to' : 'Always exclude'}: ${error.pattern} — ${error.message}`).join('\n');
        } catch (error) {
            message.textContent = error.message;
        } finally {
            button.disabled = false;
        }
    });

    function setupSource(widget) {
        var allowlistField = widget.querySelector('[data-config-key="URL_ALLOWLIST"]');
        // Hosts can position the toggles elsewhere in the form.
        const prefix = widget.id.slice(0, -'_container'.length);
        var sameDomainOnly = document.getElementById(prefix + '_same_domain_only');
        var subpathsOnly = document.getElementById(prefix + '_subpaths_only');
        var sourceField = document.querySelector(widget.dataset.sourceSelector);
        var lastAutoGeneratedAllowlist = '';
        if (!allowlistField || !sameDomainOnly || !subpathsOnly || !sourceField) return;

        function extractUrl(line) {
            var trimmed = String(line || '').trim();
            if (!trimmed || trimmed.charAt(0) === '#') {
                return '';
            }
            if (trimmed.charAt(0) === '{') {
                try {
                    var record = JSON.parse(trimmed);
                    return String(record.url || '').trim();
                } catch (error) {
                    return '';
                }
            }
            return trimmed;
        }

        function buildHostRegex(domains) {
            if (!domains.length) {
                return '';
            }
            return '^https?://(' + domains.map(escapeRegex).join('|') + ')([:/]|$)';
        }

        function buildSubpathRegex(paths) {
            if (!paths.length) {
                return '';
            }
            return paths.map(function(item) {
                if (item.path === '/') {
                    return '^https?://' + escapeRegex(item.host) + '([/?#]|$)';
                }
                if (item.path.endsWith('/')) {
                    return '^https?://' + escapeRegex(item.host) + escapeRegex(item.path);
                }
                return '^https?://' + escapeRegex(item.host) + escapeRegex(item.path) + '([/?#]|$)';
            }).join('\n');
        }

        function getSubpathPrefix(parsed) {
            var pathname = String(parsed.pathname || '/').replace(/\/+/g, '/');
            if (!pathname || pathname === '/') {
                return '/';
            }
            if (pathname.endsWith('/')) {
                return pathname;
            }
            var lastSlash = pathname.lastIndexOf('/');
            var lastPart = pathname.slice(lastSlash + 1);
            if (lastPart.indexOf('.') !== -1) {
                return pathname.slice(0, lastSlash + 1) || '/';
            }
            return pathname;
        }

        // The source event already reaches the form. A second bubbling change on
        // blur can replace the user's next click target between mousedown and click.
        function syncAllowlistFromUrls() {
            if (!sameDomainOnly.checked && !subpathsOnly.checked) {
                if (allowlistField.value.trim() === lastAutoGeneratedAllowlist) {
                    allowlistField.value = '';
                    allowlistField.dispatchEvent(new Event('change'));
                }
                lastAutoGeneratedAllowlist = '';
                return;
            }

            var seen = Object.create(null);
            var domains = [];
            var paths = [];
            sourceField.value.split(/\n+/).forEach(function(line) {
                var url = extractUrl(line);
                if (!url) {
                    return;
                }
                try {
                    var parsed = new URL(url);
                    var domain = String(parsed.hostname || '').toLowerCase();
                    if (!domain || seen[domain]) {
                        domain = '';
                    }
                    if (domain) {
                        seen[domain] = true;
                        domains.push(domain);
                    }
                    if (subpathsOnly.checked) {
                        var pathname = getSubpathPrefix(parsed);
                        var hostAndPort = String(parsed.host || parsed.hostname || '').toLowerCase();
                        var pathKey = hostAndPort + pathname;
                        if (!hostAndPort || seen[pathKey]) {
                            return;
                        }
                        seen[pathKey] = true;
                        paths.push({ host: hostAndPort, path: pathname });
                    }
                } catch (error) {
                    return;
                }
            });
            lastAutoGeneratedAllowlist = subpathsOnly.checked ? buildSubpathRegex(paths) : buildHostRegex(domains);
            allowlistField.value = lastAutoGeneratedAllowlist;
            allowlistField.dispatchEvent(new Event('change'));
        }

        sameDomainOnly.addEventListener('change', syncAllowlistFromUrls);
        subpathsOnly.addEventListener('change', syncAllowlistFromUrls);
        sourceField.addEventListener('input', syncAllowlistFromUrls);
        sourceField.addEventListener('change', syncAllowlistFromUrls);
    }
})();
