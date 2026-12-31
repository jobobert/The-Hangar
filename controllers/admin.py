# -*- coding: utf-8 -*-
import json

# Maps each lookup category to the data table(s) that store the name as a string field.
# Used for cascade rename and delete-usage checks.
LOOKUP_FIELD_MAP = {
    'articletype':                 [(db.article,        'articletype')],
    'modelcategory':               [(db.model,          'modelcategory'),
                                    (db.wishlist,       'modelcategory')],
    'modeltype':                   [(db.model,          'modeltype'),
                                    (db.wishlist,       'modeltype')],
    'modelorigin':                 [(db.model,          'modelorigin')],
    'controltype':                 [(db.model,          'controltype')],
    'powerplant':                  [(db.model,          'powerplant')],
    'attr_construction':           [(db.model,          'attr_construction')],
    'attr_copter_headtype':        [(db.model,          'attr_copter_headtype')],
    'attr_copter_tailrotor_drive': [(db.model,          'attr_copter_tailrotor_drive')],
    'subjecttype':                 [(db.model,          'subjecttype')],
    'attr_car_bodystyle':          [(db.model,          'attr_car_bodystyle')],
    'attr_car_drive':              [(db.model,          'attr_car_drive')],
    'attr_car_drivetrain':         [(db.model,          'attr_car_drivetrain')],
    'attr_sub_ballast':            [(db.model,          'attr_sub_ballast')],
    'attr_radio_mode':             [(db.model,          'attr_radio_mode')],
    'attr_rf_connector':           [(db.model,          'attr_radio_rf_connector'),
                                    (db.model,          'attr_antenna_connector'),
                                    (db.component,      'attr_rf_connector')],
    'attr_antenna_type':           [(db.model,          'attr_antenna_type')],
    'attr_antenna_polarization':   [(db.model,          'attr_antenna_polarization')],
    'attr_antenna_mount':          [(db.model,          'attr_antenna_mount')],
    'activitytype':                [(db.activity,       'activitytype')],
    'attr_pump_type':              [(db.component,      'attr_pump_type')],
    'tooltype':                    [(db.tool,           'tooltype')],
    'attachmenttype':              [(db.attachment,     'attachmenttype')],
    'itemtype':                    [(db.packingitems,   'itemtype')],
    'hardwaretype':                [(db.hardware,       'hardwaretype')],
    'switchtype':                  [(db.switch,         'switchtype')],
    'pos':                         [(db.switch_position, 'pos')],
}


# Human-readable label for each category, derived from the DAL field definition.
CATEGORY_LABELS = {
    cat: tables[0][0][tables[0][1]].label
    for cat, tables in LOOKUP_FIELD_MAP.items()
    if tables
}

# Description for each category, from the DAL field's comment attribute.
CATEGORY_COMMENTS = {
    cat: (tables[0][0][tables[0][1]].comment or '')
    for cat, tables in LOOKUP_FIELD_MAP.items()
    if tables
}

# Overrides for table names that don't title-case cleanly.
_TABLE_NAME_OVERRIDES = {
    'packingitems': 'Packing Items',
}

def _table_display_name(tablename):
    return _TABLE_NAME_OVERRIDES.get(tablename, tablename.replace('_', ' ').title())


# ---------------------------------------------------------------------------
# Metadata editor helpers
# ---------------------------------------------------------------------------

# Card tab controllers available for model detail pages.
_CARD_CONTROLLERS = [
    'attachment', 'battery', 'component', 'diagram',
    'model_model', 'paint', 'propeller', 'radio_channel', 'rotor', 'sailrig',
    'supportitem', 'switch', 'tool', 'wtc',
]

# Categories that have structured metadata editors.
_METADATA_CATEGORIES = frozenset(['modeltype', 'modelcategory', 'activitytype'])

def _edge_options():
    """Return ordered list of edge type names from db.diagramedge."""
    return [r.name for r in db(db.diagramedge.id > 0).select(
        orderby=db.diagramedge.sort_order | db.diagramedge.name)]

def _activitytype_options():
    """Return ordered list of activitytype names from db.lookup."""
    return [r.name for r in db(db.lookup.category == 'activitytype').select(
        orderby=db.lookup.sort_order | db.lookup.name)]


def _collect_activity_labels(post_vars):
    """Gather meta_actlabel_<activitytype> POST vars, dropping blanks/no-ops."""
    out = {}
    for name in _activitytype_options():
        val = (post_vars.get('meta_actlabel_' + name) or '').strip()
        if val and val != name:
            out[name] = val
    return out


def _parse_metadata(s):
    """Safely parse a JSON metadata string; returns {} on error or empty."""
    try:
        return json.loads(s or '{}')
    except (ValueError, TypeError):
        return {}


# Grouped model fields for the hide-fields editor (defined in models/m_export.py).
_MODEL_FIELD_GROUPS = MODEL_FIELD_GROUPS

