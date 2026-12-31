/* The display: polls what to show, fits it to this screen, and reports the page
 * count and diagram fit so the controller on the dashboard can offer them. */
(function () {
    var cfg = window._display, screen = document.getElementById('screen'), POLL = 2000;
    var state = {}, reported = '', polls = 0, misses = 0, lastOk = new Date(), viz = null, picture = null;

    function clock(d) { return d.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }); }

    function poll() {
        var q = new URLSearchParams({ rev: state.rev || '', fp: state.fp || '' });
        if (polls % 5 === 0) q.set('full', 1);
        if (polls % 15 === 0) q.set('beat', 1);
        var stop = new AbortController(), timer = setTimeout(function () { stop.abort(); }, 20000);
        fetch(cfg.state + '?' + q, { cache: 'no-store', signal: stop.signal }).then(function (r) {
            if (!r.ok) throw r.status;
            return r.json();
        }).then(function (now) {
            polls++;
            misses = 0;
            lastOk = new Date();
            if (now.build !== cfg.build) return location.reload();    // the site was updated
            var html = now.html;
            delete now.html;
            var before = JSON.stringify(state);
            Object.assign(state, now);
            if (html !== undefined) show(html);
            else if (JSON.stringify(state) !== before || !reported) fit();
        }).catch(function () { misses++; }).then(function () {
            clearTimeout(timer);
            var lost = document.getElementById('screen-lost');
            lost.hidden = misses < 3;
            lost.textContent = 'Not connected. Last updated ' + clock(lastOk) + '.';
            setTimeout(poll, POLL);
        });
    }

    function show(html) {
        screen.innerHTML = html;
        picture = null;
        reported = '';
        screen.querySelectorAll('img').forEach(function (img) {
            img.onload = fit;
            img.onerror = function () {    // the file is missing
                img.onerror = null;
                if (!img.closest('.scr-pic')) return img.remove();
                img.className = 'scr-blank';
                img.src = cfg.blank;
            };
        });
        var wire = screen.querySelector('.scr-wire');
        if (!wire) return fit();
        viz = viz || Viz.instance();
        viz.then(function (v) {
            var svg = v.renderSVGElement(wire.dataset.dot), box = svg.viewBox.baseVal;
            picture = { x: box.x, y: box.y, w: box.width, h: box.height };
            wire.replaceChildren(svg);
            fit();
        }).catch(function (err) { wire.textContent = 'Diagram error: ' + err; });
    }

    function fit() {
        var pages = 1, fits = [1, 1];
        if (screen.querySelector('.scr-tiles')) pages = tiles();
        else if (screen.querySelector('.scr-flow')) pages = flow();
        else if (screen.querySelector('.scr-summary')) summary();
        else if (screen.querySelector('.scr-wire')) {
            if (!picture) return;    // still drawing
            fits = wiring();
        }
        var label = document.getElementById('screen-page');
        label.hidden = pages < 2;
        label.textContent = page(pages) + 1 + ' of ' + pages;
        report(pages, fits);
    }

    function page(pages) { return Math.min(state.page || 0, pages - 1); }

    function report(pages, fits) {
        var body = new URLSearchParams({ rev: state.rev, pages: pages, fit_x: fits[0].toFixed(4), fit_y: fits[1].toFixed(4) });
        if (String(body) === reported) return;
        reported = String(body);
        fetch(cfg.report, { method: 'POST', body: body }).then(function (r) { if (!r.ok) throw r.status; })
            .catch(function () { reported = ''; });    // sent again with the next change
    }

    function flow() {
        var el = screen.querySelector('.scr-flow');
        el.style.transform = '';
        el.style.columnWidth = el.clientWidth + 'px';
        var step = el.clientWidth + parseFloat(getComputedStyle(el).columnGap);
        var pages = Math.max(1, Math.round((el.scrollWidth + step - el.clientWidth) / step));
        el.style.transform = 'translateX(' + -page(pages) * step + 'px)';
        return pages;
    }

    function tiles() {
        var grid = screen.querySelector('.scr-tiles'), all = Array.from(grid.children);
        var wide = innerWidth >= innerHeight, maxCols = wide ? 4 : 2, maxRows = wide ? 2 : 4, per = maxCols * maxRows;
        var pages = Math.max(1, Math.ceil(all.length / per)), n = Math.min(all.length, per), best = 0, cols = 1;
        grid.style.marginBottom = pages > 1 ? '2.6rem' : '';    // room for the page number
        for (var c = 1; c <= maxCols; c++) {
            var rows = Math.ceil(n / c), size = Math.min(grid.clientWidth / c, grid.clientHeight / rows * 1.3);
            if (rows <= maxRows && size > best) { best = size; cols = c; }
        }
        grid.style.gridTemplateColumns = 'repeat(' + cols + ', minmax(0, 1fr))';
        grid.style.gridTemplateRows = 'repeat(' + Math.max(1, Math.ceil(n / cols)) + ', minmax(0, 1fr))';
        all.forEach(function (t, i) { t.hidden = Math.floor(i / per) !== page(pages); });
        return pages;
    }

    // One page only: drop whole todos from the end, and say what is left out.
    function summary() {
        var clip = screen.querySelector('.scr-box-todos .scr-clip'), more = clip.nextElementSibling;
        var items = Array.from(clip.querySelectorAll('li')), left = 0;
        items.forEach(function (li) { li.hidden = false; });
        more.hidden = true;
        while (clip.scrollHeight > clip.clientHeight + 1 && left < items.length - 1) {
            more.hidden = false;
            items[items.length - 1 - left++].hidden = true;
            more.textContent = 'and ' + left + ' more';
        }
        var notes = screen.querySelector('.scr-box-notes .scr-clip'), rest = notes.nextElementSibling;
        rest.hidden = true;
        if (notes.scrollHeight > notes.clientHeight + 1) {
            rest.hidden = false;
            rest.textContent = 'Continues in Field notes';
        }
    }

    function wiring() {
        var svg = screen.querySelector('.scr-wire svg'), stage = svg.parentNode;
        var scale = Math.min(stage.clientWidth / picture.w, stage.clientHeight / picture.h);
        var fits = [stage.clientWidth / scale / picture.w, stage.clientHeight / scale / picture.h];
        function span(part, centre) {
            var seen = part / state.zoom;
            return [seen >= 1 ? (1 - seen) / 2 : Math.max(0, Math.min(1 - seen, centre - seen / 2)), seen];
        }
        var x = span(fits[0], state.pan_x), y = span(fits[1], state.pan_y);
        svg.setAttribute('viewBox', [picture.x + x[0] * picture.w, picture.y + y[0] * picture.h,
            x[1] * picture.w, y[1] * picture.h].join(' '));
        return fits;
    }

    addEventListener('resize', fit);
    document.fonts.ready.then(fit);
    // Browsers only allow full screen after a tap or click.
    document.addEventListener('click', function () {
        if (document.fullscreenElement) document.exitFullscreen();
        else if (document.documentElement.requestFullscreen) document.documentElement.requestFullscreen();
    });
    // Keeps the screen on, where the browser allows it (https or localhost only).
    function awake() {
        if (navigator.wakeLock && !document.hidden) navigator.wakeLock.request('screen').catch(function () {});
    }
    awake();
    document.addEventListener('visibilitychange', awake);
    poll();
})();
