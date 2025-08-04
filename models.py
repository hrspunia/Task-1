from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

db = SQLAlchemy()

class QueryLog(db.Model):
    """Log all search queries"""
    __tablename__ = 'query_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    case_type = db.Column(db.String(100), nullable=False)
    case_number = db.Column(db.String(50), nullable=False)
    filing_year = db.Column(db.Integer, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default='pending')  # pending, success, failed
    
    # Relationship
    case_data = db.relationship('CaseData', backref='query', lazy=True)
    
    def __repr__(self):
        return f'<QueryLog {self.case_type} {self.case_number}/{self.filing_year}>'

class CaseData(db.Model):
    """Store extracted case information"""
    __tablename__ = 'case_data'
    
    id = db.Column(db.Integer, primary_key=True)
    query_id = db.Column(db.Integer, db.ForeignKey('query_logs.id'), nullable=False)
    
    parties = db.Column(db.Text)
    filing_date = db.Column(db.Date)
    next_hearing_date = db.Column(db.Date)
    latest_order_link = db.Column(db.String(500))
    status = db.Column(db.String(100))
    raw_response = db.Column(db.Text)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<CaseData {self.id}>'