# Physical component attributes are universal — always shown for every component type.
_PHYSICAL_ATTRS = [
    'attr_length', 'attr_width', 'attr_height', 'attr_weight_oz',
    'attr_travel', 'attr_model_scale',
]

# Grouped component attr_ fields for the per-type attrs editor (physical excluded — always shown).
_COMPONENT_ATTR_GROUPS = [
    ('Electrical', [
        'attr_voltage_in', 'attr_voltage_out',
        'attr_amps_in', 'attr_amps_out',
        'attr_watts_in', 'attr_watts_out',
    ]),
    ('Motor / Engine', [
        'attr_displacement_cc', 'attr_motor_kv', 'attr_num_turns',
        'attr_gear_type', 'attr_torque',
    ]),
    ('Radio / Digital', [
        'attr_channel_count', 'attr_protocol',
        'attr_telemetry_port', 'attr_sbus_port', 'attr_pwr_port',
        'attr_firmware_version',
    ]),
    ('Pump & Switch', ['attr_pump_type', 'attr_switch_type']),
    ('RF / Radio', [
        'attr_freq_low_mhz', 'attr_freq_high_mhz',
        'attr_max_power_w', 'attr_rf_connector',
    ]),
]


def _grouped_options(groups, table):
    """Return [(group_name, [(fieldname, label), ...]), ...] from a group spec and a DAL table."""
    return [
        (group_name, [(f, table[f].label) for f in fields if f in table.fields])
        for group_name, fields in groups
        if any(f in table.fields for f in fields)
    ]


def _model_hide_options():
    return _grouped_options(_MODEL_FIELD_GROUPS, db.model)


def _component_attr_options():
    return _grouped_options(_COMPONENT_ATTR_GROUPS, db.component)


def _physical_attr_options():
    """Return [(fieldname, label)] for the always-shown physical attrs."""
    return [(f, db.component[f].label) for f in _PHYSICAL_ATTRS if f in db.component.fields]


def _build_metadata_json(category, post_vars):
    """Build a JSON metadata string from the category-specific POST vars."""
    if category == 'modeltype':
        # NOTE: this replaces the whole blob, so every key the modeltype row
        # carries must be emitted here or saving the row silently drops it.
        return json.dumps({
            'hide':        post_vars.getlist('meta_hide')        or [],
            'controllers': post_vars.getlist('meta_controllers') or [],
            'important':   post_vars.getlist('meta_important')   or [],
            'activity_labels': _collect_activity_labels(post_vars),
        })
    elif category == 'modelcategory':
        return json.dumps({
            'hide':        post_vars.getlist('meta_hide')        or [],
            'controllers': post_vars.getlist('meta_controllers') or [],
            'important':   post_vars.getlist('meta_important')   or [],
        })
    elif category == 'chemistry':
        try:
            volt = float(post_vars.get('meta_volt') or 3.7)
        except (ValueError, TypeError):
            volt = 3.7
        return json.dumps({'volt': volt})
    elif category == 'activitytype':
        return json.dumps({'color': (post_vars.get('meta_color') or '').strip()})
    return None


def _build_meta_config(category, meta):
    """Build the template context dict for a category's metadata editor."""
    if category in ('modeltype', 'modelcategory'):
        hide_set = set(meta.get('hide', []))
        hide_groups = [
            (grp, [(f, lbl, f in hide_set) for f, lbl in fields])
            for grp, fields in _model_hide_options()
        ]
        ctrl_set = set(meta.get('controllers', []))
        imp_set = set(meta.get('important', []))
        imp_groups = [
            (grp, [(f, lbl, f in imp_set) for f, lbl in fields])
            for grp, fields in _model_hide_options()
        ]
        cfg = {
            'type':        category,
            'hide_groups': hide_groups,
            'controllers': [(c, c in ctrl_set) for c in _CARD_CONTROLLERS],
            'imp_groups':  imp_groups,
        }
        if category == 'modeltype':
            # Wording is per model type only — modelcategory rows carry no key,
            # which is what keeps the card off the modelcategory page.
            act_labels = meta.get('activity_labels') or {}
            cfg['activity_labels'] = [(a, act_labels.get(a, ''))
                                      for a in _activitytype_options()]
        return cfg
    elif category == 'chemistry':
        return {'type': 'chemistry', 'volt': meta.get('volt', 3.7)}
    elif category == 'activitytype':
        return {'type': 'activitytype', 'color': meta.get('color', '')}
    return None


def _usage_count(category, name):
    """Return the total number of data rows that carry this name."""
    return sum(
        db(tbl[field] == name).count()
        for tbl, field in LOOKUP_FIELD_MAP.get(category, [])
    )


