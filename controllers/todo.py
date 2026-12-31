

def renderlist():
    
    activemodels = db(db.model.modelstate > 1)._select(db.model._id)

    todo_query = db((db.todo.complete == False)
                    & (db.todo.model.belongs(activemodels) | (db.todo.model == None))
                    )

    todo_count = todo_query.count()
    todos = todo_query.select(orderby=db.todo.model.name)

    return dict(todos=todos, todo_count=todo_count)


def rendercard():
    model_id = None
    todo_query = db(db.todo.complete == False)
    
    if request.args:
        model_id = VerifyTableID('model', request.args(0))
        if model_id:
            todo_query = db((db.todo.model == model_id) &
                        (db.todo.complete == False))
    
    form = SQLFORM(db.todo, submit_button='Add')
    disable_autocomplete(form)
    form.vars.model = model_id
    if form.process(session=None, formname='todoform').accepted:
        response.flash = "New Todo Added"
    elif form.errors:
        response.flash = "Error Adding New Todo " + str(form.errors)

    del_id = 0
    completeform = SQLFORM.factory()
    if completeform.process(session=None, formname='todocompleteform').accepted:
        for y, z in request.vars.items():
            if z == "Remove":
                del_id = y
                db(db.todo.id == del_id).update(complete=True)
                response.flash = "Todo Completed"
    elif completeform.errors:
        response.flash = "Todo Completion Failure " + str(completeform.errors)

    # After the forms above, which may have added or removed one.
    todo_count = todo_query.count()
    todos = todo_query.select()

    return dict(todos=todos, model_id=model_id, todo_count=todo_count, completeform=completeform, form=form)

 
def complete():
    todo_id = VerifyTableID('todo', request.args(0), URL('todo', 'listview'))
    db(db.todo.id == todo_id).update(complete=True)
    session.flash = 'Todo Completed'
    redirect(URL('todo', 'listview'))

def listview():
    activemodels = db(db.model.modelstate > 1)._select(db.model._id)

    todo_query = db((db.todo.complete == False)
                    & (db.todo.model.belongs(activemodels) | (db.todo.model == None))
                   )

    todos = todo_query.select(orderby=db.todo.model | db.todo.todo)
    return dict(todos=todos)

def update():
 
    response.title = 'Add/Update Todo'

    form = SQLFORM(db.todo, request.args(0), upload=URL('default', 'download'), deletable=True, showid=False).process(
        message_onsuccess='Document %s' % ('updated' if request.args else 'added'),
        next=(URL('todo', 'listview', args=request.vars.id, extension="html"))
    )

    disable_autocomplete(form)

    return dict(form=form)
