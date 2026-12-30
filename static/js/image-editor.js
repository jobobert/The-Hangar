/* In-browser picture editor for every upload field named "img".
 *
 * It only ever hands a File to the form's own <input type="file">. Naming,
 * storing and deleting files stays with web2py on save (Field.store and
 * _safe_upload_delete in models/db.py), so nothing here knows about uploads/.
 *
 * window._hangarImg is set by views/_image_editor.html:
 *   limits     {"model_img": 1000, ...}  max side in px per input id, 0 = no limit
 *   cropperJs  URL of Cropper.js, fetched the first time the editor opens
 */
(function () {
    var cfg = window._hangarImg || { limits: {} };
    var DEFAULT_LIMIT = 1000;
    // Phones refuse canvases much above 16 megapixels, so larger pictures are
    // shrunk before editing. "Use as is" always keeps the original.
    var MAX_EDIT_SIDE = 4096;
    var SERVER_TYPES = /\.(jpe?g|png|gif|bmp)$/i;   // what IS_IMAGE accepts
    var state = new WeakMap();                      // input -> {source, applied}
    var dlg, cropper, cropperLoading, job;

    function limitFor(input) {
        var n = cfg.limits[input.id];
        return n === undefined ? DEFAULT_LIMIT : n;
    }

    function setFile(input, file) {
        var dt = new DataTransfer();
        if (file) dt.items.add(file);
        input.files = dt.files;
    }

    /* ---- messages beside the input ---- */

    function note(input, text, isError) {
        var box = input.parentNode.querySelector('.img-edit-note');
        if (!box) {
            box = document.createElement('div');
            box.className = 'img-edit-note';
            input.insertAdjacentElement('afterend', box);
        }
        box.replaceChildren();
        box.classList.toggle('text-danger', !!isError);
        box.append(text);
        return box;
    }

    function showReady(input, file, w, h) {
        var box = note(input, '');
        var img = document.createElement('img');
        img.alt = 'New picture';
        img.onload = function () { URL.revokeObjectURL(img.src); };
        img.src = URL.createObjectURL(file);
        var again = document.createElement('button');
        again.type = 'button';
        again.className = 'btn btn-sm btn-outline-secondary';
        again.textContent = 'Edit again';
        again.onclick = function () { open(input, state.get(input).source); };
        box.append(img, 'New picture, ' + w + ' × ' + h + '. Save the form to keep it. ', again);
    }

    /* ---- loading ---- */

    function loadCropper() {
        if (window.Cropper) return Promise.resolve();
        cropperLoading = cropperLoading || new Promise(function (ok, fail) {
            var s = document.createElement('script');
            s.src = cfg.cropperJs;
            s.onload = ok;
            s.onerror = function () { cropperLoading = null; fail(new Error('The picture editor could not be loaded.')); };
            document.head.appendChild(s);
        });
        return cropperLoading;
    }

    function decode(file) {
        return new Promise(function (ok, fail) {
            var img = new Image();
            img.onload = function () { ok(img); };
            img.onerror = function () {
                URL.revokeObjectURL(img.src);
                fail(new Error('This browser cannot open that picture. Save it as a JPEG or PNG and try again.'));
            };
            img.src = URL.createObjectURL(file);
        });
    }

    function toBlob(canvas, type, quality) {
        return new Promise(function (ok, fail) {
            canvas.toBlob(function (b) { b ? ok(b) : fail(new Error('The picture is too large for this browser to edit.')); }, type, quality);
        });
    }

    /* Some privacy settings (LibreWolf, Tor Browser, Firefox's
       resistFingerprinting) return random noise when a page reads a canvas,
       with no error. Saving that would destroy the picture, so draw a known
       colour and check that it comes back. Small differences are allowed:
       other browsers only nudge the values slightly. */
    var BLOCKED = 'This browser is blocking picture editing to prevent tracking, so nothing was changed. ' +
        'Allow this site to use canvas data (look for a picture icon in the address bar), then press Apply again. ' +
        'You can also use another browser.';

    function canvasBlocked() {
        var c = document.createElement('canvas'), want = [200, 40, 120, 255];
        c.width = c.height = 16;
        var x = c.getContext('2d');
        x.fillStyle = 'rgb(200,40,120)';
        x.fillRect(0, 0, 16, 16);
        var px = x.getImageData(0, 0, 16, 16).data;
        for (var i = 0; i < px.length; i++) if (Math.abs(px[i] - want[i % 4]) > 8) return true;
        return false;
    }

    /* Returns an object URL Cropper can work on, shrinking oversized pictures. */
    async function editableUrl(img, isJpeg) {
        var side = Math.max(img.naturalWidth, img.naturalHeight);
        if (side <= MAX_EDIT_SIDE || canvasBlocked()) return img.src;
        var k = MAX_EDIT_SIDE / side, c = document.createElement('canvas');
        c.width = Math.round(img.naturalWidth * k);
        c.height = Math.round(img.naturalHeight * k);
        c.getContext('2d').drawImage(img, 0, 0, c.width, c.height);
        var blob = await toBlob(c, isJpeg ? 'image/jpeg' : 'image/png', 0.95);
        URL.revokeObjectURL(img.src);
        return URL.createObjectURL(blob);
    }

    /* ---- the dialog ---- */

    function buildDialog() {
        dlg = document.createElement('dialog');
        dlg.className = 'img-editor';
        dlg.setAttribute('aria-labelledby', 'img-editor-title');
        dlg.innerHTML =
            '<h5 id="img-editor-title">Edit picture</h5>' +
            '<div class="img-editor-stage"></div>' +
            '<div class="img-editor-tools">' +
            '<div class="btn-group" role="group" aria-label="Crop shape">' +
            '<button type="button" class="btn btn-outline-secondary" data-ratio="">Free</button>' +
            '<button type="button" class="btn btn-outline-secondary" data-ratio="1">Square</button>' +
            '<button type="button" class="btn btn-outline-secondary" data-ratio="1.3333333333">4:3</button></div> ' +
            '<div class="btn-group" role="group" aria-label="Turn and flip">' +
            '<button type="button" class="btn btn-outline-secondary" data-turn="-90">Rotate left</button>' +
            '<button type="button" class="btn btn-outline-secondary" data-turn="90">Rotate right</button>' +
            '<button type="button" class="btn btn-outline-secondary" data-act="flip">Flip</button></div> ' +
            '<button type="button" class="btn btn-outline-secondary" data-act="reset">Reset</button></div>' +
            '<p class="img-editor-info text-muted" aria-live="polite"></p>' +
            '<div class="img-editor-actions">' +
            '<button type="button" class="btn btn-secondary" data-act="cancel">Cancel</button>' +
            '<button type="button" class="btn btn-outline-primary" data-act="asis">Use as is</button>' +
            '<button type="button" class="btn btn-primary" data-act="apply">Apply</button></div>';
        document.body.appendChild(dlg);
        dlg.addEventListener('cancel', function (e) { e.preventDefault(); cancel(); });
        dlg.addEventListener('click', onTool);
        if (window.visualViewport) {
            window.visualViewport.addEventListener('resize', place);
            window.visualViewport.addEventListener('scroll', place);
        }
    }

    /* Fit the dialog to the visible part of the page. On a phone a page wider
       than the screen would otherwise push a centred dialog out of view. */
    function place() {
        if (!dlg || !dlg.open) return;
        var v = window.visualViewport;
        if (!v || v.scale > 1.01 && dlg.dataset.placed) return;  // leave pinch-zoom alone
        var w = Math.min(900, v.width * 0.96);
        dlg.style.width = w + 'px';
        dlg.style.maxHeight = v.height * 0.96 + 'px';
        dlg.querySelector('.img-editor-stage').style.height = v.height * 0.5 + 'px';
        dlg.style.margin = '0';
        dlg.style.left = v.offsetLeft + (v.width - w) / 2 + 'px';
        dlg.style.top = v.offsetTop + Math.max(0, (v.height - dlg.offsetHeight) / 2) + 'px';
        dlg.dataset.placed = '1';
    }

    function setRatio(value) {
        dlg.querySelectorAll('[data-ratio]').forEach(function (b) {
            var on = b.dataset.ratio === value;
            b.classList.toggle('active', on);
            b.setAttribute('aria-pressed', on);
        });
        cropper.setAspectRatio(value ? Number(value) : NaN);
    }

    /* Fit the whole (possibly turned) picture in the stage and select all of it. */
    function refit() {
        var box = cropper.getContainerData(), c = cropper.getCanvasData();
        var k = Math.min(box.width / c.naturalWidth, box.height / c.naturalHeight, 1);
        var w = c.naturalWidth * k, h = c.naturalHeight * k;
        cropper.setCanvasData({ left: (box.width - w) / 2, top: (box.height - h) / 2, width: w, height: h });
        cropper.crop();
        cropper.setCropBoxData({ left: (box.width - w) / 2, top: (box.height - h) / 2, width: w, height: h });
    }

    function onTool(e) {
        var b = e.target.closest('button');
        if (!b || !cropper || !job || job.busy) return;
        if (b.dataset.act === 'cancel') return cancel();
        if (!job.ready) return;
        if ('ratio' in b.dataset) return setRatio(b.dataset.ratio);
        if (b.dataset.turn) {
            cropper.clear();
            cropper.rotate(Number(b.dataset.turn));
            return refit();
        }
        if (b.dataset.act === 'flip') {
            // Scale is applied before rotation, so a sideways picture flips on the other axis.
            var d = cropper.getImageData();
            if ((d.rotate || 0) % 180) cropper.scaleY(-(d.scaleY || 1));
            else cropper.scaleX(-(d.scaleX || 1));
        }
        if (b.dataset.act === 'reset') { cropper.reset(); setRatio(''); }
        if (b.dataset.act === 'asis') finish(job.source, job.width, job.height);
        if (b.dataset.act === 'apply') apply();
    }

    function close() {
        if (cropper) { cropper.destroy(); cropper = null; }
        if (job && job.url) URL.revokeObjectURL(job.url);
        job = null;
        dlg.querySelector('.img-editor-stage').replaceChildren();
        if (dlg.open) dlg.close();
    }

    function cancel() {
        // Go back to whatever was chosen before this edit, or to nothing.
        var s = state.get(job.input);
        setFile(job.input, s ? s.applied : null);
        close();
    }

    function finish(file, w, h) {
        var input = job.input;
        state.set(input, { source: job.source, applied: file });
        setFile(input, file);
        showReady(input, file, w, h);
        close();
    }

    function hasTransparency(canvas) {
        var px = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data;
        for (var i = 3; i < px.length; i += 4) if (px[i] < 250) return true;
        return false;
    }

    function shrink(canvas, limit) {
        var side = Math.max(canvas.width, canvas.height);
        if (!limit || side <= limit) return canvas;
        var c = document.createElement('canvas'), k = limit / side;
        c.width = Math.max(1, Math.round(canvas.width * k));
        c.height = Math.max(1, Math.round(canvas.height * k));
        var x = c.getContext('2d');
        x.imageSmoothingQuality = 'high';
        x.drawImage(canvas, 0, 0, c.width, c.height);
        return c;
    }

    async function apply() {
        var info = dlg.querySelector('.img-editor-info');
        job.busy = true;
        try {
            if (canvasBlocked()) throw new Error(BLOCKED);
            // Not Cropper's maxWidth: that shrinks the whole picture before
            // cropping, so a tight crop of a big photo would lose detail.
            var canvas = cropper.getCroppedCanvas({ imageSmoothingQuality: 'high' });
            if (!canvas) throw new Error('Select part of the picture first.');
            canvas = shrink(canvas, job.limit);
            var png = !job.isJpeg && hasTransparency(canvas);
            var blob = await toBlob(canvas, png ? 'image/png' : 'image/jpeg', 0.9);
            // The extension has to match the content: IS_IMAGE picks its parser by it.
            var base = job.source.name.replace(/\.[^.]*$/, '').slice(0, 60) || 'picture';
            var file = new File([blob], base + (png ? '.png' : '.jpg'), { type: blob.type });
            finish(file, canvas.width, canvas.height);
        } catch (err) {
            job.busy = false;
            info.textContent = err.message;
            info.className = 'img-editor-info text-danger';
            place();
        }
    }

    async function open(input, file) {
        var limit = limitFor(input), img;
        try {
            img = await decode(file);
        } catch (err) {
            state.delete(input);
            setFile(input, null);
            return note(input, err.message, true);
        }
        var w = img.naturalWidth, h = img.naturalHeight;
        var fits = !limit || (w <= limit && h <= limit);

        if (/\.gif$/i.test(file.name)) {
            // Editing would keep only the first frame, so GIFs go through untouched.
            URL.revokeObjectURL(img.src);
            if (fits) {
                state.set(input, { source: file, applied: file });
                return note(input, 'GIFs are uploaded as they are, so any animation is kept.');
            }
            state.delete(input);
            setFile(input, null);
            return note(input, 'This GIF is ' + w + ' × ' + h + '. The limit here is ' + limit + ' pixels, and GIFs cannot be resized in the editor.', true);
        }

        if (!dlg) buildDialog();
        var isJpeg = file.type === 'image/jpeg';
        job = { input: input, source: file, limit: limit, width: w, height: h, isJpeg: isJpeg };
        try {
            await loadCropper();
            job.url = await editableUrl(img, isJpeg);
        } catch (err) {
            job = null;
            var s = state.get(input);
            setFile(input, s ? s.applied : null);
            return note(input, err.message, true);
        }

        var asIs = fits && SERVER_TYPES.test(file.name);
        var asIsButton = dlg.querySelector('[data-act=asis]');
        asIsButton.hidden = !asIs;
        // With no size limit (the Images library) keeping the original is the normal choice.
        asIsButton.className = 'btn ' + (asIs && !limit ? 'btn-primary' : 'btn-outline-primary');
        dlg.querySelector('[data-act=apply]').className = 'btn ' + (asIs && !limit ? 'btn-outline-primary' : 'btn-primary');

        var text = 'Original: ' + w + ' × ' + h + '.';
        if (limit && !fits) text += ' It will be resized to fit ' + limit + ' pixels.';
        if (!limit && Math.max(w, h) > MAX_EDIT_SIDE) text += ' Edited copies are at most ' + MAX_EDIT_SIDE + ' pixels; Use as is keeps the full size.';
        var info = dlg.querySelector('.img-editor-info');
        info.textContent = text;
        info.className = 'img-editor-info text-muted';

        dlg.showModal();
        delete dlg.dataset.placed;
        place();
        var el = document.createElement('img');
        el.alt = 'Picture being edited';
        dlg.querySelector('.img-editor-stage').replaceChildren(el);
        el.src = job.url;
        cropper = new window.Cropper(el, {
            viewMode: 1, dragMode: 'move', autoCropArea: 1, background: false,
            // Browsers already turn photos upright from their EXIF data.
            checkOrientation: false,
            ready: function () { job.ready = true; setRatio(''); }
        });
        (asIs && !limit ? asIsButton : dlg.querySelector('[data-act=apply]')).focus({ preventScroll: true });
    }

    /* ---- pictures that are already saved ---- */

    /* Stored names are table.field.id.<encoded original name>.ext. Always start
       from the original name: reusing the stored one would encode it again and
       make it longer on every edit. */
    function originalName(stored) {
        var parts = stored.split('.'), ext = parts.pop(), enc = parts.slice(3).join('.');
        try {
            var bytes;
            if (/^([0-9a-f]{2})+$/i.test(enc)) {
                bytes = Uint8Array.from(enc.match(/../g), function (x) { return parseInt(x, 16); });
            } else {
                bytes = Uint8Array.from(atob(enc.replace(/-/g, '+').replace(/_/g, '/')), function (c) { return c.charCodeAt(0); });
            }
            var name = new TextDecoder('utf-8', { fatal: true }).decode(bytes);
            if (name) return name;
        } catch (e) { /* cut-off name: fall through */ }
        return 'picture.' + ext;
    }

    async function editSaved(input, url, button) {
        button.disabled = true;
        try {
            var res = await fetch(url);
            // default/download redirects to a placeholder when the file is gone.
            if (!res.ok || res.redirected) throw new Error('The saved picture file is missing. Choose a new one instead.');
            var blob = await res.blob();
            var stored = decodeURIComponent(new URL(url, location.href).pathname.split('/').pop());
            await open(input, new File([blob], originalName(stored), { type: blob.type }));
        } catch (err) {
            note(input, err.message, true);
        }
        button.disabled = false;
    }

    function addEditButtons() {
        document.querySelectorAll('input[type=file][name=img]').forEach(function (input) {
            // Library picture URLs are pasted into notes. Replacing one would
            // change its URL and break those links, so they are not re-editable.
            if (input.dataset.imgEdit || input.id === 'images_img') return;
            input.dataset.imgEdit = '1';
            var link = input.parentNode.querySelector('a[href*="/download/"]');
            if (!link || /\.gif$/i.test(link.pathname)) return;
            var b = document.createElement('button');
            b.type = 'button';
            b.className = 'btn btn-sm btn-outline-secondary img-edit-saved';
            b.textContent = 'Edit current picture';
            b.onclick = function () { editSaved(input, link.href, b); };
            input.parentNode.appendChild(b);
        });
    }

    document.addEventListener('change', function (e) {
        var input = e.target;
        if (!input.matches || !input.matches('input[type=file][name=img]')) return;
        if (input.files.length) return open(input, input.files[0]);
        state.delete(input);
        note(input, '');
    });
    jQuery(addEditButtons);
    jQuery(document).ajaxComplete(function () { setTimeout(addEditButtons); });
})();