def _cascade_rename(category, old_name, new_name):
    """Bulk-update all data rows from old_name → new_name for this category."""
    for tbl, field in LOOKUP_FIELD_MAP.get(category, []):
        db(tbl[field] == old_name).update(**{field: new_name})
    if category == 'activitytype':
        # Per-modeltype wording is keyed by activitytype name; move the key too
        # or the override silently stops applying. (Modeltype renames need no
        # equivalent: the wording lives on the row being renamed.)
        for row in db(db.lookup.category == 'modeltype').select():
            meta = _parse_metadata(row.metadata)
            labels = meta.get('activity_labels') or {}
            if old_name in labels:
                labels[new_name] = labels.pop(old_name)
                meta['activity_labels'] = labels
                row.update_record(metadata=json.dumps(meta))


def index():
    # Value counts per category from DB
    count_rows = db(db.lookup.id > 0).select(
        db.lookup.category,
        db.lookup.id.count().with_alias('value_count'),
        groupby=db.lookup.category,
    )
    counts = {r.lookup.category: r['value_count'] for r in count_rows}

    # Group categories by their primary table
    table_groups = {}
    for cat, tables in LOOKUP_FIELD_MAP.items():
        if not tables:
            continue
        tablename = tables[0][0]._tablename
        if tablename not in table_groups:
            table_groups[tablename] = []
        _priority = cat in ('modeltype', 'modelcategory')
        table_groups[tablename].append(dict(
            cat=cat,
            label=CATEGORY_LABELS.get(cat, cat),
            comment=CATEGORY_COMMENTS.get(cat, ''),
            count=counts.get(cat, 0),
            priority=_priority,
        ))

    # Sort categories within each table: priority first, then alphabetical
    for cats in table_groups.values():
        cats.sort(key=lambda x: (not x['priority'], x['label']))
    groups = sorted(
        [(_table_display_name(t), cats) for t, cats in table_groups.items()],
        key=lambda x: x[0]
    )

    ct_count   = db(db.componenttype.id > 0).count()
    de_count   = db(db.diagramedge.id > 0).count()
    conn_count = db(db.diagram_connector.id > 0).count()
    chem_count = db(db.chemistry.id > 0).count()
    return dict(groups=groups, ct_count=ct_count, de_count=de_count,
                conn_count=conn_count, chem_count=chem_count)


def category():
    cat = request.args(0) or redirect(URL('admin', 'index'))

    rows = db(db.lookup.category == cat).select(
        orderby=db.lookup.sort_order | db.lookup.name
    )
    label = CATEGORY_LABELS.get(cat, cat)
    cat_comment = CATEGORY_COMMENTS.get(cat, '')
    tables = LOOKUP_FIELD_MAP.get(cat, [])
    table_name = _table_display_name(tables[0][0]._tablename) if tables else ''
    rows_with_counts = [(row, _usage_count(cat, row.name)) for row in rows]
    return dict(category=cat, label=label, cat_comment=cat_comment,
                table_name=table_name, rows_with_counts=rows_with_counts)


def update():
    lookup_id = VerifyTableID('lookup', request.args(0)) if request.args(0) else None
    old_row = db.lookup(lookup_id) if lookup_id else None
    old_name = old_row.name if old_row else None
    old_category = old_row.category if old_row else request.vars.category

    # Block renaming a system value
    if (old_row and old_row.is_system
            and request.vars.name
            and request.vars.name != old_name):
        response.flash = "Cannot rename a system value"
        form = SQLFORM(db.lookup, old_row, showid=False, deletable=False,
                       fields=['name', 'sort_order', 'is_system'])
        disable_autocomplete(form)
        meta_config = _build_meta_config(old_category, _parse_metadata(old_row.metadata))
        return dict(form=form, old_row=old_row, meta_config=meta_config)

    # Auto sort_order and category default for new rows
    if not lookup_id and old_category:
        max_order = db(db.lookup.category == old_category).select(
            db.lookup.sort_order.max()).first()[db.lookup.sort_order.max()] or 0
        db.lookup.sort_order.default = max_order + 1
        db.lookup.category.default = old_category

    # Pre-build metadata JSON from custom POST vars
    metadata_json = None
    if request.post_vars and old_category in _METADATA_CATEGORIES:
        metadata_json = _build_metadata_json(old_category, request.post_vars)

    form = SQLFORM(db.lookup, old_row, showid=False, deletable=False,
                   fields=['name', 'sort_order', 'is_system'])
    disable_autocomplete(form)

    if form.process().accepted:
        new_name = form.vars.name
        if old_name and new_name and old_name != new_name:
            _cascade_rename(old_category, old_name, new_name)
        if metadata_json is not None:
            db(db.lookup.id == (lookup_id or form.vars.id)).update(metadata=metadata_json)
        session.flash = "Saved"
        redirect(URL('admin', 'category', args=[old_category]))
    elif form.errors:
        response.flash = "Please correct the errors below"

    existing_meta = _parse_metadata(old_row.metadata if old_row else None)
    meta_config = _build_meta_config(old_category, existing_meta)

    return dict(form=form, old_row=old_row, meta_config=meta_config)


