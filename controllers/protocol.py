
def index():
    response.title = 'Protocol'

    protocol_id = VerifyTableID('protocol', request.args(0), URL('protocol', 'listview'), prefer_referer=True)
    
    protocol = db.protocol(protocol_id) or redirect(URL('default', 'index'))

    models = db((db.model.protocol == protocol_id) & (db.model.modelstate != 1)).select()
    transmitters = db(db.transmitter.protocol.contains(protocol_id)).select()
    
    return dict(protocol=protocol, models=models, transmitters=transmitters)

def listview():
    protocols = db(db.protocol).select()
    return dict(protocols=protocols)


def update():
    response.title = 'Add/Update Protocol'

    form = SQLFORM(db.protocol, request.args(0), upload=URL('default', 'download'), _id='protocolform', showid=False)
    disable_autocomplete(form)
    if form.process().accepted:
        session.flash = "Protocol Added/Updated"
        redirect(URL('protocol', 'index', args=form.vars.id, extension="html"))
    elif form.errors:
        response.flash = "Error Adding/Updating Protocol"
    else:
        pass
    
    return dict(form=form)