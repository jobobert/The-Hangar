# The bench dashboard (default/dashboard). The page is a set of sections, each
# its own view in views/dash/. A section is rendered the same way for the first
# page load, for a refresh and after a form in it is saved, and its fingerprint
# is a hash of that same output, so anything that changes what a section shows
# also refreshes it on every other device.

import hashlib as _dash_hashlib

DASH_MODEL_SECTIONS = ('fleet', 'head', 'display', 'diagram', 'fieldnotes', 'todos', 'log', 'more')
DASH_OVERVIEW_SECTIONS = ('display', 'overview')

# Status moves offered on the dashboard: state id -> (previous, next). The same
# moves as model/flowchart, without Retired: that takes a model off the
# dashboard, so it stays on the model page.
DASH_STEPS = {2: (None, 3), 3: (2, 4), 4: (3, 5), 5: (4, 6), 6: (5, 7), 7: (6, 5)}


def change_model_state(model, state_id):
    """Set a model's state and log the change."""
    old = model.modelstate
    new = db.modelstate(state_id)
    db(db.model.id == model.id).update(modelstate=new.id)
    log_activity(model.id, 'StateChange', "State changed from **{}** to **{}**".format(
        old.name if old else 'Unknown', new.name))
    return new


def dash_text_hash(text):
    """Hash of a text field, ignoring line-ending differences."""
    return _dash_hashlib.sha1((text or '').replace('\r\n', '\n').encode('utf8')).hexdigest()[:12]


def _dash_todo_counts(model_ids):
    """{model id: (open todos, critical ones)}"""
    counts = {}
    for t in db(db.todo.model.belongs(model_ids) & (db.todo.complete != True)).select(
            db.todo.model, db.todo.critical):
        total, critical = counts.get(t.model, (0, 0))
        counts[t.model] = (total + 1, critical + (1 if t.critical else 0))
    return counts


def dash_find(text, limit=10):
    """Models matching every word, in the name, maker or type. Names that start
    with the text come first."""
    query = db.model.modelstate != 1
    for word in text.split():
        query &= (db.model.name.contains(word) | db.model.manufacturer.contains(word) |
                  db.model.modeltype.contains(word))
    rows = db(query).select(db.model.id, db.model.name, db.model.modelstate, db.model.modeltype,
                            db.model.manufacturer, db.model.selected, orderby=db.model.name)
    text = text.lower()
    rows = sorted(rows, key=lambda m: (not m.name.lower().startswith(text), text not in m.name.lower()))
    return dict(found=rows[:limit], total=len(rows))


def _dash_fleet(model):
    models = db(fleetQuery()).select(db.model.ALL, orderby=db.model.name)
    return dict(models=models, counts=_dash_todo_counts([m.id for m in models]))


def _dash_overview(model):
    data = _dash_fleet(None)
    fleet_ids = [m.id for m in data['models']]
    open_critical = (db.todo.critical == True) & (db.todo.complete != True) & (db.todo.model == db.model.id)
    critical, elsewhere = {}, []
    for row in db(open_critical & (db.model.modelstate != 1)).select(
            db.todo.id, db.todo.todo, db.model.id, db.model.name, orderby=db.model.name | db.todo.id):
        if row.model.id in fleet_ids:
            critical.setdefault(row.model.id, []).append(row.todo.todo)
        else:
            elsewhere.append(row)
    return dict(data, critical=critical, elsewhere=elsewhere)


def _dash_head(model):
    back, ahead = DASH_STEPS.get(model.modelstate, (None, None))
    return dict(back=db.modelstate(back) if back else None, ahead=db.modelstate(ahead) if ahead else None)


def _dash_diagram(model):
    return dict(show=bool(model.diagram) or 'diagram' in model_card_controllers(model))


def _dash_todos(model):
    return dict(todos=db((db.todo.model == model.id) & (db.todo.complete != True)).select(
        orderby=~db.todo.critical | db.todo.id))


def _dash_log(model):
    return dict(notes=db((db.activity.model == model.id) & (db.activity.activitytype == 'Note')).select(
        orderby=~db.activity.activitydate | ~db.activity.id, limitby=(0, 10)))