def delete():
    lookup_id = VerifyTableID('lookup', request.args(0))
    if not lookup_id:
        session.flash = "Invalid lookup entry"
        redirect(URL('admin', 'index'))

    row = db.lookup(lookup_id)
    if not row:
        session.flash = "Lookup entry not found"
        redirect(URL('admin', 'index'))

    if row.is_system:
        session.flash = "Cannot delete a system value"
        redirect(URL('admin', 'category', args=[row.category]))

    count = _usage_count(row.category, row.name)
    if count > 0:
        session.flash = "Value '%s' is in use (%d record%s). Use Replace to reassign first." % (
            row.name, count, 's' if count != 1 else '')
        redirect(URL('admin', 'replace', args=[lookup_id]))

    db(db.lookup.id == lookup_id).delete()
    session.flash = "Deleted '%s'" % row.name
    redirect(URL('admin', 'category', args=[row.category]))


def replace():
    lookup_id = VerifyTableID('lookup', request.args(0))
    if not lookup_id:
        session.flash = "Invalid lookup entry"
        redirect(URL('admin', 'index'))

    row = db.lookup(lookup_id)
    if not row:
        session.flash = "Lookup entry not found"
        redirect(URL('admin', 'index'))

    if row.is_system:
        session.flash = "Cannot delete a system value"
        redirect(URL('admin', 'category', args=[row.category]))

    # Other names in the same category
    others = db((db.lookup.category == row.category) &
                (db.lookup.id != lookup_id)).select(
        orderby=db.lookup.sort_order | db.lookup.name)
    other_names = [r.name for r in others]

    if not other_names:
        session.flash = "No replacement values available — add another value first"
        redirect(URL('admin', 'category', args=[row.category]))

    replace_form = SQLFORM.factory(
        Field('replacement', type='string', label='Replace with',
              requires=IS_IN_SET(other_names, zero='-- choose --')),
        submit_button='Replace & Delete',
    )

    add_form = SQLFORM.factory(
        Field('new_name', type='string', label='New value',
              requires=IS_NOT_EMPTY()),
        submit_button='Add',
    )

    count = _usage_count(row.category, row.name)

    if replace_form.process(session=None, formname='replace').accepted:
        _cascade_rename(row.category, row.name, replace_form.vars.replacement)
        db(db.lookup.id == lookup_id).delete()
        session.flash = "Replaced '%s' → '%s' and deleted" % (row.name, replace_form.vars.replacement)
        redirect(URL('admin', 'category', args=[row.category]))
    elif replace_form.errors:
        response.flash = "Please select a replacement value"

    if add_form.process(session=None, formname='add_new').accepted:
        next_order = (db(db.lookup.category == row.category).select(
            db.lookup.sort_order.max()).first()[db.lookup.sort_order.max()] or 0) + 1
        db.lookup.insert(category=row.category, name=add_form.vars.new_name,
                         sort_order=next_order, is_system=False)
        session.flash = "Added '%s' — now select it as the replacement" % add_form.vars.new_name
        redirect(URL('admin', 'replace', args=[lookup_id]))

    return dict(row=row, replace_form=replace_form, add_form=add_form, count=count)


# ---------------------------------------------------------------------------
# Component Type admin (dedicated table — not lookup-based)
# ---------------------------------------------------------------------------

def componenttype_list():
    rows = db(db.componenttype.id > 0).select(
        orderby=db.componenttype.sort_order | db.componenttype.name)
    rows_with_counts = [
        (row, db(db.component.componenttype == row.name).count())
        for row in rows
    ]
    return dict(rows_with_counts=rows_with_counts)


