# setup_project.py
# Run this script to automatically set up your GovCon RAG Chatbot project

import os
import json
import subprocess
import sys

def create_directory_structure():
    """Create project directories"""
    print("📁 Creating directory structure...")
    
    directories = [
        'data',
        'data/raw_documents',
        'src',
        'tests',
        'chroma_db'
    ]
    
    for directory in directories:
        os.makedirs(directory, exist_ok=True)
        print(f"  ✓ Created {directory}/")

def create_init_files():
    """Create __init__.py files"""
    print("\n📝 Creating __init__.py files...")
    
    init_files = ['src/__init__.py', 'tests/__init__.py']
    for file_path in init_files:
        with open(file_path, 'w') as f:
            f.write('# Auto-generated init file\n')
        print(f"  ✓ Created {file_path}")

def create_sample_faq_data():
    """Create sample FAQ data file"""
    print("\n📚 Creating sample FAQ data...")
    
    sample_faqs = [
        {
            "question": "What is SAM.gov and why do I need to register?",
            "answer": "SAM.gov (System for Award Management) is the official U.S. government system that consolidates federal procurement systems. Registration is mandatory for any business wanting to bid on federal contracts. It's free and must be renewed annually.",
            "category": "registration",
            "source": "sam.gov",
            "keywords": ["SAM.gov", "registration", "federal contracts"]
        },
        {
            "question": "What certifications are important for government contracting?",
            "answer": "Key certifications include ISO 9001 (quality management), ISO 27001 (information security), CMMI (process improvement), and CMMC (cybersecurity for DoD). The specific certifications needed depend on your industry and target contracts.",
            "category": "certifications",
            "source": "internal",
            "keywords": ["certifications", "ISO", "CMMI", "CMMC"]
        },
        {
            "question": "What are set-asides in government contracting?",
            "answer": "Set-asides are contracts reserved for specific types of small businesses including: Small Business, HUBZone, WOSB/EDWOSB (women-owned), VOSB/SDVOSB (veteran-owned), 8(a) Program, and Tribal/ANC businesses. Each has specific eligibility requirements.",
            "category": "set-asides",
            "source": "sba.gov",
            "keywords": ["set-asides", "small business", "HUBZone", "8(a)"]
        },
        {
            "question": "How do I create a capability statement?",
            "answer": "A capability statement is a one-page marketing document showcasing your qualifications. Include: company overview, core competencies, past performance, differentiators, UEI, CAGE code, NAICS codes, certifications, and contact information.",
            "category": "marketing",
            "source": "internal",
            "keywords": ["capability statement", "marketing", "NAICS"]
        },
        {
            "question": "Where can I find government contracting opportunities?",
            "answer": "Primary sources: SAM.gov Contract Opportunities (free), agency forecast schedules, GSA eBuy, and market intelligence platforms like Federal Compass, HigherGov, GovWin, and BGOV. The DSBS database also helps agencies find small businesses.",
            "category": "opportunities",
            "source": "multiple",
            "keywords": ["opportunities", "SAM.gov", "contracts", "solicitations"]
        },
        {
            "question": "What is the difference between a prime contractor and subcontractor?",
            "answer": "A prime contractor holds the direct contract with the government and has overall responsibility. A subcontractor works under the prime on specific portions. Many businesses start as subcontractors to gain experience before pursuing prime contracts.",
            "category": "contracting-basics",
            "source": "internal",
            "keywords": ["prime contractor", "subcontractor", "teaming"]
        },
        {
            "question": "What are NAICS codes?",
            "answer": "NAICS (North American Industry Classification System) codes classify business activities. They determine which contracts you can bid on and your small business size standards. You can have multiple codes, but your primary code defines your small business status.",
            "category": "registration",
            "source": "census.gov",
            "keywords": ["NAICS", "codes", "classification", "size standards"]
        },
        {
            "question": "How important is past performance?",
            "answer": "Past performance is critically important, often weighted at 30-40% in evaluations. If you lack government past performance, leverage commercial work, pursue smaller contracts, or partner with experienced firms through teaming agreements.",
            "category": "past-performance",
            "source": "internal",
            "keywords": ["past performance", "evaluation", "experience"]
        },
        {
            "question": "What is DCAA compliance?",
            "answer": "DCAA (Defense Contract Audit Agency) compliance means maintaining accounting systems that meet federal standards. Requirements include proper timekeeping, job costing, indirect cost allocation, and FAR compliance. Required for cost-reimbursable contracts.",
            "category": "compliance",
            "source": "dcaa.mil",
            "keywords": ["DCAA", "compliance", "accounting", "FAR"]
        },
        {
            "question": "What CRM should I use for government contracting?",
            "answer": "Popular options: Salesforce (most robust), HubSpot (good for small businesses), Deltek CRM (GovCon-specific), and Unanet. Essential features include opportunity pipeline tracking, relationship management, capture management, and reporting.",
            "category": "tools",
            "source": "internal",
            "keywords": ["CRM", "tools", "Salesforce", "pipeline"]
        }
    ]
    
    with open('data/faqs_data.json', 'w') as f:
        json.dump(sample_faqs, f, indent=2)
    
    print(f"  ✓ Created data/faqs_data.json with {len(sample_faqs)} sample FAQs")

