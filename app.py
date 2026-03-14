from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit
from engine import ProctorEngine
from models import db

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret!'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///proctor.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
socketio = SocketIO(app, cors_allowed_origins='*', async_mode='eventlet')

engine = ProctorEngine()

# sid -> runtime monitoring state
clients = {}

SCORE_RULES = {
    'multiple_faces': 1.5,
    'no_face': 1.0,
    'eyes_closed': 0.8,
    'voice_detected': 0.6,
}


@app.route('/')
def index():
    return render_template('index.html')


@socketio.on('connect')
def handle_connect():
    clients[request.sid] = {
        'trust_score': 100.0,
        'voice_buffer': 0,
        'voice_active': False,
        'last_infractions': [],
    }
    print(f'Client connected: {request.sid}')


@socketio.on('disconnect')
def handle_disconnect():
    clients.pop(request.sid, None)
    print(f'Client disconnected: {request.sid}')


@socketio.on('voice_activity')
def handle_voice_activity(data):
    sid = request.sid
    client = clients.setdefault(
        sid,
        {
            'trust_score': 100.0,
            'voice_buffer': 0,
            'voice_active': False,
            'last_infractions': [],
        },
    )

    if data.get('voice_detected'):
        client['voice_buffer'] += 1
    else:
        client['voice_buffer'] = max(0, client['voice_buffer'] - 1)

    client['voice_active'] = client['voice_buffer'] >= 2


@socketio.on('video_frame')
def handle_video_frame(data):
    sid = request.sid
    client = clients.setdefault(
        sid,
        {
            'trust_score': 100.0,
            'voice_buffer': 0,
            'voice_active': False,
            'last_infractions': [],
        },
    )

    result = engine.process_frame(data.get('image', ''))
    active_infractions = list(result.get('active_infractions', []))

    if client.get('voice_active'):
        active_infractions.append('voice_detected')

    current_score = float(client['trust_score'])

    if active_infractions:
        decay = sum(SCORE_RULES.get(infraction, 0.5) for infraction in active_infractions)
        current_score = max(0.0, current_score - decay)
    else:
        # slow recovery rewards stable behavior
        current_score = min(100.0, current_score + 0.15)

    client['trust_score'] = current_score
    client['last_infractions'] = active_infractions

    emit(
        'proctor_result',
        {
            'trust_score': round(current_score, 1),
            'is_infraction': bool(active_infractions),
            'infraction_type': active_infractions[0] if active_infractions else None,
            'active_infractions': active_infractions,
            'face_count': result.get('face_count', 0),
            'eyes_detected': result.get('eyes_detected', 0),
            'voice_detected': client.get('voice_active', False),
        },
    )


if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    socketio.run(app, debug=True)