def componenttype_update():
    ct_id = VerifyTableID('componenttype', request.args(0)) if request.args(0) else None
    old_row = db.componenttype(ct_id) if ct_id else None

    # Auto sort_order for new rows
    if not ct_id:
        _max = db(db.componenttype.id > 0).select(
            db.componenttype.sort_order.max()
        ).first()[db.componenttype.sort_order.max()] or 0
        db.componenttype.sort_order.default = _max + 1

    # Collect custom POST vars (attrs + diagram fields handled outside SQLFORM)
    extra = None
    if request.post_vars:
        extra = dict(
            attrs              = request.post_vars.getlist('meta_attrs') or [],
            diagram_shape      = (request.post_vars.get('meta_diagram_shape') or '').strip(),
            diagram_color      = (request.post_vars.get('meta_diagram_color') or '#efefef').strip(),
            diagram_edgeattrib = (request.post_vars.get('meta_diagram_edgeattrib') or 'default').strip(),
            # An unchecked checkbox posts nothing, so absence means False.
            diagram_is_record  = bool(request.post_vars.get('meta_diagram_is_record')),
            pinned_cols        = json.dumps(request.post_vars.getlist('meta_pinned_cols') or []),
        )

    form = SQLFORM(db.componenttype, old_row, showid=False, deletable=False,
                   fields=['name', 'sort_order', 'is_system'])
    disable_autocomplete(form)

    # Block renaming system values
    if old_row and old_row.is_system and request.vars.name and request.vars.name != old_row.name:
        response.flash = "Cannot rename a system value"
    elif form.process().accepted:
        if old_row and old_row.name != form.vars.name:
            db(db.component.componenttype == old_row.name).update(
                componenttype=form.vars.name)
        if extra is not None:
            db(db.componenttype.id == (ct_id or form.vars.id)).update(**extra)
        session.flash = "Saved"
        redirect(URL('admin', 'componenttype_list'))
    elif form.errors:
        response.flash = "Please correct the errors below"

    _attrs_set = set(old_row.attrs or []) if old_row else set()
    attr_groups = [
        (grp, [(f, lbl, f in _attrs_set) for f, lbl in flds])
        for grp, flds in _component_attr_options()
    ]
    _opts = _edge_options()

    _pinned_set = set(json.loads(old_row.pinned_cols or '[]')) if old_row else set()
    _attrs_for_type = list(old_row.attrs or []) if old_row else []
    _fixed_cols = [
        ('img',               db.component.img.label),
        ('name',              db.component.name.label),
        ('significantdetail', db.component.significantdetail.label),
        ('ownedcount',        db.component.ownedcount.label),
        ('__inuse__',         'In Use'),
        ('__remaining__',     'Remaining'),
    ]
    _attr_cols = [(f, db.component[f].label) for f in _attrs_for_type if f in db.component.fields]
    pinnable_cols = [(n, lbl, n in _pinned_set) for n, lbl in _fixed_cols + _attr_cols]

    return dict(
        form=form,
        old_row=old_row,
        attr_groups=attr_groups,
        physical_attrs=_physical_attr_options(),
        edge_options=_opts,
        edge_attribs_json=json.dumps(diagram_edge_attribs),
        diagram_shape=old_row.diagram_shape if old_row else '',
        diagram_color=old_row.diagram_color if old_row else '#efefef',
        diagram_edgeattrib=old_row.diagram_edgeattrib if old_row else 'default',
        diagram_is_record=bool(old_row.diagram_is_record) if old_row else False,
        pinnable_cols=pinnable_cols,
    )


def componenttype_delete():
    ct_id = VerifyTableID('componenttype', request.args(0))
    if not ct_id:
        session.flash = "Invalid component type"
        redirect(URL('admin', 'componenttype_list'))

    row = db.componenttype(ct_id)
    if not row:
        session.flash = "Component type not found"
        redirect(URL('admin', 'componenttype_list'))

    if row.is_system:
        session.flash = "Cannot delete a system value"
        redirect(URL('admin', 'componenttype_list'))

    count = db(db.component.componenttype == row.name).count()
    if count > 0:
        session.flash = "Type '%s' is in use (%d component%s). Reassign first." % (
            row.name, count, 's' if count != 1 else '')
        redirect(URL('admin', 'componenttype_list'))

    db(db.componenttype.id == ct_id).delete()
    session.flash = "Deleted '%s'" % row.name
    redirect(URL('admin', 'componenttype_list'))


# ---------------------------------------------------------------------------
# Diagram Edge Types
# ---------------------------------------------------------------------------

def diagramedge_list():
    rows = db(db.diagramedge.id > 0).select(orderby=db.diagramedge.sort_order | db.diagramedge.name)
    return dict(rows=rows)


def diagramedge_update():
    de_id = VerifyTableID('diagramedge', request.args(0)) if request.args(0) else None
    old_row = db.diagramedge(de_id) if de_id else None

    if not de_id:
        _max = db(db.diagramedge.id > 0).select(
            db.diagramedge.sort_order.max()
        ).first()[db.diagramedge.sort_order.max()] or 0
        db.diagramedge.sort_order.default = _max + 1

    if old_row and old_row.name in BUILTIN_WIRE_TYPES:
        db.diagramedge.name.requires = IS_IN_SET([old_row.name], zero=None, error_message='This wire type is built in, so its name cannot be changed')
        db.diagramedge.name.widget = SQLFORM.widgets.string.widget
        db.diagramedge.name.comment = 'Built in: the name cannot be changed'

    form = SQLFORM(db.diagramedge, old_row, showid=False, deletable=False,
                   fields=['name', 'stroke_color', 'stroke_width', 'stroke_style', 'arrow_start', 'arrow_end', 'sort_order'])
    disable_autocomplete(form)

    old_name = old_row.name if old_row else None
    if form.process(onvalidation=lambda form: name_all_diagram_wires()).accepted:
        if old_name:
            restyle_diagram_wires(old_name, form.vars.name)
        if old_name and form.vars.name != old_name:
            db(db.componenttype.diagram_edgeattrib == old_name).update(diagram_edgeattrib=form.vars.name)
        session.flash = "Saved"
        redirect(URL('admin', 'diagramedge_list'))
    elif form.errors:
        response.flash = "Please correct the errors below"

    return dict(form=form, old_row=old_row)


