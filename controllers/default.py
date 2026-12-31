# -*- coding: utf-8 -*-

import random
import re
import urllib
import os
import json as _json


def quick_search():
    session.forget(response)
    """Simple text search across models, transmitters, library, components, and tools."""
    s = (request.vars.get('s') or '').strip()
    results = []

    # Parse optional 2-letter prefix, e.g. "md:", "tx:", "lb:", "co:", "tl:"
    PREFIX_LABELS = {'md': 'Models', 'tx': 'Transmitters', 'lb': 'Library',
                     'co': 'Components', 'tl': 'Tools'}
    prefix = None
    term = s
    if len(s) > 3 and s[2] == ':':
        p = s[:2].lower()
        if p in PREFIX_LABELS:
            prefix, term = p, s[3:].strip()

    if term:
        pat = '%' + term + '%'

        # Models by name
        if not prefix or prefix == 'md':
            for row in db(db.model.name.like(pat)).select(
                    db.model.id, db.model.name, db.model.img,
                    db.model.modeltype, orderby=db.model.name):
                results.append({'controller': 'model', 'name': row.name,
                                'img': row.img, 'sub': row.modeltype or '',
                                'url': URL('model', 'index', args=row.id)})

        # Components by name + models that use each matching component
        if not prefix or prefix == 'co':
            seen_models = set(r['url'] for r in results)
            for crow in db(db.component.name.like(pat)).select(
                    db.component.id, db.component.name, db.component.img,
                    db.component.componenttype, orderby=db.component.name):
                results.append({'controller': 'component', 'name': crow.name,
                                'img': crow.img, 'sub': crow.componenttype or '',
                                'url': URL('component', 'index', args=crow.id)})
                for mc in db(db.model_component.component == crow.id).select(db.model_component.model):
                    mrow = db.model(mc.model)
                    if mrow:
                        mu = URL('model', 'index', args=mrow.id)
                        if mu not in seen_models:
                            seen_models.add(mu)
                            results.append({'controller': 'model',
                                            'name': mrow.name,
                                            'img': mrow.img,
                                            'sub': 'has: ' + crow.name,
                                            'url': mu})

        # Transmitters by name
        if not prefix or prefix == 'tx':
            for row in db(db.transmitter.name.like(pat)).select(
                    db.transmitter.id, db.transmitter.name, db.transmitter.img,
                    db.transmitter.manufacturer, orderby=db.transmitter.name):
                results.append({'controller': 'transmitter', 'name': row.name,
                                'img': row.img, 'sub': row.manufacturer or '',
                                'url': URL('transmitter', 'index', args=row.id)})

        # Library articles by name
        if not prefix or prefix == 'lb':
            for row in db(db.article.name.like(pat)).select(
                    db.article.id, db.article.name, db.article.img,
                    db.article.articletype, orderby=db.article.name):
                results.append({'controller': 'article', 'name': row.name,
                                'img': row.img, 'sub': row.articletype or '',
                                'url': URL('library', 'read', args=row.id)})

            # Tags by name + articles that have each matching tag
            seen_articles = set()
            for trow in db(db.tag.name.like(pat)).select(
                    db.tag.id, db.tag.name, orderby=db.tag.name):
                results.append({'controller': 'tag', 'name': trow.name,
                                'img': None, 'sub': '',
                                'url': URL('tag', 'listview')})
                for arow in db(db.article.tags.contains(trow.id)).select(
                        db.article.id, db.article.name, db.article.img,
                        db.article.articletype, orderby=db.article.name):
                    au = URL('library', 'read', args=arow.id)
                    if au not in seen_articles:
                        seen_articles.add(au)
                        results.append({'controller': 'article',
                                        'name': arow.name,
                                        'img': arow.img,
                                        'sub': 'tagged: ' + trow.name,
                                        'url': au})

        # Tools by name
        if not prefix or prefix == 'tl':
            for row in db(db.tool.name.like(pat)).select(
                    db.tool.id, db.tool.name, db.tool.img,
                    db.tool.tooltype, orderby=db.tool.name):
                results.append({'controller': 'tool', 'name': row.name,
                                'img': row.img, 'sub': row.tooltype or '',
                                'url': URL('tool', 'index', args=row.id)})

        if len(results) == 1:
            redirect(results[0]['url'])

    return dict(s=s, results=results, prefix=prefix, term=term,
                prefix_label=PREFIX_LABELS.get(prefix, ''))


