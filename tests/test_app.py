import pytest
from app import app, db
from models import QueryLog, CaseData

@pytest.fixture
def client():
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    
    with app.test_client() as client:
        with app.app_context():
            db.create_all()
            yield client

def test_index_page(client):
    """Test the home page loads correctly"""
    rv = client.get('/')
    assert rv.status_code == 200
    assert b'Search Court Cases' in rv.data

def test_search_form_validation(client):
    """Test form validation"""
    rv = client.post('/search', data={
        'case_type': '',
        'case_number': '123',
        'filing_year': '2023'
    })
    assert rv.status_code == 200

def test_health_endpoint(client):
    """Test health check endpoint"""
    rv = client.get('/api/health')
    assert rv.status_code == 200
    data = rv.get_json()
    assert data['status'] == 'healthy'

def test_database_models():
    """Test database models"""
    with app.app_context():
        db.create_all()
        
        # Test QueryLog model
        query = QueryLog(
            case_type='Civil Appeal',
            case_number='123',
            filing_year=2023
        )
        db.session.add(query)
        db.session.commit()
        
        assert query.id is not None
        assert query.status == 'pending'