def _dash_more(model):
    photo_form = SQLFORM(db.model, model.id, fields=['img'], upload=URL('default', 'download'),
                         showid=False, formstyle='divs')
    if photo_form.process(session=None, formname='dashphoto').accepted:
        response.flash = "Photo Updated"
        photo_form = SQLFORM(db.model, model.id, fields=['img'], upload=URL('default', 'download'),
                             showid=False, formstyle='divs')
    elif photo_form.errors:
        response.flash = "Error Updating Photo: %s" % photo_form.errors.img
    return dict(
        photo_form=photo_form,
        components=db((db.model_component.model == model.id) &
                      (db.component.id == db.model_component.component)).select(
                          orderby=db.component.componenttype | db.component.name),
        tools=db((db.model_tool.model == model.id) & (db.tool.id == db.model_tool.tool)).select(
            orderby=db.tool.name),
        attachments=db(db.attachment.model == model.id).select(orderby=db.attachment.name),
        switches=model_switch_list(model.id))


_DASH_DATA = dict(fleet=_dash_fleet, overview=_dash_overview, head=_dash_head, diagram=_dash_diagram,
                  fieldnotes=lambda model: {}, todos=_dash_todos, log=_dash_log, more=_dash_more)


def dash_section(name, model, **extra):
    """One section's HTML. extra carries what only the form reply needs."""
    data = dict(model=model, undo=None, editing=False, draft=None)
    data.update(_DASH_DATA[name](model))
    data.update(extra)
    return response.render('dash/%s.load' % name, data)


def dash_render(model):
    """{section: HTML} for the open model, or for the overview without one."""
    return {n: dash_section(n, model) for n in (DASH_MODEL_SECTIONS if model else DASH_OVERVIEW_SECTIONS)}


def dash_fingerprints(sections):
    return {n: _dash_hashlib.sha1(html.encode('utf8') if isinstance(html, str) else html).hexdigest()[:12]
            for n, html in sections.items()}


# ---- Forms. Each returns extra view values for its section's reply. ----

def _dash_post_select(model):
    """Add a model to the dashboard, or take it off."""
    if not (request.post_vars.add or request.post_vars.remove):
        return {}
    model_id = VerifyTableID('model', request.post_vars.add or request.post_vars.remove)
    if model_id:
        on = bool(request.post_vars.add)
        db(db.model.id == model_id).update(selected=on)
        response.flash = '%s %s the dashboard' % (db.model(model_id).name, 'is on' if on else 'is off')
    return {}


def _dash_post_head(model):
    if not request.post_vars.step:
        return _dash_post_select(model)
    moves = {str(s): s for s in DASH_STEPS.get(model.modelstate, ()) if s}
    step = moves.get(request.post_vars.step)
    if step:
        response.flash = 'Now %s' % change_model_state(model, step).name
    else:
        response.flash = 'The status was already changed on another device'
    return {}


def _dash_post_fieldnotes(model):
    text = request.post_vars.fieldnotes or ''
    if request.post_vars.base != dash_text_hash(model.fieldnotes) and dash_text_hash(text) != dash_text_hash(model.fieldnotes):
        response.flash = 'Not saved yet: these notes were changed on another device'
        return dict(editing=True, draft=text)
    db(db.model.id == model.id).update(fieldnotes=text)
    response.flash = 'Field notes saved'
    return {}


def _dash_post_todos(model):
    pv = request.post_vars
    if pv.done or pv.undo:
        todo_id = VerifyTableID('todo', pv.done or pv.undo)
        todo = db.todo(todo_id) if todo_id else None
        if todo and todo.model == model.id:
            todo.update_record(complete=bool(pv.done))
            return dict(undo=todo if pv.done else None)
    elif (pv.todo or '').strip():
        db.todo.insert(todo=pv.todo.strip(), model=model.id, critical=bool(pv.critical), complete=False)
        response.flash = 'Todo added'
    return {}


def _dash_post_log(model):
    if (request.post_vars.notes or '').strip():
        log_activity(model.id, 'Note', request.post_vars.notes.strip())
        response.flash = 'Added to the work log'
    return {}


def _dash_post_more(model):
    if request.post_vars.flight:
        log_activity(model.id, 'Flight')
        response.flash = '%s logged' % activity_type_label('Flight', model.modeltype)
    return {}   # the photo form is handled where it is built


DASH_POST = dict(fleet=_dash_post_select, overview=_dash_post_select, head=_dash_post_head,
                 fieldnotes=_dash_post_fieldnotes, todos=_dash_post_todos, log=_dash_post_log,
                 more=_dash_post_more)


# ---- The display (default/display): a view-only screen that cannot scroll. ----
# One row holds what it shows. The dashboard's controller writes it; the display
# polls it, and reports back what only it can know: how many pages the content
# makes on its screen, and how much of a diagram fits.