def search():
    """Advanced QueryBuilder search across models and related tables."""
    rules_json   = request.vars.get('q', '')
    results      = []
    result_count = 0
    search_error = None
    search_sql   = None

    # Pre-build modelstate name lookup so the view doesn't need extra queries
    state_names = {r.id: r.name for r in db().select(db.modelstate.id, db.modelstate.name)}

    if rules_json:
        try:
            rules     = _json.loads(rules_json)
            condition = parse_search_query(rules)
            if condition is not None:
                results      = db(condition).select(
                    db.model.id, db.model.name, db.model.img,
                    db.model.modeltype, db.model.modelstate, db.model.modelcategory,
                    orderby=db.model.name)
                result_count = len(results)
                search_sql   = db._lastsql
        except Exception as e:
            import traceback
            search_error = str(e) + '\n' + traceback.format_exc()

    fields_config = get_qb_field_config()

    return dict(
        fields_config = fields_config,
        results       = results,
        result_count  = result_count,
        rules_json    = rules_json,
        search_error  = search_error,
        search_sql    = search_sql,
        state_names   = state_names,
    )
# try:
#    import response
#    import request
#    import session
# except:
#    pass

def find_unreferenced_uploads():
    ## make form, use random int to identify file, show pic/download in view (don't use the "delete" above)
    message=""
    app_path = os.path.join(request.folder, 'uploads')

    all_uploaded_files = set()
    uploaded_files_fullpath = {}
    for root, dirs, filenames in os.walk(app_path):
        for filename in filenames:
            all_uploaded_files.add(filename)
            #print(f'-- {os.path.join(root, filename)}')
            uploaded_files_fullpath[filename] = os.path.join(root, filename)

    referenced_files = set()

    # Iterate through all tables in your database
    for table_name in db.tables:
        table = db[table_name]
        # Check each field in the table
        for field_name in table.fields:
            field = table[field_name]
            # If the field is of type 'upload'
            if field.type == 'upload':
                # Fetch all filenames stored in this upload field
                records = db(table).select(field)
                for record in records:
                    filename = record[field_name]
                    if filename: # Ensure filename is not None or empty
                        referenced_files.add(filename)

    # Calculate the difference to find unreferenced files
    unreferenced_files = {}
    for file in all_uploaded_files:
        found = False
        for rfile in referenced_files:
            if file == rfile:
                found = True
                break
        if not found:
            unreferenced_files[hash(file)] = file

    del_id = 0
    deleteform = SQLFORM.factory()
    if deleteform.process(session=None, formname='deleteform').accepted:
        for y, z in request.vars.items():
            if z == "Remove":
                del_id = int(y)
                #message=del_id
                fname = unreferenced_files.get(del_id)
                if fname is not None:
                    fullfilename = uploaded_files_fullpath[fname]
                    try:
                        os.remove(fullfilename)
                        del unreferenced_files[del_id]
                        response.flash = "Removal Success"
                    except (OSError, PermissionError) as e:
                        response.flash = f'Failed to remove file: {str(e)}'
                else:
                    response.flash = "Unknown File Requested"
    elif deleteform.errors:
        response.flash = "Removal Failure"

    return dict(unreferenced_files=unreferenced_files, deleteform=deleteform, message=message)

