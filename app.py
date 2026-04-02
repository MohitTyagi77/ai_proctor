import csv
import io
from datetime import datetime

from flask import Flask, jsonify, render_template, request, send_file
from flask_socketio import SocketIO, emit

from engine import ProctorEngine
from models import Infraction, ProctorSession, db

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


@app.route('/api/session/<int:session_id>')
def session_summary(session_id):
    session = db.session.get(ProctorSession, session_id)
    if not session:
        return jsonify({'error': 'Session not found'}), 404
    return jsonify(
        {
            **session.to_dict(),
            'infractions': [entry.to_dict() for entry in session.infractions],
        }
    )


@app.route('/api/session/<int:session_id>/report')
def export_report(session_id):
    session = db.session.get(ProctorSession, session_id)
    if not session:
        return jsonify({'error': 'Session not found'}), 404
    fmt = request.args.get('format', 'json').lower()

    if fmt == 'csv':
        output = io.StringIO()
        writer = csv.DictWriter(
            output,
            fieldnames=['timestamp', 'type', 'trust_score_impact', 'confidence'],
        )
        writer.writeheader()
        for item in session.infractions:
            writer.writerow(
                {
                    'timestamp': item.timestamp.isoformat(),
                    'type': item.type,
                    'trust_score_impact': item.trust_score_impact,
                    'confidence': item.confidence,
                }
            )

        csv_bytes = io.BytesIO(output.getvalue().encode('utf-8'))
        csv_bytes.seek(0)
        return send_file(
            csv_bytes,
            mimetype='text/csv',
            as_attachment=True,
            download_name=f'session_{session.id}_infractions.csv',
        )

    payload = {
        'session': session.to_dict(),
        'infractions': [entry.to_dict() for entry in session.infractions],
        'generated_at': datetime.utcnow().isoformat(),
    }
    return jsonify(payload)


def _default_client_state():
    return {
        'trust_score': 100.0,
        'voice_buffer': 0,
        'voice_active': False,
        'last_infractions': [],
        'session_id': None,
    }


def _log_new_infractions(session_id, current_infractions, previous_infractions):
    new_infractions = set(current_infractions) - set(previous_infractions)
    for infraction_type in new_infractions:
        impact = SCORE_RULES.get(infraction_type, 0.5)
        db.session.add(
            Infraction(
                session_id=session_id,
                type=infraction_type,
                trust_score_impact=impact,
                confidence=1.0,
            )
        )


@socketio.on('connect')
def handle_connect():
    session = ProctorSession(socket_id=request.sid)
    db.session.add(session)
    db.session.commit()

    client_state = _default_client_state()
    client_state['session_id'] = session.id
    clients[request.sid] = client_state

    emit('session_started', {'session_id': session.id})
    print(f'Client connected: {request.sid}, session={session.id}')


@socketio.on('disconnect')
def handle_disconnect():
    client = clients.pop(request.sid, None)

    if not client or not client.get('session_id'):
        print(f'Client disconnected: {request.sid}')
        return

    session = db.session.get(ProctorSession, client['session_id'])
    if session:
        session.ended_at = datetime.utcnow()
        session.final_trust_score = client['trust_score']
        db.session.commit()

    print(f'Client disconnected: {request.sid}, session={client["session_id"]}')


@socketio.on('voice_activity')
def handle_voice_activity(data):
    sid = request.sid
    client = clients.setdefault(sid, _default_client_state())

    if data.get('voice_detected'):
        client['voice_buffer'] += 1
    else:
        client['voice_buffer'] = max(0, client['voice_buffer'] - 1)

    client['voice_active'] = client['voice_buffer'] >= 2


@socketio.on('video_frame')
def handle_video_frame(data):
    sid = request.sid
    client = clients.setdefault(sid, _default_client_state())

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

    session_id = client.get('session_id')
    if session_id:
        _log_new_infractions(
            session_id=session_id,
            current_infractions=active_infractions,
            previous_infractions=client['last_infractions'],
        )
        session = db.session.get(ProctorSession, session_id)
        if session:
            session.final_trust_score = current_score
        db.session.commit()

    client['trust_score'] = current_score
    client['last_infractions'] = active_infractions

    emit(
        'proctor_result',
        {
            'session_id': session_id,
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
