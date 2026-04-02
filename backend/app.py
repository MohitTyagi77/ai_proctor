import csv
import io
from datetime import datetime

from flask import Flask, jsonify, render_template, request, send_file
from flask_socketio import SocketIO, emit

from backend.engine import ProctorEngine
from backend.models import Infraction, ProctorSession, db

SCORE_RULES = {
    'multiple_faces': 1.4,
    'no_face': 1.2,
}

STATUS_TEXT = {
    'monitoring': 'Monitoring Active',
    'no_face': 'No Face Detected',
    'multiple_faces': 'Multiple Faces Detected',
}


def _default_client_state():
    return {
        'trust_score': 100.0,
        'last_infractions': [],
        'session_id': None,
        'last_status': STATUS_TEXT['monitoring'],
    }


def _determine_status(active_infractions):
    if 'multiple_faces' in active_infractions:
        return STATUS_TEXT['multiple_faces']
    if 'no_face' in active_infractions:
        return STATUS_TEXT['no_face']
    return STATUS_TEXT['monitoring']


def _compute_trust_score(current_score, active_infractions, previous_infractions):
    if not active_infractions:
        return min(100.0, current_score + 0.2)

    repeat_factor = 1.15 if set(active_infractions) == set(previous_infractions) else 1.0
    decay = sum(SCORE_RULES.get(infraction, 0.5) for infraction in active_infractions) * repeat_factor
    return max(0.0, current_score - decay)


def _log_new_infractions(session_id, current_infractions, previous_infractions, detected_at):
    new_infractions = set(current_infractions) - set(previous_infractions)
    for infraction_type in new_infractions:
        db.session.add(
            Infraction(
                session_id=session_id,
                type=infraction_type,
                trust_score_impact=SCORE_RULES.get(infraction_type, 0.5),
                confidence=1.0,
                timestamp=detected_at,
            )
        )


def create_app():
    app = Flask(__name__, template_folder='../templates', static_folder='../static')
    app.config['SECRET_KEY'] = 'secret!'
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///proctor.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

    db.init_app(app)
    socketio = SocketIO(app, cors_allowed_origins='*', async_mode='threading')
    engine = ProctorEngine()
    clients = {}

    @app.route('/')
    def index():
        return render_template('index.html')

    @app.route('/api/session/<int:session_id>')
    def session_summary(session_id):
        session = db.session.get(ProctorSession, session_id)
        if not session:
            return jsonify({'error': 'Session not found'}), 404
        return jsonify({**session.to_dict(), 'infractions': [entry.to_dict() for entry in session.infractions]})

    @app.route('/api/session/<int:session_id>/report')
    def export_report(session_id):
        session = db.session.get(ProctorSession, session_id)
        if not session:
            return jsonify({'error': 'Session not found'}), 404

        fmt = request.args.get('format', 'json').lower()
        if fmt == 'csv':
            output = io.StringIO()
            writer = csv.DictWriter(output, fieldnames=['timestamp', 'type', 'trust_score_impact', 'confidence'])
            writer.writeheader()
            for item in session.infractions:
                writer.writerow({
                    'timestamp': item.timestamp.isoformat(),
                    'type': item.type,
                    'trust_score_impact': item.trust_score_impact,
                    'confidence': item.confidence,
                })

            csv_bytes = io.BytesIO(output.getvalue().encode('utf-8'))
            csv_bytes.seek(0)
            return send_file(
                csv_bytes,
                mimetype='text/csv',
                as_attachment=True,
                download_name=f'session_{session.id}_infractions.csv',
            )

        return jsonify({
            'session': session.to_dict(),
            'infractions': [entry.to_dict() for entry in session.infractions],
            'generated_at': datetime.utcnow().isoformat(),
        })

    @socketio.on('connect')
    def handle_connect():
        session = ProctorSession(socket_id=request.sid)
        db.session.add(session)
        db.session.commit()

        client_state = _default_client_state()
        client_state['session_id'] = session.id
        clients[request.sid] = client_state

        emit('session_started', {'session_id': session.id})

    @socketio.on('disconnect')
    def handle_disconnect():
        client = clients.pop(request.sid, None)
        if not client or not client.get('session_id'):
            return

        session = db.session.get(ProctorSession, client['session_id'])
        if session:
            session.ended_at = datetime.utcnow()
            session.final_trust_score = client['trust_score']
            db.session.commit()

    @socketio.on('video_frame')
    def handle_video_frame(data):
        sid = request.sid
        client = clients.setdefault(sid, _default_client_state())

        result = engine.process_frame(data.get('image', ''))
        if result.get('error'):
            emit('processing_error', {'message': result['error']})
            return

        active_infractions = list(result.get('active_infractions', []))
        current_score = _compute_trust_score(
            current_score=float(client['trust_score']),
            active_infractions=active_infractions,
            previous_infractions=client['last_infractions'],
        )

        detected_at = datetime.utcnow()
        session_id = client.get('session_id')
        if session_id:
            _log_new_infractions(
                session_id=session_id,
                current_infractions=active_infractions,
                previous_infractions=client['last_infractions'],
                detected_at=detected_at,
            )
            session = db.session.get(ProctorSession, session_id)
            if session:
                session.final_trust_score = current_score
            db.session.commit()

        status = _determine_status(active_infractions)
        infraction_events = [
            {
                'type': infraction,
                'timestamp': detected_at.isoformat(),
            }
            for infraction in active_infractions
        ]

        client['trust_score'] = current_score
        client['last_infractions'] = active_infractions
        client['last_status'] = status

        emit('proctor_result', {
            'session_id': session_id,
            'timestamp': detected_at.isoformat(),
            'trust_score': round(current_score, 1),
            'status': status,
            'is_infraction': bool(active_infractions),
            'active_infractions': active_infractions,
            'infraction_events': infraction_events,
            'face_count': result.get('face_count', 0),
        })

    return app, socketio