def index():

    response.title = 'The Hangar: Models'

    # The 'ui' cookie records which UI the user last chose. The dashboard is
    # its own action now, so send them there on a bare visit — this keeps the
    # navbar brand and the many redirect(URL('default','index')) error
    # fallbacks landing in the UI they expect. Any explicit card-list link
    # (?c=, ?fstates=) or a filter-form POST renders the card list as asked.
    if 'ui' in request.cookies and request.cookies['ui'].value == 'dashboard' \
            and not request.vars:
        redirect(URL('default', 'dashboard', args=request.args))

    filter_text = {
        'modeltype': '', 'controltype': '', 'powerplant': '',
        'plankit': '', 'transmitter': '', 'subjecttype': '', 'selected': ''
    }

    states = db(db.modelstate).select(db.modelstate.id, db.modelstate.name)
    all_state_ids = [s.id for s in states]
    # Default when no explicit fstates= selection is given: hide Retired,
    # Idea and On The Board (matches the previous state_number>=4 default).
    default_state_ids = [s.id for s in states if s.id >= 4]

    log = []
    queries = []

    viableOptions = [o[1] for o in db.model.modelcategory.requires.options()]
    modelCategory = next((o for o in viableOptions if o), None)
    if request.vars.get('c') in viableOptions:
        modelCategory = request.vars['c']
    queries.append(db.model.modelcategory == modelCategory)

    for s in states:
        filter_text[s.name] = ''

    # Read filter values from GET params
    filters = {
        'modeltype':   request.vars.get('modeltype',   '') or '',
        'controltype': request.vars.get('controltype', '') or '',
        'powerplant':  request.vars.get('powerplant',  '') or '',
        'plankit':     request.vars.get('plankit',     '') or '',
        'transmitter': request.vars.get('transmitter', '') or '',
        'subjecttype': request.vars.get('subjecttype', '') or '',
        'isselected':  request.vars.get('isselected',  '') or '',
    }
    # fstates presence (not just truthiness) matters: fstates='' means the
    # user explicitly submitted the checkbox panel with nothing checked
    # (show zero states), which must be respected rather than silently
    # falling back to the default — that fallback was the previous bug
    # (unchecking every box looked identical to never having filtered).
    fstates_raw = request.vars.get('fstates', None)
    fstates_explicit = fstates_raw is not None
    fstates_param = fstates_raw or ''

    # Resolve which model states are in effect for this request — a single
    # mechanism (fstates=) for both the checkbox filter panel and the
    # "Show All"/"Show Active"/per-state-count quick links. An explicit
    # selection (even an empty one) takes precedence; otherwise fall back
    # to the context default.
    explicit_state_ids = [int(x) for x in fstates_param.split(',') if x.strip().isdigit()]
    active_state_ids = explicit_state_ids if fstates_explicit else default_state_ids
    state_is_all = set(active_state_ids) == set(all_state_ids)
    state_is_default = set(active_state_ids) == set(default_state_ids)
    active_fstates_param = ','.join(str(i) for i in active_state_ids)

    fields = []
    fields.append(Field('modeltype', label=db.model.modeltype.label,
                        requires=IS_EMPTY_OR(db.model.modeltype.requires), required=False,
                        default=filters['modeltype']))
    fields.append(Field('controltype', label=db.model.controltype.label,
                        requires=IS_EMPTY_OR(db.model.controltype.requires), required=False,
                        default=filters['controltype']))
    fields.append(Field('powerplant', label=db.model.powerplant.label,
                        requires=IS_EMPTY_OR(db.model.powerplant.requires), required=False,
                        default=filters['powerplant']))
    fields.append(Field('plankit', label='Plan or Kit',
                        requires=IS_EMPTY_OR(IS_IN_SET(['Plan', 'Kit', 'Both', 'Neither'])), required=False,
                        default=filters['plankit']))
    fields.append(Field('transmitter', label=db.model.transmitter.label,
                        requires=IS_EMPTY_OR(db.model.transmitter.requires), required=False,
                        default=filters['transmitter']))
    fields.append(Field('subjecttype', label=db.model.subjecttype.label,
                        requires=IS_EMPTY_OR(db.model.subjecttype.requires), required=False,
                        default=filters['subjecttype']))
    fields.append(Field('isselected', 'boolean', label='Is Selected', required=False,
                        default=(filters['isselected'] == 'on')))
    for s in states:
        fields.append(Field('s' + str(s.id), 'boolean',
                            label=s.name, default=(s.id in active_state_ids), required=False))

    selectform = SQLFORM.factory(
        *fields, formstyle='divs', keepvalues=True, _class='filterform', table_name='filter_form',
        submit_button='Apply')

    if selectform.process(message_onsuccess=None).accepted:
        # POST-redirect-GET: encode form values as URL params and redirect
        rvars = {}
        if modelCategory: rvars['c'] = modelCategory
        for key in ['modeltype', 'controltype', 'powerplant', 'plankit', 'transmitter', 'subjecttype']:
            if selectform.vars.get(key): rvars[key] = selectform.vars[key]
        if selectform.vars.get('isselected'): rvars['isselected'] = 'on'
        # Always set fstates on submission (even '' for "nothing checked")
        # so an explicit empty selection is distinguishable from never
        # having filtered at all — see fstates_explicit above.
        checked = [str(s.id) for s in states if selectform.vars.get('s' + str(s.id))]
        rvars['fstates'] = ','.join(checked)
        redirect(URL('default', 'index', vars=rvars))

    if request.vars.get('clear'):
        rvars = {}
        if modelCategory: rvars['c'] = modelCategory
        rvars['fstates'] = active_fstates_param
        redirect(URL('default', 'index', vars=rvars))

    # Apply filter queries from GET params
    if filters['modeltype']:
        queries.append(db.model.modeltype == filters['modeltype'])
        filter_text['modeltype'] = filters['modeltype']

    if filters['controltype']:
        queries.append(db.model.controltype == filters['controltype'])
        filter_text['controltype'] = filters['controltype']

    if filters['powerplant']:
        queries.append(db.model.powerplant == filters['powerplant'])
        filter_text['powerplant'] = filters['powerplant']

    if filters['subjecttype']:
        queries.append(db.model.subjecttype == filters['subjecttype'])
        filter_text['subjecttype'] = filters['subjecttype']

    if filters['plankit']:
        pk = filters['plankit']
        if pk == 'Plan':
            queries.append(db.model.haveplans == True)
        elif pk == 'Kit':
            queries.append(db.model.havekit == True)
        elif pk == 'Both':
            queries.append((db.model.haveplans == True) & (db.model.havekit == True))
        elif pk == 'Neither':
            queries.append((db.model.haveplans == False) & (db.model.havekit == False))
        filter_text['plankit'] = pk

    if filters['transmitter']:
        queries.append(db.model.transmitter == filters['transmitter'])
        filter_text['transmitter'] = db.transmitter[filters['transmitter']].name

    if filters['isselected'] == 'on':
        queries.append(db.model.selected == True)
        filter_text['selected'] = 'Selected'

    # Modelstate/retired filtering — always applied as its own independent
    # condition, regardless of what other filters are active, so retired
    # models can never leak through just because an unrelated filter (e.g.
    # modeltype) was set without an explicit fstates selection.
    queries.append(db.model.modelstate.belongs(active_state_ids))
    if fstates_explicit and not (state_is_all or state_is_default):
        for s in states:
            if s.id in active_state_ids:
                filter_text[s.name] = s.name
        if not active_state_ids:
            filter_text['modelstate_empty'] = 'No States Selected'

    # Combine all active filter conditions with AND into a single DAL query
    query = reduce(lambda a, b: (a & b), queries)
    models = db(query).select(db.model.ALL, orderby=db.model.name)

    return dict(models=models, form=selectform, filters=filter_text,
                log=log, modelCategory=modelCategory,
                active_state_ids=active_state_ids, all_state_ids=all_state_ids,
                default_state_ids=default_state_ids, state_is_all=state_is_all,
                state_is_default=state_is_default, fstates_param=active_fstates_param)