def diagramedge_delete():
    de_id = VerifyTableID('diagramedge', request.args(0))
    if not de_id:
        session.flash = "Invalid edge type"
        redirect(URL('admin', 'diagramedge_list'))

    row = db.diagramedge(de_id)
    if not row:
        session.flash = "Edge type not found"
        redirect(URL('admin', 'diagramedge_list'))

    if row.name in BUILTIN_WIRE_TYPES:
        session.flash = "'%s' is built in and cannot be deleted" % row.name
        redirect(URL('admin', 'diagramedge_list'))

    in_use = db(db.componenttype.diagram_edgeattrib == row.name).count()
    if in_use > 0:
        session.flash = "Edge type '%s' is used by %d component type%s. Reassign first." % (
            row.name, in_use, 's' if in_use != 1 else '')
        redirect(URL('admin', 'diagramedge_list'))

    # Models' diagrams don't block the delete, but say which ones use it first.
    name_all_diagram_wires()
    used_by = models_using_wire_type(row.name)
    form = None
    if used_by:
        form = SQLFORM.factory(formstyle='divs', table_name='confirm_delete', submit_button='Delete edge type')
        form.element('input[type=submit]')['_class'] = 'btn btn-danger'
        if not form.process(formname='confirm_delete_edge_%s' % de_id, message_onsuccess=None).accepted:
            return dict(row=row, used_by=used_by, form=form)

    delete_wire_type(row)
    session.flash = "Deleted '%s'" % row.name
    redirect(URL('admin', 'diagramedge_list'))


# ---------------------------------------------------------------------------
# Diagram Connectors
# ---------------------------------------------------------------------------

def connector_list():
    rows = db(db.diagram_connector.id > 0).select(
        orderby=db.diagram_connector.sort_order | db.diagram_connector.name)
    return dict(rows=rows)


def connector_update():
    dc_id = VerifyTableID('diagram_connector', request.args(0)) if request.args(0) else None
    old_row = db.diagram_connector(dc_id) if dc_id else None

    if not dc_id:
        _max = db(db.diagram_connector.id > 0).select(
            db.diagram_connector.sort_order.max()
        ).first()[db.diagram_connector.sort_order.max()] or 0
        db.diagram_connector.sort_order.default = _max + 1

    form = SQLFORM(db.diagram_connector, old_row, showid=False, deletable=False,
                   fields=['name', 'left_count', 'right_count', 'left_label',
                           'right_label', 'fillcolor', 'custom_dot', 'sort_order'])
    disable_autocomplete(form)

    if form.process().accepted:
        session.flash = "Saved"
        redirect(URL('admin', 'connector_list'))
    elif form.errors:
        response.flash = "Please correct the errors below"

    return dict(form=form, old_row=old_row)


def connector_delete():
    dc_id = VerifyTableID('diagram_connector', request.args(0))
    if not dc_id:
        session.flash = "Invalid connector"
        redirect(URL('admin', 'connector_list'))

    row = db.diagram_connector(dc_id)
    if not row:
        session.flash = "Connector not found"
        redirect(URL('admin', 'connector_list'))

    db(db.diagram_connector.id == dc_id).delete()
    session.flash = "Deleted '%s'" % row.name
    redirect(URL('admin', 'connector_list'))


# ---------------------------------------------------------------------------
# Battery Chemistries
# ---------------------------------------------------------------------------

def chemistry_list():
    rows = db(db.chemistry.id > 0).select(orderby=db.chemistry.sort_order | db.chemistry.name)
    return dict(rows=rows)


def chemistry_update():
    chem_id = VerifyTableID('chemistry', request.args(0)) if request.args(0) else None
    old_row = db.chemistry(chem_id) if chem_id else None

    if not chem_id:
        _max = db(db.chemistry.id > 0).select(
            db.chemistry.sort_order.max()
        ).first()[db.chemistry.sort_order.max()] or 0
        db.chemistry.sort_order.default = _max + 1

    form = SQLFORM(db.chemistry, old_row, showid=False, deletable=False,
                   fields=['name', 'volt', 'sort_order'])
    disable_autocomplete(form)

    if form.process().accepted:
        if old_row and form.vars.name != old_row.name:
            db(db.battery.chemistry == old_row.name).update(chemistry=form.vars.name)
        session.flash = "Saved"
        redirect(URL('admin', 'chemistry_list'))
    elif form.errors:
        response.flash = "Please correct the errors below"

    return dict(form=form, old_row=old_row)


def chemistry_delete():
    chem_id = VerifyTableID('chemistry', request.args(0))
    if not chem_id:
        session.flash = "Invalid chemistry"
        redirect(URL('admin', 'chemistry_list'))

    row = db.chemistry(chem_id)
    if not row:
        session.flash = "Chemistry not found"
        redirect(URL('admin', 'chemistry_list'))

    count = db(db.battery.chemistry == row.name).count()
    if count > 0:
        session.flash = "Chemistry '%s' is used by %d batter%s. Reassign first." % (
            row.name, count, 'ies' if count != 1 else 'y')
        redirect(URL('admin', 'chemistry_list'))

    db(db.chemistry.id == chem_id).delete()
    session.flash = "Deleted '%s'" % row.name
    redirect(URL('admin', 'chemistry_list'))