db.define_table('wall_display',
    # A plain id, not a reference: a reference would delete this row with its model.
    Field('model_id', type='integer'),
    Field('panel', type='string', default='all'),
    Field('rev', type='integer', default=1),        # changes with model or panel
    Field('page_no', type='integer', default=0),
    Field('page_count', type='integer', default=0),      # 0 = not reported yet
    Field('zoom', type='integer', default=0),
    Field('pan_x', type='double', default=.5),      # centre of the picture, 0 to 1
    Field('pan_y', type='double', default=.5),
    Field('fit_x', type='double', default=1.0),     # part of the picture seen at zoom 0,
    Field('fit_y', type='double', default=1.0),     # over 1 when there is space to spare
    Field('seen_at', type='datetime'),
)

DISPLAY_PANELS = (('summary', 'Summary'), ('wiring', 'Wiring'), ('todos', 'Todos'), ('fieldnotes', 'Field notes'))
DISPLAY_ZOOM_STEP = 1.4
DISPLAY_ZOOM_MAX = 7
_DISPLAY_START = dict(page_no=0, page_count=0, zoom=0, pan_x=.5, pan_y=.5, fit_x=1.0, fit_y=1.0)


def display_row():
    row = db(db.wall_display).select(limitby=(0, 1), orderby=db.wall_display.id).first()
    return row or db.wall_display(db.wall_display.insert(model_id=None))


def display_shown(row):
    """(model, panel) really on screen. A model that has left the dashboard, or a
    diagram that is gone, falls back instead of leaving a blank screen."""
    model = db((db.model.id == row.model_id) & fleetQuery()).select(db.model.ALL).first() if row.model_id else None
    if not model or row.panel == 'all':
        return None, 'all'
    if row.panel == 'wiring' and not model.diagram:
        return model, 'summary'
    return model, row.panel


def display_connected(row):
    return bool(row.seen_at) and abs((request.now - row.seen_at).total_seconds()) < 90


def display_content(model, panel):
    data = dict(model=model, panel=panel)
    if panel == 'all':
        data.update(_dash_overview(None))
    else:
        data.update(_dash_todos(model))
    return response.render('dash/screen.load', data)


def _display_span(row, axis):
    """Part of the picture visible along an axis at the current zoom, at most 1."""
    return min(1, row['fit_' + axis] / DISPLAY_ZOOM_STEP ** row.zoom)


def _display_clamp(row, axis, value):
    half = _display_span(row, axis) / 2
    return max(half, min(1 - half, value))


def _dash_display(model):
    row = display_row()
    shown, panel = display_shown(row)
    return dict(row=row, shown=shown, panel=panel, connected=display_connected(row),
                can_pan={a: _display_span(row, a) < .999 for a in 'xy'})


def _dash_post_display(model):
    pv, row = request.post_vars, display_row()
    shown, panel = display_shown(row)
    if pv.show:
        # Only a model on the dashboard; keep the view if it has it.
        if model and model.selected and model.modelstate != 1:
            keep = panel if panel != 'all' else 'summary'
            row.update_record(model_id=model.id, panel=keep, rev=row.rev + 1, **_DISPLAY_START)
        else:
            response.flash = 'Put this model on the dashboard first'
    elif pv.panel == 'all' or (shown or model) and pv.panel in dict(DISPLAY_PANELS):
        target = shown or model
        row.update_record(model_id=target.id if target else row.model_id, panel=pv.panel,
                          rev=row.rev + 1, **_DISPLAY_START)
    elif pv.page in ('1', '-1'):
        row.update_record(page_no=max(0, min(max(row.page_count, 1) - 1, row.page_no + int(pv.page))))
    elif pv.zoom in ('1', '-1', '0'):
        row.zoom = max(0, min(DISPLAY_ZOOM_MAX, row.zoom + int(pv.zoom))) if pv.zoom != '0' else 0
        row.update_record(zoom=row.zoom, pan_x=_display_clamp(row, 'x', row.pan_x),
                          pan_y=_display_clamp(row, 'y', row.pan_y))
    elif pv.move in ('left', 'right', 'up', 'down'):
        axis = 'x' if pv.move in ('left', 'right') else 'y'
        step = _display_span(row, axis) * .4 * (-1 if pv.move in ('left', 'up') else 1)
        row.update_record(**{'pan_' + axis: _display_clamp(row, axis, row['pan_' + axis] + step)})
    return {}


_DASH_DATA['display'] = _dash_display
DASH_POST['display'] = _dash_post_display
