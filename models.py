from datetime import datetime

from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()


class ProctorSession(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    socket_id = db.Column(db.String(128), nullable=False, index=True)
    started_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    ended_at = db.Column(db.DateTime, nullable=True)
    final_trust_score = db.Column(db.Float, default=100.0, nullable=False)

    infractions = db.relationship(
        'Infraction',
        backref='session',
        lazy=True,
        cascade='all, delete-orphan',
    )

    def to_dict(self):
        return {
            'id': self.id,
            'socket_id': self.socket_id,
            'started_at': self.started_at.isoformat() if self.started_at else None,
            'ended_at': self.ended_at.isoformat() if self.ended_at else None,
            'final_trust_score': self.final_trust_score,
        }


class Infraction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(
        db.Integer,
        db.ForeignKey('proctor_session.id'),
        nullable=False,
        index=True,
    )
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    type = db.Column(db.String(50), nullable=False)
    trust_score_impact = db.Column(db.Float, nullable=False)
    confidence = db.Column(db.Float, nullable=True)

    def to_dict(self):
        return {
            'id': self.id,
            'session_id': self.session_id,
            'timestamp': self.timestamp.isoformat(),
            'type': self.type,
            'trust_score_impact': self.trust_score_impact,
            'confidence': self.confidence,
        }
