#data_processor.py
import json
import PyPDF2
from bs4 import BeautifulSoup
import requests
from typing import List, Dict

class DataProcessor:
    """Process various data sources into FAQ format"""
    
    @staticmethod
    def load_from_json(filepath: str) -> List[Dict]:
        """Load FAQs from JSON file"""
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    @staticmethod
    def save_to_json(faqs: List[Dict], filepath: str):
        """Save FAQs to JSON file"""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(faqs, f, indent=2, ensure_ascii=False)
    
    @staticmethod
    def extract_from_pdf(pdf_path: str) -> str:
        """Extract text from PDF"""
        text = ""
        with open(pdf_path, 'rb') as file:
            pdf_reader = PyPDF2.PdfReader(file)
            for page in pdf_reader.pages:
                text += page.extract_text() + "\n"
        return text
    
    @staticmethod
    def scrape_website(url: str, question_selector: str, 
                      answer_selector: str) -> List[Dict]:
        """Scrape FAQs from website"""
        response = requests.get(url)
        soup = BeautifulSoup(response.content, 'html.parser')
        
        faqs = []
        questions = soup.select(question_selector)
        answers = soup.select(answer_selector)
        
        for q, a in zip(questions, answers):
            faqs.append({
                "question": q.get_text().strip(),
                "answer": a.get_text().strip(),
                "source": url,
                "category": "general"
            })
        
        return faqs
    
    @staticmethod
    def chunk_text(text: str, chunk_size: int = 500, 
                   overlap: int = 50) -> List[str]:
        """Split text into overlapping chunks"""
        words = text.split()
        chunks = []
        
        for i in range(0, len(words), chunk_size - overlap):
            chunk = ' '.join(words[i:i + chunk_size])
            chunks.append(chunk)
        
        return chunks