def dashboard():
    """The selected-fleet dashboard. Scope is always db.model.selected —
    no request var can widen it. args(0), if given, is the model to work on.
    The sections come from models/m_dashboard.py."""

    response.title = 'The Hangar: Dashboard'

    model = None
    if request.args(0):
        model_id = VerifyTableID('model', request.args(0), URL('default', 'dashboard'))
        model = db.model(model_id)
        response.title = 'Dashboard: ' + model.name

    sections = dash_render(model)
    return dict(model=model, sections=sections, fingerprints=dash_fingerprints(sections))


def dashboard_section():
    """One dashboard section: args are the section, then the model if one is
    open. A POST saves that section's form first."""
    session.forget(response)
    name = request.args(0)
    model = db.model(VerifyTableID('model', request.args(1))) if request.args(1) else None
    if name not in (DASH_MODEL_SECTIONS if model else DASH_OVERVIEW_SECTIONS):
        raise HTTP(404)
    extra = {}
    if request.env.request_method == 'POST' and name in DASH_POST:
        extra = DASH_POST[name](model)
        model = db.model(model.id) if model else None
    return dash_section(name, model, **extra)


def setui():
    if request.args(0) == 'dashboard':
        response.cookies['ui'] = 'dashboard'
    elif request.args(0) == 'list':
        response.cookies['ui'] = 'list'
    else:
        response.cookies['ui'] = ''

    response.cookies['ui']['path'] = '/'

    if request.args(0) == 'dashboard':
        return redirect(URL('default', 'dashboard'))

    return redirect(URL('default', 'index'))


