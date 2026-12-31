def index():

    battery_id = VerifyTableID('battery', request.args(0), URL('battery', 'listview'), prefer_referer=True)

    #battery_id = request.args(0)
    battery = db(db.battery.id == battery_id).select().first() or redirect(URL('battery', 'listview'))

    response.title = "Battery: " + battery.name

    models = models_and_batteries(
        (db.battery.id == battery_id) & (db.model.modelstate != 1)).select(
        db.model.id, db.model.name, db.model.img, db.model.modelstate)

    return dict(battery=battery, models=models)


def listview():
    batteries = db(db.battery).select(orderby=db.battery.chemistry | db.battery.cellcount | db.battery.mah | db.battery.crating)
    return dict(batteries=batteries)


def addcount():
    row = db.battery(VerifyTableID('battery', request.args(0), URL('battery', 'listview')))
    row.update_record(ownedcount=(row.ownedcount or 0) + 1)
    return redirect(RefererOrDefault(URL('battery', 'listview')))


def subtractcount():
    row = db.battery(VerifyTableID('battery', request.args(0), URL('battery', 'listview')))
    row.update_record(ownedcount=max(0, (row.ownedcount or 0) - 1))
    return redirect(RefererOrDefault(URL('battery', 'listview')))


def update():
    response.title = "Add/Update Battery"

    form = SQLFORM(db.battery, request.args(0), upload=URL('default', 'download'), showid=False, submit_button='Submit')
    form.process(message_onsuccess='Battery %s' % ('updated' if request.args else 'added'))

    if form.accepted:
        session.flash = response.flash     # keep the message across the redirect
        redirect(URL('battery', 'index', args=form.vars.id, extension="html"))
    
    disable_autocomplete(form)

    return dict(form=form)


def rendercard():
   
    model_id = VerifyTableID('model', request.args(0))
    if not model_id:
        return render_card_error('Unable to locate the associated model', 'battery', 'Batteries')

    fields = ['battery', 'quantity']
    addform = SQLFORM(db.model_battery, fields=fields,
                      formstyle='bootstrap4_inline', submit_button='Add')
    addform.vars.model = model_id
    if addform.process(session=None, formname='batteryform').accepted:
        response.flash = "Battery added to model"
    elif addform.errors:
        response.flash = "Error adding battery to model"

    newform = SQLFORM.factory(
        db.battery.cellcount, db.battery.mah, db.battery.chemistry,
        db.battery.crating, db.battery.ownedcount,
        db.model_battery.quantity,
        formstyle='divs'
    )
    disable_autocomplete(newform)
    if newform.process(session=None, formname='newbattery').accepted:
        new_id = db.battery.insert(
            cellcount=newform.vars.cellcount, mah=newform.vars.mah,
            chemistry=newform.vars.chemistry, crating=newform.vars.crating,
            ownedcount=newform.vars.ownedcount
        )
        db.model_battery.insert(model=model_id, battery=new_id, quantity=newform.vars.quantity)
        response.flash = "Battery added to model"
    elif newform.errors:
        response.flash = "Error Creating New Battery"

    del_id = 0
    deleteform = SQLFORM.factory()
    if deleteform.process(session=None, formname='batterydeleteform').accepted:
        for y, z in request.vars.items():
            if z == "Remove":
                del_id = y
                db(db.model_battery.id == del_id).delete()
                response.flash = "Removal Success"

    elif deleteform.errors:
        response.flash = "Removal Failure"

    battery_query = db(db.model_battery.model == model_id)
    battery_count = battery_query.count()
    model_batteries = battery_query.select()

    return dict(model_batteries=model_batteries, model_id=model_id, addform=addform, newform=newform, deleteform=deleteform, battery_count=battery_count)
 
def removefrommodel():
    # try to do this via ajax sometime...

    model_id = VerifyTableID('model', request.args(0)) or redirect(URL('default', 'index'))
    relationship_id = VerifyTableID('model_battery', request.args(1)) or redirect(URL('default', 'index'))
    db(db.model_battery.id == relationship_id).delete()

    return redirect(URL('model', 'index.html', args=model_id))
