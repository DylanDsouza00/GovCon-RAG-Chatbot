from flask import Flask, request, jsonify, render_template_string, session, make_response
from flask_cors import CORS
from src.rag_chatbot import GovConRAGChatbot
from src.config import Config
from src.mysql_helper import MySQLHelper
import json
import secrets

app = Flask(__name__)
app.secret_key = secrets.token_hex(16)  # For session management
CORS(app)

# Initialize chatbot
chatbot = GovConRAGChatbot(api_key=Config.OPENAI_API_KEY)

# Initialize MySQL helper
mysql_helper = MySQLHelper()

# Load FAQs on startup
try:
    chatbot.load_faqs_from_json('data/faqs_data.json')
    print("✓ FAQs loaded successfully")
except Exception as e:
    print(f"⚠ Warning: Could not load FAQs: {e}")

# Load assessment questions
try:
    with open('data/assessment_questions.json', 'r', encoding='utf-8') as f:
        ASSESSMENT_QUESTIONS = json.load(f)
    print("✓ Assessment questions loaded successfully")
except Exception as e:
    print(f"⚠ Warning: Could not load assessment questions: {e}")
    ASSESSMENT_QUESTIONS = []

HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>GovCon FAQ Chatbot</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-gray-100">
    <!-- Auth Container -->
    <div class="min-h-screen flex items-center justify-center p-4" id="authContainer">
        <div class="w-full max-w-4xl bg-white shadow-lg rounded-xl overflow-hidden flex flex-col md:flex-row">
            <!-- Left: Branding -->
            <div class="hidden md:flex flex-col justify-center bg-indigo-600 text-white w-1/2 p-8 space-y-4">
                <h1 class="text-3xl font-bold">Twenty39 FAQ Assistant</h1>
                <p class="opacity-90 leading-relaxed">
                    Your personalized AI-powered guide to government contracting success.
                </p>
                <div class="flex gap-2">
                    <button id="showLogin" class="bg-white text-indigo-600 px-4 py-2 rounded-lg font-semibold hover:bg-gray-200 transition">Login</button>
                    <button id="showRegister" class="border border-white px-4 py-2 rounded-lg hover:bg-white hover:text-indigo-600 font-semibold transition">Register</button>
                </div>
            </div>

            <!-- Right: Auth Panel -->
            <div class="flex-1 p-8">
                <div id="loginForm" class="space-y-4">
                    <h2 class="text-2xl font-semibold text-gray-800">Welcome back</h2>
                    <p class="text-sm text-gray-500">Sign in to continue</p>

                    <input id="loginEmail" type="email" placeholder="Email" class="w-full border px-3 py-2 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:outline-none">
                    <input id="loginPassword" type="password" placeholder="Password" class="w-full border px-3 py-2 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:outline-none">
                    <button onclick="handleLogin()" class="w-full bg-indigo-600 text-white py-2 rounded-lg hover:bg-indigo-700 transition">Login</button>

                    <p class="text-sm text-gray-500 text-center">
                        Don't have an account? 
                        <a href="#" onclick="toggleForms()" class="text-indigo-600 font-semibold hover:underline">Register</a>
                    </p>
                </div>

                <div id="registerForm" class="hidden space-y-4">
                    <h2 class="text-2xl font-semibold text-gray-800">Create account</h2>
                    <p class="text-sm text-gray-500">Join GovCon Assistant today</p>

                    <div class="grid grid-cols-2 gap-3">
                        <input id="regFirst" type="text" placeholder="First name" class="border px-3 py-2 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:outline-none">
                        <input id="regLast" type="text" placeholder="Last name" class="border px-3 py-2 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:outline-none">
                    </div>
                    <input id="regEmail" type="email" placeholder="Email" class="w-full border px-3 py-2 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:outline-none">
                    <input id="regPassword" type="password" placeholder="Password" class="w-full border px-3 py-2 rounded-lg focus:ring-2 focus:ring-indigo-500 focus:outline-none">
                    <button onclick="handleRegister()" class="w-full bg-gray-800 text-white py-2 rounded-lg hover:bg-gray-900 transition">Register</button>

                    <p class="text-sm text-gray-500 text-center">
                        Already have an account? 
                        <a href="#" onclick="toggleForms()" class="text-indigo-600 font-semibold hover:underline">Login</a>
                    </p>
                </div>

                <div id="authMsg" class="mt-3 text-sm text-center"></div>
            </div>
        </div>
    </div>

    <!-- Chat Container -->
    <div class="hidden container mx-auto max-w-4xl p-4 h-screen flex flex-col" id="chatContainer">
        <div class="bg-white rounded-lg shadow-lg flex-1 flex flex-col overflow-hidden">
            <div class="bg-indigo-600 text-white p-4">
                <div class="flex items-center justify-between">
                    <div>
                        <h1 class="text-2xl font-bold">Twenty39 FAQ Assistant</h1>
                        <p class="text-sm opacity-90">Your personalized guide to government contracting</p>
                    </div>
                    <div class="flex items-center gap-3">
                        <span id="userLabel" class="text-sm"></span>
                        <button onclick="logout()" class="bg-indigo-800 hover:bg-indigo-900 px-3 py-1 rounded">Logout</button>
                    </div>
                </div>
                <div id="progressBar" class="mt-2 bg-indigo-800 rounded-full h-2 hidden">
                    <div id="progress" class="bg-white h-2 rounded-full transition-all duration-300" style="width: 0%"></div>
                </div>
            </div>
            
            <div id="messages" class="flex-1 overflow-y-auto p-4 space-y-3"></div>
            
            <div class="border-t p-4 bg-gray-50">
                <div id="inputArea" class="flex gap-2">
                    <input 
                        type="text" 
                        id="userInput" 
                        placeholder="Type your answer..."
                        class="flex-1 px-4 py-3 border rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                    <button 
                        onclick="send()" 
                        class="bg-indigo-600 text-white px-8 py-3 rounded-lg hover:bg-indigo-700 font-semibold"
                    >
                        Send
                    </button>
                </div>
                <div id="buttonArea" class="hidden space-y-2 mt-2"></div>
                <button 
                    onclick="skipAssessment()" 
                    id="skipBtn"
                    class="mt-2 text-sm text-gray-600 hover:text-gray-800"
                >
                    Skip assessment and go to FAQ
                </button>
                <button 
                    onclick="clearChat()" 
                    id="clearBtn"
                    class="mt-2 text-sm text-gray-600 hover:text-gray-800 hidden"
                >
                    Clear conversation
                </button>
            </div>
        </div>
    </div>

    <script>
        // Auth form toggle
        function toggleForms() {
            const loginForm = document.getElementById('loginForm');
            const registerForm = document.getElementById('registerForm');
            const showLogin = document.getElementById('showLogin');
            const showRegister = document.getElementById('showRegister');
            
            if (loginForm.classList.contains('hidden')) {
                // Show login, hide register
                loginForm.classList.remove('hidden');
                registerForm.classList.add('hidden');
                showLogin.className = 'bg-white text-indigo-600 px-4 py-2 rounded-lg font-semibold hover:bg-gray-200 transition';
                showRegister.className = 'border border-white px-4 py-2 rounded-lg hover:bg-white hover:text-indigo-600 font-semibold transition';
            } else {
                // Show register, hide login
                registerForm.classList.remove('hidden');
                loginForm.classList.add('hidden');
                showRegister.className = 'bg-white text-indigo-600 px-4 py-2 rounded-lg font-semibold hover:bg-gray-200 transition';
                showLogin.className = 'border border-white px-4 py-2 rounded-lg hover:bg-white hover:text-indigo-600 font-semibold transition';
            }
        }

        const showLogin = document.getElementById('showLogin');
        const showRegister = document.getElementById('showRegister');
        
        if (showLogin && showRegister) {
            showLogin.addEventListener('click', () => {
                document.getElementById('loginForm').classList.remove('hidden');
                document.getElementById('registerForm').classList.add('hidden');
                // Update button styles
                showLogin.className = 'bg-white text-indigo-600 px-4 py-2 rounded-lg font-semibold hover:bg-gray-200 transition';
                showRegister.className = 'border border-white px-4 py-2 rounded-lg hover:bg-white hover:text-indigo-600 font-semibold transition';
            });
            showRegister.addEventListener('click', () => {
                document.getElementById('registerForm').classList.remove('hidden');
                document.getElementById('loginForm').classList.add('hidden');
                // Update button styles
                showRegister.className = 'bg-white text-indigo-600 px-4 py-2 rounded-lg font-semibold hover:bg-gray-200 transition';
                showLogin.className = 'border border-white px-4 py-2 rounded-lg hover:bg-white hover:text-indigo-600 font-semibold transition';
            });
        }

        function showAuthMessage(msg, isError = false) {
            const authMsg = document.getElementById('authMsg');
            authMsg.textContent = msg;
            authMsg.className = `mt-3 text-sm text-center ${isError ? 'text-red-600' : 'text-green-600'}`;
        }

        async function handleLogin() {
            const email = document.getElementById('loginEmail').value.trim();
            const password = document.getElementById('loginPassword').value;
            
            if (!email || !password) {
                showAuthMessage('Please fill in all fields', true);
                return;
            }
            
            try {
                const response = await fetch('/api/login', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ email, password })
                });
                
                const data = await response.json();
                
                if (data.success) {
                    showAuthMessage('Login successful!');
                    setTimeout(() => {
                        document.getElementById('authContainer').classList.add('hidden');
                        document.getElementById('chatContainer').classList.remove('hidden');
                        document.getElementById('userLabel').textContent = data.user.first_name || email;
                        startAssessment();
                    }, 500);
                } else {
                    showAuthMessage(data.message || 'Login failed', true);
                }
            } catch (error) {
                showAuthMessage('Connection error. Please try again.', true);
                console.error('Login error:', error);
            }
        }

        async function handleRegister() {
            const firstName = document.getElementById('regFirst').value.trim();
            const lastName = document.getElementById('regLast').value.trim();
            const email = document.getElementById('regEmail').value.trim();
            const password = document.getElementById('regPassword').value;
            
            if (!email || !password) {
                showAuthMessage('Email and password are required', true);
                return;
            }
            
            try {
                const response = await fetch('/api/register', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ 
                        email, 
                        password, 
                        first_name: firstName, 
                        last_name: lastName 
                    })
                });
                
                const data = await response.json();
                
                if (data.success) {
                    showAuthMessage('Registration successful! Please login with your credentials.');
                    // Switch to login form
                    setTimeout(() => {
                        document.getElementById('registerForm').classList.add('hidden');
                        document.getElementById('loginForm').classList.remove('hidden');
                        // Update button styles
                        document.getElementById('showLogin').className = 'bg-white text-indigo-600 px-4 py-2 rounded-lg font-semibold hover:bg-gray-200 transition';
                        document.getElementById('showRegister').className = 'border border-white px-4 py-2 rounded-lg hover:bg-white hover:text-indigo-600 font-semibold transition';
                        // Pre-fill email for convenience
                        document.getElementById('loginEmail').value = email;
                        document.getElementById('loginPassword').value = '';
                        document.getElementById('loginPassword').focus();
                    }, 1500);
                } else {
                    showAuthMessage(data.message || 'Registration failed', true);
                }
            } catch (error) {
                showAuthMessage('Connection error. Please try again.', true);
                console.error('Registration error:', error);
            }
        }

        async function logout() {
            try {
                await fetch('/api/logout', { method: 'POST' });
                location.reload();
            } catch (error) {
                console.error('Logout error:', error);
                location.reload();
            }
        }

        // Chat functionality
        const messagesDiv = document.getElementById('messages');
        const input = document.getElementById('userInput');
        const inputArea = document.getElementById('inputArea');
        const buttonArea = document.getElementById('buttonArea');
        const progressBar = document.getElementById('progressBar');
        const progress = document.getElementById('progress');
        const skipBtn = document.getElementById('skipBtn');
        const clearBtn = document.getElementById('clearBtn');
        
        let assessmentMode = true;
        let currentQuestion = 0;
        let totalQuestions = 0;

        function addMsg(content, isUser) {
            const div = document.createElement('div');
            div.className = `flex ${isUser ? 'justify-end' : 'justify-start'}`;
            div.innerHTML = `
                <div class="${isUser ? 'bg-indigo-600 text-white' : 'bg-gray-200 text-gray-800'} 
                            px-4 py-2 rounded-lg max-w-xl shadow-sm">
                    ${content.replace(/\\n/g, '<br>')}
                </div>
            `;
            messagesDiv.appendChild(div);
            messagesDiv.scrollTop = messagesDiv.scrollHeight;
        }

        function updateProgress() {
            const percent = (currentQuestion / totalQuestions) * 100;
            progress.style.width = percent + '%';
        }

        function showOptions(options, questionId) {
            buttonArea.innerHTML = '';
            buttonArea.classList.remove('hidden');
            inputArea.classList.add('hidden');
            
            options.forEach(option => {
                const btn = document.createElement('button');
                btn.textContent = option;
                btn.className = 'w-full bg-white border-2 border-gray-300 hover:border-indigo-600 hover:bg-indigo-50 px-4 py-3 rounded-lg text-left transition';
                btn.onclick = () => selectOption(option, questionId);
                buttonArea.appendChild(btn);
            });
        }

        async function selectOption(option, questionId) {
            addMsg(option, true);
            buttonArea.classList.add('hidden');
            await sendAssessment(questionId, option);
        }

        async function send() {
            const msg = input.value.trim();
            if (!msg) return;

            addMsg(msg, true);
            input.value = '';

            if (assessmentMode) {
                await sendAssessment(null, msg);
            } else {
                await sendFAQ(msg);
            }
        }

        async function sendAssessment(questionId, answer) {
            try {
                const res = await fetch('/api/assessment', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({question_id: questionId, answer: answer})
                });
                const data = await res.json();
                
                if (data.next_question) {
                    currentQuestion = data.current_index + 1;
                    totalQuestions = data.total_questions;
                    progressBar.classList.remove('hidden');
                    updateProgress();
                    
                    addMsg(data.next_question.question, false);
                    
                    if (data.next_question.options && data.next_question.options.length > 0) {
                        showOptions(data.next_question.options, data.next_question.id);
                    } else {
                        buttonArea.classList.add('hidden');
                        inputArea.classList.remove('hidden');
                    }
                } else if (data.complete) {
                    assessmentMode = false;
                    progressBar.classList.add('hidden');
                    skipBtn.classList.add('hidden');
                    clearBtn.classList.remove('hidden');
                    addMsg(data.message, false);
                    buttonArea.classList.add('hidden');
                    inputArea.classList.remove('hidden');
                }
            } catch (err) {
                addMsg('Error: ' + err.message, false);
            }
        }

        async function sendFAQ(msg) {
            addMsg('Thinking...', false);

            try {
                const res = await fetch('/api/chat', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({message: msg})
                });
                const data = await res.json();
                messagesDiv.removeChild(messagesDiv.lastChild);
                addMsg(data.response, false);
            } catch (err) {
                messagesDiv.removeChild(messagesDiv.lastChild);
                addMsg('Error: ' + err.message, false);
            }
        }

        async function skipAssessment() {
            const res = await fetch('/api/skip-assessment', {method: 'POST'});
            const data = await res.json();
            assessmentMode = false;
            progressBar.classList.add('hidden');
            skipBtn.classList.add('hidden');
            clearBtn.classList.remove('hidden');
            addMsg(data.message, false);
            buttonArea.classList.add('hidden');
            inputArea.classList.remove('hidden');
        }

        async function clearChat() {
            await fetch('/api/clear', {method: 'POST'});
            messagesDiv.innerHTML = '';
            location.reload();
        }

        input.addEventListener('keypress', e => {
            if (e.key === 'Enter') send();
        });

        document.getElementById('loginPassword')?.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') handleLogin();
        });
        
        document.getElementById('regPassword')?.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') handleRegister();
        });

        // Start assessment
        async function startAssessment() {
            const res = await fetch('/api/start-assessment', {method: 'POST'});
            const data = await res.json();
            addMsg(data.message, false);
            
            if (data.assessment_completed) {
                assessmentMode = false;
                skipBtn.classList.add('hidden');
                clearBtn.classList.remove('hidden');
                inputArea.classList.remove('hidden');
                buttonArea.classList.add('hidden');
            } else if (data.first_question) {
                totalQuestions = data.total_questions;
                currentQuestion = 1;
                progressBar.classList.remove('hidden');
                updateProgress();
                addMsg(data.first_question.question, false);
                if (data.first_question.options && data.first_question.options.length > 0) {
                    showOptions(data.first_question.options, data.first_question.id);
                }
            }
        }
    </script>