def dashboard_find():
    """Search results for the dashboard's Add a model box."""
    session.forget(response)
    text = (request.vars.q or '').strip()
    return response.render('dash/found.load', dash_find(text)) if text else ''


def dashboard_version():
    """Fingerprint per dashboard section, for the auto-refresh poll. args(0) is
    the open model; gone means it no longer exists."""
    session.forget(response)
    response.generic_patterns = ['json']
    model = None
    if request.args(0):
        model = db.model(request.args(0)) if request.args(0).isdigit() else None
        if not model:
            return dict(gone=True)
    return dict(sections=dash_fingerprints(dash_render(model)))

def display():
    """The view-only screen. What it shows is chosen on the dashboard."""
    response.title = 'The Hangar: Display'
    return dict(build=_display_build())


def _display_build():
    return sum(static_cachebust(f) for f in ('js/display.js', 'css/display.css', 'css/theme.css'))


def display_state():
    """Polled by the display. rev and fp are what it has now; html comes back
    only when that is out of date. full asks to check the content too, beat
    marks the display as connected."""
    session.forget(response)
    response.generic_patterns = ['json']
    row = display_row()
    if request.vars.beat:
        row.update_record(seen_at=request.now)
    state = dict(build=_display_build(), rev=row.rev, page=row.page_no, zoom=DISPLAY_ZOOM_STEP ** row.zoom,
                 pan_x=row.pan_x, pan_y=row.pan_y)
    if request.vars.full or request.vars.rev != str(row.rev):
        model, panel = display_shown(row)
        html = display_content(model, panel)
        fp = dash_fingerprints(dict(c=html))['c']
        state.update(panel=panel, fp=fp)
        if fp != request.vars.fp or request.vars.rev != str(row.rev):
            state['html'] = html
    return state


def display_report():
    """What the display measured. Ignored if it has been told to show
    something else since."""
    session.forget(response)
    row = display_row()
    try:
        rev, pages = int(request.post_vars.rev), int(request.post_vars.pages)
        fit_x, fit_y = float(request.post_vars.fit_x), float(request.post_vars.fit_y)
    except (TypeError, ValueError):
        raise HTTP(400)
    if rev == row.rev and 1 <= pages <= 999 and 0 < fit_x < 1000 and 0 < fit_y < 1000:
        row.update_record(page_count=pages, page_no=min(row.page_no, pages - 1), fit_x=fit_x, fit_y=fit_y)
    return 'ok'

# ---- action to server uploaded static content (required) ---


# Placeholder served when there is no upload to serve. db.model.img and
# db.component.img used to carry this file's *path* as their Field default, which
# web2py stored but could never serve — response.download and Field.retrieve both
# require a table.field.uuid.name.ext upload name (see models/db.py). Serving it
# from static/ here is what actually makes a default image appear, and it covers
# every URL('default', 'download', args=...) site in the app at once.
DEFAULT_IMAGE = 'images/defaultUpload.png'


@cache.action(time_expire=2592000)
def download():
    """
    allows downloading of uploaded files
    http://..../[app]/default/download/[filename]

    Falls back to DEFAULT_IMAGE when the name is absent, is not a web2py upload
    name, or its file is gone. Side effect worth knowing: an empty *attachment*
    value now yields an image rather than a 404. Views guard attachment links
    behind a truthiness check, so that is not reachable in practice.
    """
    name = request.args[-1] if request.args else ''
    if not name or not re.match(REGEX_UPLOAD_PATTERN, name):
        redirect(URL('static', DEFAULT_IMAGE))
    try:
        return response.download(request, db)
    except HTTP as e:
        if not str(e.status).startswith('404'):
            raise
    redirect(URL('static', DEFAULT_IMAGE))


def inline():
    """serves uploaded files inline (for browser-native PDF/image viewing)"""
    return response.download(request, db, attachment=False)