# ---------------------------------------------------------------------------
# Controller Matrix (read-only reference view)
# ---------------------------------------------------------------------------

def controller_matrix():
    mt_rows = db(db.lookup.category == 'modeltype').select(
        orderby=db.lookup.sort_order | db.lookup.name)
    cat_rows = db(db.lookup.category == 'modelcategory').select(
        orderby=db.lookup.sort_order | db.lookup.name)

    # Flat field → label lookup from grouped model field definitions.
    field_labels = {
        f: db.model[f].label
        for group_name, fields in _MODEL_FIELD_GROUPS
        for f in fields
        if f in db.model.fields
    }

    categories = []
    for r in cat_rows:
        m = _parse_metadata(r.metadata)
        categories.append({
            'name':        r.name,
            'controllers': set(m.get('controllers', [])),
            'hide':        set(m.get('hide', [])),
            'important':   set(m.get('important', [])),
        })

    rows = []
    for r in mt_rows:
        m = _parse_metadata(r.metadata)
        mt_ctrl      = set(m.get('controllers', [])) or _ALL_CONTROLLERS
        mt_hide      = set(m.get('hide', []))
        mt_important = set(m.get('important', []))
        cells = []
        for cat in categories:
            cat_hide = cat['hide']
            all_hide = mt_hide | cat_hide
            hidden = []
            for f in sorted(all_hide):
                if f in mt_hide and f in cat_hide:
                    src = 'both'
                elif f in mt_hide:
                    src = 'type'
                else:
                    src = 'cat'
                hidden.append((f, field_labels.get(f, f), src))
            # Important = intersection of type important and category important
            important = sorted(
                mt_important & cat['important'],
                key=lambda f: field_labels.get(f, f)
            )
            important_labeled = [(f, field_labels.get(f, f)) for f in important]
            cells.append({
                'controllers': sorted(mt_ctrl & cat['controllers']),
                'hidden':      hidden,
                'important':   important_labeled,
            })
        rows.append({'name': r.name, 'cells': cells})

    return dict(rows=rows, categories=categories,
                all_controllers=sorted(_ALL_CONTROLLERS))


# ---------------------------------------------------------------------------
# Component Attributes Matrix (read-only reference view)
# ---------------------------------------------------------------------------

def component_matrix():
    ct_rows = db(db.componenttype.id > 0).select(
        orderby=db.componenttype.sort_order | db.componenttype.name)

    # Build flat ordered list of (fieldname, label) for all non-physical attrs.
    all_attrs = []
    seen = set()
    for _grp, _fields in _COMPONENT_ATTR_GROUPS:
        for f in _fields:
            if f not in seen and f in db.component.fields:
                all_attrs.append((f, db.component[f].label))
                seen.add(f)

    physical = _physical_attr_options()

    rows = []
    for r in ct_rows:
        attrs_set = set(r.attrs or [])
        cells = [(f, f in attrs_set) for f, _lbl in all_attrs]
        rows.append({'name': r.name, 'is_system': r.is_system, 'cells': cells})

    return dict(rows=rows, all_attrs=all_attrs, physical_attrs=physical)


# ---------------------------------------------------------------------------
# Data Integrity Report
# ---------------------------------------------------------------------------

