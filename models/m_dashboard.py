# The bench dashboard (default/dashboard). The page is a set of sections, each
# its own view in views/dash/. A section is rendered the same way for the first
# page load, for a refresh and after a form in it is saved, and its fingerprint
# is a hash of that same output, so anything that changes what a section shows
# also refreshes it on every other device.

import hashlib as _dash_hashlib

DASH_MODEL_SECTIONS = ('fleet', 'head', 'diagram', 'fieldnotes', 'todos', 'log', 'more')
DASH_OVERVIEW_SECTIONS = ('overview',)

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


def _dash_addable():
    """Models that could be put on the dashboard: not retired, not on it yet."""
    return db((db.model.selected != True) & (db.model.modelstate != 1)).select(
        db.model.id, db.model.name, orderby=db.model.name)


def _dash_fleet(model):
    models = db(fleetQuery()).select(db.model.ALL, orderby=db.model.name)
    return dict(models=models, counts=_dash_todo_counts([m.id for m in models]), addable=_dash_addable())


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