def test():
    query = db(db.model_component.model == 12)
    left = db.component.on(db.component.id == db.model_component.component)
    fields = [db.component.name, db.model_component.purpose,
              db.model_component.channel, db.component.img, db.component.attachment]
    links = [dict(header=T('Img'),
                  body=lambda row: A(IMG(_src=URL('default', 'download', args=row.component.img), _width=75, _height=75)))]
    db.component.img.represent = None
    db.component.img.readable = db.component.img.writable = False

    form = SQLFORM.grid(
        query,
        left=left,
        fields=fields,
        links=links,
        showbuttontext=False,
        details=False,
        deletable=True,
        editable=True,
        searchable=False,
        create=False,
        upload=URL('default', 'download'),
        links_placement='left',
        csv=False,
        exportclasses=None,
        user_signature=False,
        _class='itemlist-grid')

    return dict(form=form)




@request.restful()
def api():
    response.view = 'api.json'

    def GET1(*args, **vars):
        return dict()

    def GET(theRequest):
        #activeModels = activeModels()
        if theRequest == 'active':
            return dict(header="Active Models", models=activeModels())
        elif theRequest == 'selected':
            return dict(header="Selected Models", models=selectedModels())
        elif theRequest == 'stats':
            return dict(header="The Hangar", stats=theHangarStats())
        else:
            return dict()

    return locals()


def hass():
    a = activeModels()
    a += underConstructionModels()
    return dict(header="Active Models", models=a, rand=random.choice(a))


def final():
    query = db((db.model.modelstate > 3) | (
        (db.model.modelstate == 2) & (db.model.havekit == True)))

    fields = (db.model.img, db.model.name, db.model.modeltype,
              db.model.final_disposition, db.model.final_value)

    links = [
        lambda row: A('Print Details', _href=URL('model', 'export',
                      args=[row.id]), _class='btn btn-outline-secondary'),
        lambda row: A('Mark Gone', _href=URL('model', 'retire',
                      args=[row.id]), _class='btn btn-primary')
    ]

    models = SQLFORM.grid(
        query  # db.model  # , groupby=db.component.componenttype
        , args=request.args[:1], orderby=db.model.name, editable=False, deletable=False, details=False, maxtextlength=255, create=False, fields=fields, links=links, _class='itemlist-grid', user_signature=False
    )

    #response.view = 'content.html'
    return dict(models=models)


def editfinal():
    models = query = db((db.model.modelstate > 3) | (
        (db.model.modelstate == 2) & (db.model.havekit == True))).select()

    #response.view = 'content.html'
    return dict(models=models)


def editfinal_render():
    model = db.model(request.args(0)) or None

    form = SQLFORM(db.model
                   , model.id
                   , fields=["final_disposition", "final_value"]
                   , buttons=[BUTTON('Save', _type='submit', _id='btn_' + str(model.id), _class="btn btn-outline-primary")]
                   , comments=False)
    inputs = form.elements('input', _type='text')
    for s in inputs:
        s['_autocomplete'] = 'off'
        s['_onkeypress'] = "enableButton('" + 'btn_' + str(model.id) + "');"
    if form.process(session=None, formname='m_' + str(model.id)).accepted:
        response.flash = "Disposition Set"
    elif form.errors:
        response.flash = "Error Setting Disposition"

    return dict(form=form, model=model)

def inventory():

    response.title = 'Component Inventory'

    components = db(db.component).select(orderby=db.component.componenttype | db.component.name)
    propellers = db(db.propeller).select(orderby=db.propeller.item, groupby=db.propeller.item)

    hardware = db(db.hardware).select(orderby=db.hardware.hardwaretype | db.hardware.diameter | db.hardware.length_mm)
    unique_formatted_values = set()
    unique_hardware = []
    for row in hardware:
        value = f'{row.hardwaretype}_{row.diameter}_{row.length_mm}'
        if value not in unique_formatted_values:
            unique_formatted_values.add(value)
            unique_hardware.append(row)

    batteries = db(db.battery).select(orderby=db.battery.chemistry | db.battery.cellcount | db.battery.mah | db.battery.crating)

    return dict(components=components, propellers=propellers, hardware=unique_hardware, batteries=batteries)