def integrity_report():
    # Build field label lookup
    field_labels = {
        f: db.model[f].label
        for grp, fields in _MODEL_FIELD_GROUPS
        for f in fields
        if f in db.model.fields
    }

    # Gather important field sets per modeltype and modelcategory.
    # Effective important fields = modeltype.important ∩ modelcategory.important
    mt_important = {}
    for r in db(db.lookup.category == 'modeltype').select():
        m = _parse_metadata(r.metadata)
        mt_important[r.name] = set(m.get('important', []))

    cat_important = {}
    for r in db(db.lookup.category == 'modelcategory').select():
        m = _parse_metadata(r.metadata)
        cat_important[r.name] = set(m.get('important', []))

    models = db(db.model.modelstate > 3).select(orderby=db.model.name)
    non_retired_ids = {r.id for r in db(db.model.modelstate != 1).select(db.model.id)}
    can_export_tx_ids = {
        r.id for r in db(db.transmitter.can_export_config == True).select(db.transmitter.id)
    }
    flagged = []
    for model in models:
        mt_imp = mt_important.get(model.modeltype, set())
        cat_imp = cat_important.get(model.modelcategory, set())
        eff_important = mt_imp & cat_imp
        missing = [
            (f, field_labels.get(f, f))
            for f in sorted(eff_important)
            if f != 'configbackup' and not model[f]
        ]
        if model.transmitter in can_export_tx_ids and not model.configbackup:
            missing.append(('configbackup', db.model['configbackup'].label))
        if missing:
            flagged.append({'model': model, 'missing': missing})

    # Models with legacy switch records not yet migrated to model_switch
    legacy_switch_model_ids = {
        r.model for r in db(db.switch.id > 0).select(db.switch.model, distinct=True)
    }
    switch_pending = sorted(
        (db.model(mid) for mid in legacy_switch_model_ids
         if mid in non_retired_ids
         and not _migration_applied(f'model_switch_migrated_{mid}')),
        key=lambda m: m.name
    )

    # Models with an existing raw-DOT diagram not yet reviewed in the new editor
    diagram_model_ids = {
        r.id for r in db((db.model.id > 0) & (db.model.modelstate != 1)).select(db.model.id, db.model.diagram)
        if r.diagram
    }
    diagram_pending = sorted(
        (db.model(mid) for mid in diagram_model_ids
         if mid and not _migration_applied(f'model_diagram_migrated_{mid}')),
        key=lambda m: m.name
    )

    # Models with components but no diagram at all
    models_with_components = {
        r.model for r in db(db.model_component.id > 0).select(db.model_component.model, distinct=True)
    }
    diagram_generation_pending = sorted(
        (db.model(mid) for mid in models_with_components
         if mid in non_retired_ids
         and not db.model(mid).diagram
         and not _migration_applied(f'model_diagram_migrated_{mid}')),
        key=lambda m: m.name
    )

    # Transmitters with no switches defined
    txs_with_switches = {
        r.transmitter for r in db(db.transmitter_switch.id > 0).select(db.transmitter_switch.transmitter, distinct=True)
    }
    transmitters_no_switches = [
        tx for tx in db(db.transmitter.id > 0).select(orderby=db.transmitter.name)
        if tx.id not in txs_with_switches
    ]

    return dict(flagged=flagged, total=len(models),
                switch_pending=switch_pending,
                diagram_pending=diagram_pending,
                diagram_generation_pending=diagram_generation_pending,
                transmitters_no_switches=transmitters_no_switches)


# ---------------------------------------------------------------------------
# Model Export Settings
# ---------------------------------------------------------------------------

def appearance():
    """Header colour, accent colour and corner roundness. Defaults and
    validation live in models/m_theme.py."""
    response.title = 'Appearance'
    form = SQLFORM.factory()
    if form.process(formname='appearance').accepted:
        pv = request.post_vars
        for setting, default in THEME_DEFAULTS.items():
            value = None if pv.reset else theme_clean(setting, pv.get(setting))
            # Only differences are stored, so later theme.css changes still apply.
            if value is None or value == default:
                db(db.appearance.setting == setting).delete()
            else:
                db.appearance.update_or_insert(db.appearance.setting == setting,
                                               setting=setting, setting_value=str(value))
        session.flash = 'Appearance reset to defaults' if pv.reset else 'Appearance saved'
        redirect(URL('admin', 'appearance'))
    return dict(form=form, values=theme_settings())


def export_config():
    """Edit which sections the model export prints, their order, and the
    fields per section. Registry and defaults live in models/m_export.py."""
    form = SQLFORM.factory()
    if form.process(formname='exportconfig').accepted:
        pv = request.post_vars
        if pv.reset:
            db(db.export_section.id > 0).delete()
            session.flash = 'Export settings reset to defaults'
        else:
            for spec in EXPORT_SECTIONS:
                key = spec['key']
                avail = [k for k, _l in export_available_fields(spec)]
                fields = [f for f in pv.getlist('f_' + key) if f in avail]
                opts = {}
                defaults = spec.get('options') or {}
                if 'limit' in defaults:
                    try:
                        opts['limit'] = max(0, min(100, int(pv.get('opt_%s_limit' % key))))
                    except (ValueError, TypeError):
                        opts['limit'] = defaults['limit']
                if 'thumbs' in defaults:
                    opts['thumbs'] = bool(pv.get('opt_%s_thumbs' % key))
                try:
                    order = int(pv.get('ord_' + key))
                except (ValueError, TypeError):
                    order = 0
                db.export_section.update_or_insert(
                    db.export_section.section_key == key,
                    section_key=key,
                    enabled=bool(pv.get('en_' + key)),
                    sort_order=order,
                    shown_fields=fields,
                    section_options=json.dumps(opts),
                )
            session.flash = 'Export settings saved'
        redirect(URL('admin', 'export_config'))
    elif form.errors:
        response.flash = 'Unable to save export settings'

    sections = []
    for cfg in export_section_config():
        chosen = set(cfg.fields)
        sections.append(dict(
            key=cfg.key,
            title=cfg.spec['title'],
            icon=cfg.spec['icon'],
            enabled=cfg.enabled,
            order=cfg.order,
            fields=[(k, l, k in chosen) for k, l in export_available_fields(cfg.spec)],
            options=cfg.options,
            option_keys=list((cfg.spec.get('options') or {}).keys()),
        ))
    return dict(form=form, sections=sections)
