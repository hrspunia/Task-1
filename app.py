from flask import Flask, render_template, request, jsonify, send_file, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os
from scraper import CourtScraper
from models import db, QueryLog, CaseData
import logging

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///court_data.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize database
db.init_app(app)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize scraper
scraper = CourtScraper()

@app.before_first_request
def create_tables():
    """Create database tables"""
    db.create_all()

@app.route('/')
def index():
    """Home page with search form"""
    case_types = [
        'Civil Appeal',
        'Criminal Appeal',
        'Writ Petition',
        'Civil Suit',
        'Criminal Misc.',
        'Regular Second Appeal',
        'Contempt Petition',
        'Company Petition'
    ]
    years = list(range(2024, 1999, -1))  # Last 25 years
    return render_template('index.html', case_types=case_types, years=years)

@app.route('/search', methods=['POST'])
def search_case():
    """Handle case search requests"""
    try:
        case_type = request.form.get('case_type')
        case_number = request.form.get('case_number')
        filing_year = request.form.get('filing_year')
        
        # Validate inputs
        if not all([case_type, case_number, filing_year]):
            flash('All fields are required', 'error')
            return render_template('index.html')
        
        # Log the query
        query_log = QueryLog(
            case_type=case_type,
            case_number=case_number,
            filing_year=filing_year,
            timestamp=datetime.utcnow()
        )
        db.session.add(query_log)
        
        # Scrape case data
        case_data = scraper.fetch_case_data(case_type, case_number, filing_year)
        
        if case_data:
            # Store successful response
            case_record = CaseData(
                query_id=query_log.id,
                parties=case_data.get('parties', ''),
                filing_date=case_data.get('filing_date'),
                next_hearing_date=case_data.get('next_hearing_date'),
                latest_order_link=case_data.get('latest_order_link', ''),
                raw_response=str(case_data)
            )
            db.session.add(case_record)
            query_log.status = 'success'
            
            db.session.commit()
            
            return render_template('results.html', 
                                 case_data=case_data,
                                 case_type=case_type,
                                 case_number=case_number,
                                 filing_year=filing_year)
        else:
            query_log.status = 'failed'
            db.session.commit()
            flash('Case not found or unable to fetch data', 'error')
            return render_template('index.html')
            
    except Exception as e:
        logger.error(f"Error in search_case: {str(e)}")
        flash('An error occurred while searching. Please try again.', 'error')
        return render_template('index.html')

@app.route('/download_pdf/<path:pdf_url>')
def download_pdf(pdf_url):
    """Download PDF from court website"""
    try:
        pdf_content = scraper.download_pdf(pdf_url)
        if pdf_content:
            return send_file(
                pdf_content,
                as_attachment=True,
                download_name=f"court_order_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                mimetype='application/pdf'
            )
        else:
            flash('Unable to download PDF', 'error')
            return redirect(request.referrer)
    except Exception as e:
        logger.error(f"Error downloading PDF: {str(e)}")
        flash('Error downloading PDF', 'error')
        return redirect(request.referrer)

@app.route('/api/health')
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'timestamp': datetime.utcnow().isoformat()})

@app.errorhandler(404)
def not_found(error):
    return render_template('index.html'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    flash('An internal error occurred', 'error')
    return render_template('index.html'), 500

if __name__ == '__main__':
    app.run(debug=os.environ.get('FLASK_DEBUG', False), host='0.0.0.0', port=5000)
