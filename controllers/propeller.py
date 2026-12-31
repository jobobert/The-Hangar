def rendercard():

    model_id = VerifyTableID('model', request.args(0))
    if not model_id:
        return render_card_error('Unable to locate the associated model', 'propeller', 'Propellers')

    si_query = db(db.propeller.model == model_id)

    fields = ['item']
    addform = SQLFORM(db.propeller, fields=fields, formstyle='bootstrap4_inline', submit_button='Add')
    disable_autocomplete(addform)
    addform.vars.model = model_id
    if addform.process(session=None, formname='propelleraddform').accepted:
        response.flash = "New Propeller Added"
    elif addform.errors:
        response.flash = "Error Adding New Propeller"

    del_id = 0
    deleteform = SQLFORM.factory()
    if deleteform.process(session=None, formname='propellerdeleteform').accepted:
        for y, z in request.vars.items():
            if z == "Remove":
                del_id = y
                db(db.propeller.id == del_id).delete()
                response.flash = "Removal Success"
                #response.flash = str(del_id) + " Removal Success"
    elif deleteform.errors:
        response.flash = "Removal Failure"

    # After the forms above, which may have added or removed one.
    si_count = si_query.count()
    items = si_query.select()

    return dict(items=items, model_id=model_id, item_count=si_count, addform=addform, deleteform=deleteform)

def listview():
    activemodels = db(db.model.modelstate > 1)._select(db.model._id)

    propellers = db(db.propeller.model.belongs(activemodels)).select(orderby=db.propeller.item | db.propeller.model)
    return dict(propellers=propellers)


def update():
    """Create (no id) or edit a propeller. It always belongs to a model."""
    response.title = 'Add/Update Propeller'

    propeller_id = VerifyTableID('propeller', request.args(0), URL('propeller', 'listview')) if request.args(0) else None

    db.propeller.model.requires = IS_IN_DB(db(db.model.modelstate != 1), 'model.id', '%(name)s',
                                           orderby=db.model.name, zero='Choose a model')
    if propeller_id:
        # Its own model may be retired; keep that choosable.
        db.propeller.model.requires = IS_IN_DB(
            db((db.model.modelstate != 1) | (db.model.id == db.propeller(propeller_id).model)),
            'model.id', '%(name)s', orderby=db.model.name, zero='Choose a model')

    form = SQLFORM(db.propeller, propeller_id, showid=False)
    disable_autocomplete(form)
    if form.process().accepted:
        session.flash = 'Propeller Updated' if propeller_id else 'Propeller Added'
        redirect(URL('propeller', 'listview'))
    elif form.errors:
        response.flash = 'Error Saving Propeller'

    return dict(form=form)
