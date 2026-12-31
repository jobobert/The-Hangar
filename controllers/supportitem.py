def rendercard():
    
    model_id = VerifyTableID('model', request.args(0))
    if not model_id:
        return render_card_error('Unable to locate the associated model', 'supportitem', 'Support Items')

    si_query = db(db.supportitem.model == model_id)

    fields = ['item']
    addform = SQLFORM(db.supportitem, fields=fields, formstyle='bootstrap4_inline', submit_button='Add')
    disable_autocomplete(addform)
    addform.vars.model = model_id
    if addform.process(session=None, formname='siform').accepted:
        response.flash = "New Support Item Added"
    elif addform.errors:
        response.flash = "Error Adding New Support Item"

    del_id = 0
    deleteform = SQLFORM.factory()
    if deleteform.process(session=None, formname='supportdeleteform').accepted:
        for y, z in request.vars.items():
            if z == "Remove":
                del_id = y
                db(db.supportitem.id == del_id).delete()
                response.flash = "Removal Success"
                #response.flash = str(del_id) + " Removal Success"
    elif deleteform.errors:
        response.flash = "Removal Failure"

    # After the forms above, which may have added or removed one.
    si_count = si_query.count()
    items = si_query.select()

    return dict(items=items, model_id=model_id, item_count=si_count, addform=addform, deleteform=deleteform)

def remove():

    item_id = VerifyTableID('supportitem', request.args(0))

    if item_id:
        item = db.supportitem(item_id)
        model_id = item.model if item else None
        db(db.supportitem.id == item_id).delete()
        session.flash = "Support item removed successfully"
        redirect(URL('model', 'index', args=model_id))
    else:
        session.flash = "Invalid support item ID"
        redirect(URL('default', 'index'))

def update():
    """Edit a support item. They are added from the model page."""
    response.title = 'Update Support Item'

    item_id = VerifyTableID('supportitem', request.args(0), URL('model', 'listview'), prefer_referer=True)
    model_id = db.supportitem(item_id).model

    form = SQLFORM(db.supportitem, item_id, fields=['item', 'notes', 'img'],
                   upload=URL('default', 'download'), showid=False)
    disable_autocomplete(form)
    if form.process().accepted:
        session.flash = 'Support Item Updated'
        redirect(URL('model', 'index', args=model_id) if model_id else URL('model', 'listview'))
    elif form.errors:
        response.flash = 'Error Saving Support Item'

    return dict(form=form)
