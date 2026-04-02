from backend.app import create_app
from backend.models import db

app, socketio = create_app()


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    socketio.run(app, debug=True, allow_unsafe_werkzeug=True)