def create_env_template():
    """Create .env template file"""
    print("\n🔧 Creating .env template...")
    
    env_content = """# OpenAI API Configuration
OPENAI_API_KEY=your_openai_api_key_here

# Database Configuration
CHROMA_DB_PATH=./chroma_db

# Flask Configuration
FLASK_ENV=development
FLASK_DEBUG=True

# Application Settings
MAX_CONTEXT_DOCS=3
EMBEDDING_MODEL=text-embedding-3-small
CHAT_MODEL=gpt-4o-mini
"""
    
    with open('.env.template', 'w') as f:
        f.write(env_content)
    
    print("  ✓ Created .env.template")
    print("  ⚠ Remember to copy this to .env and add your actual API key!")

def create_gitignore():
    """Create .gitignore file"""
    print("\n🚫 Creating .gitignore...")
    
    gitignore_content = """# Environment
.env
venv/
env/
ENV/
*.pyc
__pycache__/
*.pyo
*.pyd

# Database
chroma_db/
*.db
*.sqlite

# IDE
.vscode/
.idea/
*.swp
*.swo
*~

# Logs
*.log
logs/

# OS
.DS_Store
Thumbs.db

# Distribution
dist/
build/
*.egg-info/

# Testing
.coverage
htmlcov/
.pytest_cache/

# Data
data/raw_documents/*
!data/raw_documents/.gitkeep
"""
    
    with open('.gitignore', 'w') as f:
        f.write(gitignore_content)
    
    print("  ✓ Created .gitignore")

def create_requirements():
    """Create requirements.txt"""
    print("\n📦 Creating requirements.txt...")
    
    requirements = """openai==1.54.3
chromadb==0.5.23
python-dotenv==1.0.0
flask==3.0.0
flask-cors==4.0.0
gunicorn==21.2.0
streamlit==1.39.0
beautifulsoup4==4.12.2
requests==2.31.0
PyPDF2==3.0.1
langchain==0.3.7
numpy==1.26.2
"""
    
    with open('requirements.txt', 'w') as f:
        f.write(requirements)
    
    print("  ✓ Created requirements.txt")

def create_readme():
    """Create README.md"""
    print("\n📖 Creating README.md...")
    
    readme_content = """# GovCon FAQ RAG Chatbot

An intelligent chatbot using RAG (Retrieval-Augmented Generation) to answer government contracting questions for small businesses.

## Quick Start

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure environment:**
   ```bash
   cp .env.template .env
   # Edit .env and add your OpenAI API key
   ```

3. **Run the application:**
   ```bash
   # Flask web interface
   python app.py
   
   # OR Streamlit interface
   streamlit run streamlit_app.py
   ```

4. **Access the chatbot:**
   - Flask: http://localhost:5000
   - Streamlit: http://localhost:8501

## Features

- 🤖 AI-powered responses using OpenAI GPT-4
- 📚 Vector database (ChromaDB) for semantic search
- 💬 Conversation history support
- 🌐 Web interface options (Flask & Streamlit)
- 📊 Database statistics and monitoring

## Project Structure

```
govcon-rag-chatbot/
├── data/
│   └── faqs_data.json          # FAQ database
├── src/
│   ├── rag_chatbot.py          # Main RAG implementation
│   ├── data_processor.py       # Data utilities
│   └── config.py               # Configuration
├── app.py                      # Flask application
├── streamlit_app.py            # Streamlit interface
└── requirements.txt
```

## Adding Your Own FAQs

Edit `data/faqs_data.json`:

```json
[
  {
    "question": "Your question?",
    "answer": "Your detailed answer",
    "category": "category_name",
    "source": "source_url",
    "keywords": ["keyword1", "keyword2"]
  }
]
```

## Documentation

See the full documentation in the project files for:
- Advanced configuration
- API endpoints
- Deployment options
- Testing
- Troubleshooting

## Cost Estimation

- OpenAI API: ~$5-15/month for 1000 queries
- Hosting: Free (local) or $5-20/month (cloud)

## Support

For issues and questions, open an issue on GitHub.

## License

MIT License
"""
    
    with open('README.md', 'w') as f:
        f.write(readme_content)
    
    print("  ✓ Created README.md")

