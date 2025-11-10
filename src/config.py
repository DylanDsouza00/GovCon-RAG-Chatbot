#config.py
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')
    CHROMA_DB_PATH = os.getenv('CHROMA_DB_PATH', './chroma_db')
    EMBEDDING_MODEL = 'text-embedding-3-small'
    CHAT_MODEL = 'gpt-4o-mini'
    MAX_CONTEXT_DOCS = 3
    TEMPERATURE = 0.7
    MAX_TOKENS = 600
    
    # MySQL configuration (use MySQL Workbench creds)
    MYSQL_HOST = os.getenv('MYSQL_HOST', 'localhost')
    MYSQL_PORT = int(os.getenv('MYSQL_PORT', '3306'))
    MYSQL_USER = os.getenv('MYSQL_USER', 'root')
    MYSQL_PASSWORD = os.getenv('MYSQL_PASSWORD', '')
    MYSQL_DB = os.getenv('MYSQL_DB', 'govconragchatbot')
    ADMIN_EMAILS = [email.strip().lower() for email in os.getenv('ADMIN_EMAILS', '').split(',') if email.strip()]
    SAM_API_KEY = os.getenv('SAM_API_KEY')