</body>
</html>
"""

@app.route('/')
def home():
    html = render_template_string(HTML_TEMPLATE)
    resp = make_response(html)
    token = request.cookies.get('user_token')
    if not token:
        token = secrets.token_urlsafe(24)
        resp.set_cookie('user_token', token, max_age=60*60*24*365, httponly=True, samesite='Lax')
    return resp

# ===== Authentication endpoints =====
@app.route('/api/register', methods=['POST'])
def api_register():
    data = request.json or {}
    email = data.get('email')
    password = data.get('password')
    first_name = data.get('first_name')
    last_name = data.get('last_name')
    if not email or not password:
        return jsonify({"success": False, "message": "Email and password are required"}), 400
    try:
        user_id = mysql_helper.create_user(email, password, first_name, last_name)
        return jsonify({"success": True, "user_id": user_id})
    except ValueError as ve:
        return jsonify({"success": False, "message": str(ve)}), 400
    except Exception as e:
        print(f"Registration error: {e}")
        return jsonify({"success": False, "message": "Registration failed"}), 500

@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.json or {}
    email = data.get('email')
    password = data.get('password')
    if not email or not password:
        return jsonify({"success": False, "message": "Email and password are required"}), 400
    user = mysql_helper.authenticate_user(email, password)
    if not user:
        return jsonify({"success": False, "message": "Invalid credentials"}), 401
    session_token = mysql_helper.create_session(user['id'])
    resp = jsonify({"success": True, "user": user})
    resp.set_cookie('session_token', session_token, max_age=60*60*24, httponly=True, samesite='Lax')
    return resp

@app.route('/api/logout', methods=['POST'])
def api_logout():
    resp = jsonify({"success": True})
    resp.set_cookie('session_token', '', expires=0)
    return resp

@app.route('/api/start-assessment', methods=['POST'])
def start_assessment():
    token = request.cookies.get('user_token')
    if not token:
        token = secrets.token_urlsafe(24)
    
    mysql_helper.ensure_user_token(token)

    if mysql_helper.is_assessment_completed(token):
        resp = jsonify({
            'message': 'Welcome back! Your assessment is already complete. You can start asking questions.',
            'first_question': None,
            'assessment_completed': True
        })
        resp.set_cookie('user_token', token, max_age=60*60*24*365, httponly=True, samesite='Lax')
        return resp

    session['assessment_index'] = 0
    session['user_profile'] = {}
    
    if len(ASSESSMENT_QUESTIONS) > 0:
        resp = jsonify({
            'message': 'Welcome! To give you personalized advice, I\'d like to learn about your business first. This will take about 5 minutes.',
            'first_question': ASSESSMENT_QUESTIONS[0],
            'total_questions': len(ASSESSMENT_QUESTIONS),
            'assessment_completed': False
        })
        resp.set_cookie('user_token', token, max_age=60*60*24*365, httponly=True, samesite='Lax')
        return resp
    else:
        resp = jsonify({
            'message': 'Hi! How can I help you with government contracting?',
            'first_question': None,
            'assessment_completed': True
        })
        resp.set_cookie('user_token', token, max_age=60*60*24*365, httponly=True, samesite='Lax')
        return resp

@app.route('/api/assessment', methods=['POST'])
def handle_assessment():
    data = request.json
    question_id = data.get('question_id')
    answer = data.get('answer')
    
    if 'user_profile' not in session:
        session['user_profile'] = {}
    
    current_index = session.get('assessment_index', 0)
    
    if current_index < len(ASSESSMENT_QUESTIONS):
        current_q = ASSESSMENT_QUESTIONS[current_index]
        session['user_profile'][current_q['question']] = answer
        chatbot.update_user_profile(current_q['question'], answer)
        
        try:
            session_token = request.cookies.get('session_token')
            user = mysql_helper.validate_session(session_token) if session_token else None
            if user and current_q.get('id'):
                mysql_helper.save_answer(user['id'], current_q['id'], answer)
        except Exception as e:
            print(f"Error saving answer: {e}")
    
    next_index = current_index + 1
    session['assessment_index'] = next_index
    
    if next_index < len(ASSESSMENT_QUESTIONS):
        return jsonify({
            'next_question': ASSESSMENT_QUESTIONS[next_index],
            'current_index': next_index,
            'total_questions': len(ASSESSMENT_QUESTIONS)
        })
    else:
        chatbot.set_assessment_complete(True)
        token = request.cookies.get('user_token')
        if token:
            try:
                mysql_helper.mark_assessment_completed(token)
            except Exception as e:
                print(f"Error marking completion: {e}")
        return jsonify({
            'complete': True,
            'message': 'Thank you! I now have a good understanding of your business. Based on your profile, I can provide personalized guidance. What questions do you have about government contracting?'
        })

@app.route('/api/skip-assessment', methods=['POST'])
def skip_assessment():
    chatbot.set_assessment_complete(True)
    token = request.cookies.get('user_token')
    if token:
        try:
            mysql_helper.mark_assessment_completed(token)
        except Exception as e:
            print(f"Error marking skip: {e}")
    return jsonify({
        'message': 'No problem! Feel free to ask me any questions about government contracting.'
    })

@app.route('/api/chat', methods=['POST'])
def chat():
    try:
        data = request.json
        user_message = data.get('message', '')
        
        if not user_message:
            return jsonify({'error': 'No message provided'}), 400
        
        response = chatbot.chat(user_message)
        
        return jsonify({
            'response': response,
            'status': 'success'
        })
    
    except Exception as e:
        return jsonify({
            'error': str(e),
            'status': 'error'
        }), 500

@app.route('/api/clear', methods=['POST'])
def clear():
    chatbot.clear_history()
    chatbot.user_profile = {}
    chatbot.assessment_complete = False
    session.clear()
    return jsonify({'status': 'success', 'message': 'History cleared'})

@app.route('/api/stats', methods=['GET'])
def stats():
    stats = chatbot.get_collection_stats()
    return jsonify(stats)

if __name__ == '__main__':
    app.run(debug=True, port=5000)