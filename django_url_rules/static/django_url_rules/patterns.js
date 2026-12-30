(() => {
    function splitFilterPatterns(value) {
        return [...new Set((value || '').split(/\r?\n/).map(line => line.trim()).filter(Boolean))];
    }

    function isSimpleFilterPattern(pattern) {
        return /^[\w.*:-]+$/.test(pattern);
    }

    function compilePattern(pattern) {
        // Python accepts leading flags. Browsers take these as a separate
        // constructor argument. Scoped groups must keep their original scope.
        const flags = pattern.match(/^\(\?([ims]+)\)/);
        return new RegExp(pattern.slice(flags?.[0].length || 0), flags?.[1]);
    }

    function validateRegexPattern(pattern) {
        if (!pattern || isSimpleFilterPattern(pattern)) {
            return '';
        }

        try {
            compilePattern(pattern);
        } catch (error) {
            return error && error.message ? error.message : 'Invalid regex';
        }
        return '';
    }

    // Django can render the form media before or after a page's own scripts.
    Object.assign(window.URLRules ??= {}, {splitFilterPatterns, isSimpleFilterPattern, compilePattern, validateRegexPattern});
})();
