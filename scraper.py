import requests
from bs4 import BeautifulSoup
import re
from datetime import datetime
from playwright.sync_api import sync_playwright
import time
import logging
import io
from urllib.parse import urljoin, urlparse

logger = logging.getLogger(__name__)

class CourtScraper:
    def __init__(self):
        self.base_url = "https://districts.ecourts.gov.in"
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
    
    def fetch_case_data(self, case_type, case_number, filing_year):
        """
        Fetch case data from Delhi District Court eCourts portal
        Using Playwright to handle dynamic content and potential CAPTCHAs
        """
        try:
            with sync_playwright() as p:
                # Launch browser in headless mode
                browser = p.chromium.launch(headless=True)
                context = browser.new_context(
                    user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                )
                page = context.new_page()
                
                # Navigate to Delhi District Court case status page
                page.goto("https://districts.ecourts.gov.in/delhi/case-status")
                
                # Wait for page to load
                page.wait_for_load_state('networkidle')
                
                # Handle CAPTCHA if present
                captcha_handled = self._handle_captcha(page)
                if not captcha_handled:
                    logger.warning("CAPTCHA detected but not handled automatically")
                
                # Fill the search form
                self._fill_search_form(page, case_type, case_number, filing_year)
                
                # Submit and get results
                case_data = self._extract_case_data(page)
                
                browser.close()
                return case_data
                
        except Exception as e:
            logger.error(f"Error in fetch_case_data: {str(e)}")
            return None
    
    def _handle_captcha(self, page):
        """
        Handle CAPTCHA using multiple strategies:
        1. Check if CAPTCHA is present
        2. Try to solve simple text CAPTCHAs
        3. Wait for manual intervention if needed
        """
        try:
            # Check for CAPTCHA elements
            captcha_img = page.query_selector('img[src*="captcha"]')
            captcha_input = page.query_selector('input[name*="captcha"]')
            
            if captcha_img and captcha_input:
                logger.info("CAPTCHA detected")
                
                # Strategy 1: Simple text CAPTCHA solving
                captcha_src = captcha_img.get_attribute('src')
                if captcha_src:
                    # Download and process CAPTCHA image
                    captcha_text = self._solve_simple_captcha(captcha_src)
                    if captcha_text:
                        captcha_input.fill(captcha_text)
                        return True
                
                # Strategy 2: Manual intervention mode
                # In production, you could integrate with 2captcha or similar service
                logger.warning("Manual CAPTCHA intervention required")
                return False
            
            return True  # No CAPTCHA present
            
        except Exception as e:
            logger.error(f"Error handling CAPTCHA: {str(e)}")
            return False
    
    def _solve_simple_captcha(self, captcha_src):
        """
        Attempt to solve simple text-based CAPTCHAs
        This is a basic implementation - in production you'd use OCR libraries
        """
        try:
            # Download CAPTCHA image
            response = self.session.get(captcha_src)
            if response.status_code == 200:
                # Basic pattern matching for simple CAPTCHAs
                # This would need to be enhanced based on actual CAPTCHA format
                # For now, return None to indicate manual intervention needed
                return None
        except:
            return None
    
    def _fill_search_form(self, page, case_type, case_number, filing_year):
        """Fill the case search form"""
        try:
            # Select case type
            case_type_selector = 'select[name="case_type"]'
            if page.query_selector(case_type_selector):
                page.select_option(case_type_selector, case_type)
            
            # Fill case number
            case_number_input = 'input[name="case_number"]'
            if page.query_selector(case_number_input):
                page.fill(case_number_input, case_number)
            
            # Fill filing year
            year_selector = 'select[name="filing_year"]'
            if page.query_selector(year_selector):
                page.select_option(year_selector, str(filing_year))
            
            # Submit form
            submit_button = 'button[type="submit"], input[type="submit"]'
            page.click(submit_button)
            
            # Wait for results
            page.wait_for_load_state('networkidle')
            
        except Exception as e:
            logger.error(f"Error filling search form: {str(e)}")
            raise
    
    def _extract_case_data(self, page):
        """Extract case information from results page"""
        try:
            # Wait for results to load
            page.wait_for_selector('.case-details, .result-table, table', timeout=10000)
            
            case_data = {}
            
            # Extract parties names
            parties_element = page.query_selector('td:has-text("Parties"), .parties')
            if parties_element:
                case_data['parties'] = parties_element.inner_text().strip()
            
            # Extract filing date
            filing_date_element = page.query_selector('td:has-text("Filing Date"), .filing-date')
            if filing_date_element:
                date_text = filing_date_element.inner_text()
                case_data['filing_date'] = self._parse_date(date_text)
            
            # Extract next hearing date
            hearing_date_element = page.query_selector('td:has-text("Next Hearing"), .next-hearing')
            if hearing_date_element:
                date_text = hearing_date_element.inner_text()
                case_data['next_hearing_date'] = self._parse_date(date_text)
            
            # Extract order/judgment links
            pdf_links = page.query_selector_all('a[href*=".pdf"], a:has-text("Order"), a:has-text("Judgment")')
            if pdf_links:
                # Get the most recent order link
                latest_link = pdf_links[0].get_attribute('href')
                if latest_link:
                    case_data['latest_order_link'] = urljoin(self.base_url, latest_link)
            
            # Extract case status
            status_element = page.query_selector('td:has-text("Status"), .status')
            if status_element:
                case_data['status'] = status_element.inner_text().strip()
            
            return case_data if case_data else None
            
        except Exception as e:
            logger.error(f"Error extracting case data: {str(e)}")
            return None
    
    def _parse_date(self, date_string):
        """Parse date from various formats"""
        try:
            # Remove extra whitespace and common prefixes
            date_string = re.sub(r'^(Filing Date|Next Hearing|Date):\s*', '', date_string.strip())
            
            # Try common date formats
            formats = ['%d/%m/%Y', '%d-%m-%Y', '%Y-%m-%d', '%d.%m.%Y']
            
            for fmt in formats:
                try:
                    return datetime.strptime(date_string, fmt).date()
                except ValueError:
                    continue
            
            return None
        except:
            return None
    
    def download_pdf(self, pdf_url):
        """Download PDF file from court website"""
        try:
            response = self.session.get(pdf_url, timeout=30)
            if response.status_code == 200 and 'pdf' in response.headers.get('content-type', '').lower():
                return io.BytesIO(response.content)
            return None
        except Exception as e:
            logger.error(f"Error downloading PDF: {str(e)}")
            return None
