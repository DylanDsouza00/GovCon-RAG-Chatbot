# GovCon RAG Chatbot - Setup Guide

A comprehensive step-by-step guide to set up and run the Government Contracting RAG (Retrieval-Augmented Generation) Chatbot.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Step 1: Clone/Download the Project](#step-1-clonedownload-the-project)
3. [Step 2: Set Up Python Virtual Environment](#step-2-set-up-python-virtual-environment)
4. [Step 3: Install Dependencies](#step-3-install-dependencies)
5. [Step 4: Set Up MySQL Database](#step-4-set-up-mysql-database)
6. [Step 5: Configure Environment Variables](#step-5-configure-environment-variables)
7. [Step 6: Initialize the Application](#step-6-initialize-the-application)
8. [Step 7: Run the Application](#step-7-run-the-application)
9. [Troubleshooting](#troubleshooting)
10. [Project Structure](#project-structure)

---

## Prerequisites

Before you begin, ensure you have the following installed on your system:

- **Python 3.8 or higher** (Python 3.12 recommended)
  - Check your version: `python --version` or `python3 --version`
- **MySQL Server** (5.7 or higher, or MySQL 8.0+)
  - Download from: https://dev.mysql.com/downloads/mysql/
  - Or use MySQL Workbench which includes MySQL Server
- **pip** (Python package manager - usually comes with Python)
- **Git** (optional, if cloning from repository)

### Required API Keys

You'll need the following API keys:

1. **OpenAI API Key** (Required)
   - Sign up at: https://platform.openai.com/
   - Get your API key from: https://platform.openai.com/api-keys

2. **SAM.gov API Key** (Optional - for opportunity search feature)
   - Register at: https://api.sam.gov/
   - Get your API key from your SAM.gov account

---

## Step 1: Clone/Download the Project

Open your preferred code editor, access the terminal, and run the commands below. If you have the project files already, skip to Step 2.

If cloning from a repository:
```bash
git clone https://github.com/UMDMSISCapstone/F2025-502-Twenty39LLC.git
cd F2025-502-Twenty39LLC
```

---

## Step 2: Set Up Python Virtual Environment

It's recommended to use a virtual environment to isolate project dependencies.

### On Windows (PowerShell):
```powershell
# Create virtual environment
python -m venv venv

# Activate virtual environment
.\venv\Scripts\Activate.ps1
```

If you get an execution policy error, run:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### On macOS/Linux:
```bash
# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate
```

**Note:** Your terminal prompt should show `(venv)` when the virtual environment is active.

---

## Step 3: Install Dependencies

With your virtual environment activated, install all required packages:

```bash
pip install -r requirements.txt
```

---

## Step 4: Set Up MySQL Database

### 4.1 Install and Start MySQL

1. **Install MySQL Server** if not already installed
   - Download from: https://dev.mysql.com/downloads/mysql/
   - Or install MySQL Workbench (includes MySQL Server)

2. **Start MySQL Service**
   - Windows: Check Services app, ensure "MySQL" service is running
   - macOS: `brew services start mysql` (if using Homebrew)
   - Linux: `sudo systemctl start mysql`

### 4.2 Create the Database

1. **Open MySQL Command Line or MySQL Workbench**

2. **Connect to MySQL** (use your root password or MySQL credentials)

3. **Create the database:**
   ```sql
   CREATE DATABASE govconragchatbot;
   ```

4. **Verify the database was created:**
   ```sql
   SHOW DATABASES;
   ```

**Note:** The application will automatically create all required tables when it first runs. You only need to create the database itself.

---

## Step 5: Configure Environment Variables

### 5.1 Create `.env` File

Create a `.env` file in the project root directory (same level as `app.py`).

**On Windows (PowerShell):**
```powershell
New-Item -Path .env -ItemType File
```

**On macOS/Linux:**
```bash
touch .env
```

### 5.2 Add Configuration to `.env`

Open the `.env` file in a text editor and add the following. The API keys are not currently exposed on the Github environment.Please reach out to the team for the required keys

```env
# OpenAI API Configuration (REQUIRED)
OPENAI_API_KEY=your_openai_api_key_here

# Database Configuration
CHROMA_DB_PATH=./chroma_db

# MySQL Configuration
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_mysql_password_here
MYSQL_DB=govconragchatbot

# Flask Configuration
FLASK_ENV=development
FLASK_DEBUG=True

# Application Settings
MAX_CONTEXT_DOCS=3
EMBEDDING_MODEL=text-embedding-3-small
CHAT_MODEL=gpt-4o-mini

# Admin Configuration (Optional)
# Add comma-separated list of admin email addresses
ADMIN_EMAILS=admin@example.com,another@example.com

# SAM.gov API Key (Optional - for opportunity search)
SAM_API_KEY=your_sam_api_key_here
```

### 5.3 Replace Placeholder Values

**Important:** Replace the following values with your actual credentials:

1. **`OPENAI_API_KEY`**: Your OpenAI API key (required)
2. **`MYSQL_PASSWORD`**: Your MySQL root password (or the password for the user specified in `MYSQL_USER`)
3. **`MYSQL_USER`**: Your MySQL username (default is `root`)
4. **`ADMIN_EMAILS`**: Comma-separated list of admin emails
5. **`SAM_API_KEY`**: Your SAM.gov API key

---

## Step 6: Initialize the Application

### 6.1 Verify Data Files Exist

Ensure these files exist in the `data/` directory:
- `faqs_data.json` - FAQ database
- `assessment_questions.json` - Assessment questions

These should already be present in the project.

### 6.2 Test Database Connection (Optional)

You can test your MySQL connection by running a simple Python script:

```python
import mysql.connector
from dotenv import load_dotenv
import os

load_dotenv()

try:
    conn = mysql.connector.connect(
        host=os.getenv('MYSQL_HOST', 'localhost'),
        port=int(os.getenv('MYSQL_PORT', '3306')),
        user=os.getenv('MYSQL_USER', 'root'),
        password=os.getenv('MYSQL_PASSWORD', ''),
        database=os.getenv('MYSQL_DB', 'govconragchatbot')
    )
    print("Database connection successful!")
    conn.close()
except Exception as e:
    print(f"Database connection failed: {e}")
```

Save this as `test_db.py` and run: `python test_db.py`

---

## Step 7: Run the Application

### 7.1 Start the Flask Application

With your virtual environment activated, run:

```bash
python app.py
```

**Expected output:**
```
✓ FAQs loaded successfully
✓ Assessment questions loaded successfully
 * Running on http://127.0.0.1:5000
 * Debug mode: on
```

### 7.2 Access the Application

Open your web browser and navigate to:

```
http://localhost:5000
```

or

```
http://127.0.0.1:5000
```

### 7.3 First-Time Setup

On first run, the application will:
1. Automatically create all required database tables
2. Load FAQ data into ChromaDB vector database
3. Initialize the chatbot

**Note:** The first run may take a few moments as it processes and embeds the FAQ data.

---

## Troubleshooting

### Issue: "ModuleNotFoundError" or Import Errors

**Solution:**
- Ensure your virtual environment is activated
- Reinstall dependencies: `pip install -r requirements.txt`
- Check that you're using the correct Python interpreter

### Issue: MySQL Connection Error

**Common causes:**
1. MySQL service not running
   - Windows: Check Services app
   - macOS/Linux: `sudo systemctl status mysql`
2. Incorrect credentials in `.env`
   - Verify `MYSQL_USER` and `MYSQL_PASSWORD`
3. Database doesn't exist
   - Create it: `CREATE DATABASE govconragchatbot;`
4. Wrong port number
   - Default is `3306`, verify in `.env`

**Solution:**
- Verify MySQL is running
- Double-check `.env` file credentials
- Test connection with the test script from Step 6.2

### Issue: "OPENAI_API_KEY not found"

**Solution:**
- Ensure `.env` file exists in project root
- Verify `OPENAI_API_KEY` is set in `.env`
- Check for typos in variable name
- Restart the application after changing `.env`

### Issue: ChromaDB Errors

**Solution:**
- Ensure `chroma_db/` directory exists (created automatically)
- Check write permissions in project directory
- Delete `chroma_db/` folder and restart (will rebuild)

### Issue: Database Tables Not Created

**Solution:**
- Ensure MySQL database exists
- Check MySQL connection credentials
- Look for error messages in console output
- Tables are created automatically on first run

### Issue: FAQs Not Loading

**Solution:**
- Verify `data/faqs_data.json` exists
- Check file permissions
- Look for JSON syntax errors in the file
- Check console for specific error messages

---

## Project Structure

```
govcon-rag-chatbot/
├── app.py                      # Main Flask application
├── requirements.txt            # Python dependencies
├── .env                       # Environment variables (create this)
├── README.md                  # This file
├── setup.py                   # Setup automation script
│
├── src/                       # Source code
│   ├── __init__.py
│   ├── config.py              # Configuration management
│   ├── rag_chatbot.py         # Main RAG chatbot logic
│   ├── data_processor.py     # Data processing utilities
│   ├── mysql_helper.py        # MySQL database helper
│   ├── pdf_generator.py       # PDF report generation
│   └── sam_client.py          # SAM.gov API client
│
├── data/                      # Data files
│   ├── faqs_data.json         # FAQ database
│   ├── assessment_questions.json  # Assessment questions
│   └── raw_documents/         # Raw document storage
│
├── chroma_db/                 # ChromaDB vector database (auto-created)
├── tests/                     # Test files
└── venv/                      # Virtual environment (create this)
```

---

## Additional Features

### Admin Dashboard

If you configured `ADMIN_EMAILS` in `.env`, admin users can access:
- Dashboard: `http://localhost:5000/admin/dashboard`
- Admin Chat: `http://localhost:5000/admin/chat`

### API Endpoints

The application provides several API endpoints:
- `POST /api/register` - User registration
- `POST /api/login` - User login
- `POST /api/chat` - Chat with the bot
- `POST /api/assessment` - Submit assessment answers
- `GET /api/opportunities` - Get SAM.gov opportunities
- `GET /api/summary/pdf` - Download assessment summary PDF

---

## Next Steps

1. **Customize FAQs**: Edit `data/faqs_data.json` to add your own questions and answers
2. **Add Documents**: Place PDF documents in `data/raw_documents/` for processing
3. **Configure Admin**: Add admin emails to `.env` for dashboard access
4. **Deploy**: Consider deploying to a cloud service for production use

---

## Support

For issues or questions:
1. Check the [Troubleshooting](#troubleshooting) section
2. Review error messages in the console
3. Verify all configuration steps were completed
4. Check that all prerequisites are installed

---

## License

This project is part of the BUDT748 Assignments coursework.

---