def install_dependencies():
    """Ask user if they want to install dependencies"""
    print("\n📦 Would you like to install Python dependencies now?")
    response = input("Install dependencies? (y/n): ").lower().strip()
    
    if response == 'y':
        print("\n📥 Installing dependencies...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
            print("  ✓ Dependencies installed successfully!")
        except subprocess.CalledProcessError:
            print("  ❌ Error installing dependencies. You can install them manually later.")
    else:
        print("  ⏭ Skipped. Install later with: pip install -r requirements.txt")

def create_quick_test():
    """Create a quick test script"""
    print("\n🧪 Creating quick test script...")
    
    test_script = """#!/usr/bin/env python3
# quick_test.py - Quick test of the chatbot functionality

import os
from dotenv import load_dotenv

# Load environment
load_dotenv()

# Check if API key is set
api_key = os.getenv('OPENAI_API_KEY')
if not api_key or api_key == 'your_openai_api_key_here':
    print("❌ ERROR: Please set your OPENAI_API_KEY in .env file")
    print("Copy .env.template to .env and add your API key")
    exit(1)

print("✓ API key found")

# Test imports
print("\\nTesting imports...")
try:
    from src.rag_chatbot import GovConRAGChatbot
    print("  ✓ rag_chatbot imported")
except ImportError as e:
    print(f"  ❌ Import error: {e}")
    exit(1)

# Initialize chatbot
print("\\nInitializing chatbot...")
try:
    chatbot = GovConRAGChatbot()
    print("  ✓ Chatbot initialized")
except Exception as e:
    print(f"  ❌ Initialization error: {e}")
    exit(1)

# Load FAQs
print("\\nLoading FAQ data...")
try:
    count = chatbot.load_faqs_from_json('data/faqs_data.json')
    print(f"  ✓ Loaded {count} FAQs")
except Exception as e:
    print(f"  ❌ Error loading FAQs: {e}")
    exit(1)

# Test query
print("\\nTesting chatbot with sample query...")
try:
    response = chatbot.chat("What is SAM.gov?")
    print(f"  ✓ Query successful!")
    print(f"\\nResponse:\\n{response}")
except Exception as e:
    print(f"  ❌ Query error: {e}")
    exit(1)

print("\\n✅ All tests passed! Your chatbot is ready to use.")
print("\\nNext steps:")
print("  • Run Flask app: python app.py")
print("  • Or run Streamlit: streamlit run streamlit_app.py")
"""
    
    with open('quick_test.py', 'w') as f:
        f.write(test_script)
    
    # Make it executable on Unix-like systems
    try:
        os.chmod('quick_test.py', 0o755)
    except:
        pass
    
    print("  ✓ Created quick_test.py")

def print_next_steps():
    """Print next steps for the user"""
    print("\n" + "="*60)
    print("🎉 Project setup complete!")
    print("="*60)
    
    print("\n📋 NEXT STEPS:\n")
    
    print("1. Set up your environment:")
    print("   cp .env.template .env")
    print("   # Edit .env and add your OpenAI API key\n")
    
    print("2. Install dependencies (if you haven't already):")
    print("   pip install -r requirements.txt\n")
    
    print("3. Test the installation:")
    print("   python quick_test.py\n")
    
    print("4. Run the application:")
    print("   # Option A: Flask web interface")
    print("   python app.py")
    print("   # Then visit: http://localhost:5000\n")
    
    print("   # Option B: Streamlit interface")
    print("   streamlit run streamlit_app.py")
    print("   # Then visit: http://localhost:8501\n")
    
    print("5. Customize your FAQ data:")
    print("   Edit data/faqs_data.json with your own content\n")
    
    print("📚 Additional Resources:")
    print("   • README.md - Full documentation")
    print("   • src/rag_chatbot.py - Main implementation")
    print("   • tests/test_chatbot.py - Unit tests\n")
    
    print("💡 Tips:")
    print("   • Start with the demo to test functionality")
    print("   • Add your FAQs gradually to the database")
    print("   • Monitor OpenAI API usage in your dashboard")
    print("   • Use the quick_test.py to verify everything works\n")
    
    print("❓ Need Help?")
    print("   • Check README.md for detailed instructions")
    print("   • Review the sample FAQ data format")
    print("   • Test with quick_test.py for diagnostics\n")

def main():
    """Main setup function"""
    print("="*60)
    print("🚀 GovCon RAG Chatbot - Project Setup")
    print("="*60)
    print("\nThis script will create the complete project structure.\n")
    
    try:
        create_directory_structure()
        create_init_files()
        create_sample_faq_data()
        create_env_template()
        create_gitignore()
        create_requirements()
        create_readme()
        create_quick_test()
        install_dependencies()
        print_next_steps()
        
    except Exception as e:
        print(f"\n❌ Error during setup: {e}")
        print("Please check the error and try again.")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())