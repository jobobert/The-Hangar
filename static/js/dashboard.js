/* The bench dashboard. Each [data-dash] box is a section that can be fetched or
 * posted on its own (default/dashboard_section). A poll compares fingerprints
 * and reloads only the sections that changed, here or on another device. */
(function () {
    var cfg = window._dash, seen = cfg.fingerprints, POLL = 10000;
    var checking = false, misses = 0, lastOk = new Date(), activeTab = null, saving = {};

    function box(name) { return document.getElementById('dash-' + name); }
    function url(name) { return cfg.section + '/' + name + (cfg.model ? '/' + cfg.model : ''); }

    // ---- Sections ----
    function put(name, html, xhr) {
        $(box(name)).html(html);
        if (xhr) $.web2py.after_ajax(xhr);    // shows the message
        if (name === 'more' && activeTab && document.getElementById(activeTab)) $('#' + activeTab).tab('show');
        if (name === 'fleet') showCurrent();
        draw();
    }

    // On a phone the models are a sideways strip: show the open one.
    function showCurrent() {
        var strip = document.querySelector('.dash-fleet'), on = strip && strip.querySelector('.dash-on');
        if (on) strip.scrollLeft = on.offsetLeft - strip.offsetLeft - (strip.clientWidth - on.offsetWidth) / 2;
    }

    // Reloading replaces what is on screen, so leave a section alone in use.
    function inUse(name) {
        var el = box(name);
        if (saving[name] || el.querySelector('.dash-editing') || el.querySelector(':popover-open')) return true;
        return Array.from(el.querySelectorAll('input, textarea, select')).some(function (f) {
            if (f.type === 'hidden' || f.type === 'submit') return false;
            if (f.type === 'checkbox') return f.checked !== f.defaultChecked;
            if (f.tagName === 'SELECT') return f.value !== '' || f === document.activeElement;
            return f.value !== f.defaultValue;
        });
    }

    function reload(name, fingerprint) {
        var focused = box(name).contains(document.activeElement) ? document.activeElement.name : '';
        $.get(url(name)).done(function (html) {
            if (inUse(name)) return;    // typing started meanwhile; the next check tries again
            seen[name] = fingerprint;
            put(name, html);
            var again = focused && box(name).querySelector('input[type=text][name="' + focused + '"]');
            if (again) again.focus({ preventScroll: true });
        });
    }

    function check(saved) {
        if (checking && !saved) return;
        checking = true;
        $.ajax({ url: cfg.version, dataType: 'json', cache: false, timeout: 20000 }).done(function (data) {
            misses = 0;
            lastOk = new Date();
            if (data.gone) return location.assign(cfg.home);
            Object.keys(data.sections).forEach(function (name) {
                // The reply to a save is already on screen, with its Undo.
                if (name === saved) seen[name] = data.sections[name];
                else if (seen[name] !== data.sections[name] && !inUse(name)) reload(name, data.sections[name]);
            });
        }).fail(function () { misses++; }).always(function () {
            checking = false;
            var note = document.querySelector('.dash-stale');
            note.hidden = misses < 2;
            if (misses >= 2) note.textContent = 'Not connected. Last updated ' +
                lastOk.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) + '.';
        });
    }

    document.addEventListener('submit', function (e) {
        var home = e.target.closest('[data-dash]');
        if (!home) return;
        e.preventDefault();
        var name = home.dataset.dash, data = new FormData(e.target);
        if (saving[name]) return;
        if (e.submitter && e.submitter.name) data.append(e.submitter.name, e.submitter.value);
        saving[name] = true;
        $.web2py.hide_flash();
        $.ajax({
            url: url(name), type: 'POST', data: data, processData: false, contentType: false,
            headers: { 'web2py-component-element': home.id }
        }).done(function (html, status, xhr) {
            put(name, html, xhr);
            check(name);
            // The display measures its pages a moment later.
            if (name === 'display') [2500, 5000].forEach(function (ms) { setTimeout(check, ms); });
        }).fail(function () {
            $.web2py.flash('Not saved: the server did not answer. Nothing you typed was lost, so try again.');
        }).always(function () { saving[name] = false; });
    });

    // ---- Search for a model to add ----
    var findTimer = null;

    function find(input) {
        var text = input.value.trim(), out = input.form.querySelector('.dash-found');
        clearTimeout(findTimer);
        if (!text) return out.replaceChildren();
        $.get(cfg.find, { q: text }).done(function (html) {
            if (input.value.trim() === text) $(out).html(html);    // else a later search is on its way
        }).fail(function () { out.textContent = 'Search did not work. Try again.'; });
    }

    document.addEventListener('input', function (e) {
        if (!e.target.matches('.dash-find input')) return;
        clearTimeout(findTimer);
        findTimer = setTimeout(find, 250, e.target);
    });
    // Enter searches; it must not add whichever model happens to be first.
    document.addEventListener('keydown', function (e) {
        if (e.key !== 'Enter' || !e.target.matches('.dash-find input')) return;
        e.preventDefault();
        find(e.target);
    });

    // ---- Field notes ----
    document.addEventListener('click', function (e) {
        var b = e.target.closest('[data-dash-edit], [data-dash-cancel]');
        if (!b) return;
        var panel = b.closest('.dash-panel');
        if (b.hasAttribute('data-dash-edit')) {
            panel.classList.add('dash-editing');
            panel.querySelector('textarea').focus();
        } else {
            panel.classList.remove('dash-editing');
            panel.querySelector('form').reset();
            reload('fieldnotes');    // may have changed elsewhere while it was open
        }
    });

    $(document).on('shown.bs.tab', '#tab-list a', function () { activeTab = this.id; });

    // ---- Wiring diagram ----
    var viz = null, zoom = document.querySelector('.dash-zoom'), scale = 0;

    function draw() {
        document.querySelectorAll('.dash-wire:not([data-drawn])').forEach(function (el) {
            el.dataset.drawn = '1';
            viz = viz || Viz.instance();
            viz.then(function (v) {
                el.replaceChildren(v.renderSVGElement(el.dataset.dot));
                if (zoom.open) openZoom();
            }).catch(function (err) { el.textContent = 'Diagram error: ' + err; });
        });
    }

    function size() {
        var svg = zoom.querySelector('svg'), stage = zoom.querySelector('.dash-zoom-stage');
        if (!svg) return;
        var v = svg.viewBox.baseVal, fit = Math.min(stage.clientWidth / v.width, stage.clientHeight / v.height);
        svg.setAttribute('width', v.width * fit * Math.pow(1.4, scale));
        svg.setAttribute('height', v.height * fit * Math.pow(1.4, scale));
    }

    function openZoom() {
        var svg = document.querySelector('.dash-wire svg');
        if (!svg) return;
        zoom.querySelector('.dash-zoom-stage').replaceChildren(svg.cloneNode(true));
        if (!zoom.open) { scale = 0; zoom.showModal(); }
        size();
    }

    if (zoom) {
        document.addEventListener('click', function (e) {
            if (e.target.closest('[data-wire-zoom], .dash-wire svg')) openZoom();
        });
        zoom.addEventListener('click', function (e) {
            var b = e.target.closest('[data-zoom]');
            if (!b) return;
            if (b.dataset.zoom === 'close') return zoom.close();
            scale = b.dataset.zoom === 'fit' ? 0 : Math.max(0, Math.min(8, scale + (b.dataset.zoom === 'in' ? 1 : -1)));
            size();
        });
        window.addEventListener('resize', function () { if (zoom.open) size(); });
    }

    showCurrent();
    draw();
    setInterval(function () { if (!document.hidden) check(); }, POLL);
    document.addEventListener('visibilitychange', function () { if (!document.hidden) check(); });
})();
