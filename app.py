from flask import Flask, request, jsonify, render_template_string, session, make_response, send_file, abort
from flask_cors import CORS
from src.rag_chatbot import GovConRAGChatbot
from src.config import Config
from src.mysql_helper import MySQLHelper
from src.pdf_generator import generate_summary_pdf
from src.sam_client import SamOpportunitiesClient, SamApiError
import json
import secrets
import re
from datetime import datetime, timedelta
from typing import Dict, List

app = Flask(__name__)
app.secret_key = secrets.token_hex(16)  # For session management
CORS(app)

# Initialize chatbot
chatbot = GovConRAGChatbot(api_key=Config.OPENAI_API_KEY)

# Initialize MySQL helper
mysql_helper = MySQLHelper()

# Initialize SAM.gov client
sam_client = SamOpportunitiesClient(api_key=Config.SAM_API_KEY)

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

QUESTION_LOOKUP = {q.get('id'): q for q in ASSESSMENT_QUESTIONS if q.get('id')}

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
                <div id="questionPrompt" class="hidden mb-3">
                    <div class="bg-white border border-indigo-100 rounded-lg shadow-sm p-3">
                        <div class="flex items-center justify-between">
                            <span class="text-xs font-semibold uppercase tracking-wide text-indigo-500">Assessment Question</span>
                            <span id="questionCounter" class="text-xs text-indigo-400"></span>
                        </div>
                        <p id="questionText" class="text-sm text-gray-800 mt-2 leading-relaxed"></p>
                    </div>
                </div>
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
                <button 
                    onclick="loadOpportunities()" 
                    id="opportunitiesBtn"
                    class="mt-2 text-sm text-indigo-600 hover:text-indigo-800 hidden"
                >
                    View recommended opportunities
                </button>
                <button 
                    onclick="downloadSummary()" 
                    id="downloadBtn"
                    class="mt-4 w-full bg-indigo-600 text-white py-2 rounded-lg font-semibold shadow-sm hover:bg-indigo-700 transition hidden"
                >
                    Download Assessment Summary PDF
                </button>
            </div>
        </div>
    </div>

    <script>
        const adminMode = {{ 'true' if admin_mode else 'false' }};
        const adminDisplayName = {{ admin_name|tojson }};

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
                    if (data.user && data.user.is_admin) {
                        window.location.href = '/admin/dashboard';
                        return;
                    }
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
        const downloadBtn = document.getElementById('downloadBtn');
        const opportunitiesBtn = document.getElementById('opportunitiesBtn');
        const questionPrompt = document.getElementById('questionPrompt');
        const questionText = document.getElementById('questionText');
        const questionCounter = document.getElementById('questionCounter');
        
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

        function setCurrentQuestion(text) {
            if (text) {
                questionText.textContent = text;
                if (assessmentMode && totalQuestions > 0 && currentQuestion > 0) {
                    questionCounter.textContent = `Question ${currentQuestion} of ${totalQuestions}`;
                } else {
                    questionCounter.textContent = '';
                }
                questionPrompt.classList.remove('hidden');
            } else {
                questionText.textContent = '';
                questionCounter.textContent = '';
                questionPrompt.classList.add('hidden');
            }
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
                    setCurrentQuestion(data.next_question.question);
                    
                    if (data.next_question.options && data.next_question.options.length > 0) {
                        showOptions(data.next_question.options, data.next_question.id);
                    } else {
                        buttonArea.classList.add('hidden');
                        inputArea.classList.remove('hidden');
                    }
                    downloadBtn.classList.add('hidden');
                    opportunitiesBtn.classList.add('hidden');
                    downloadBtn.disabled = false;
                    downloadBtn.textContent = 'Download Assessment Summary PDF';
                    downloadBtn.classList.remove('bg-green-600', 'opacity-70', 'cursor-not-allowed');
                    downloadBtn.classList.add('bg-indigo-600');
                } else if (data.complete) {
                    assessmentMode = false;
                    progressBar.classList.add('hidden');
                    skipBtn.classList.add('hidden');
                    clearBtn.classList.remove('hidden');
                    addMsg(data.message, false);
                    setCurrentQuestion(null);
                    buttonArea.classList.add('hidden');
                    inputArea.classList.remove('hidden');
                    downloadBtn.classList.remove('hidden');
                    opportunitiesBtn.classList.remove('hidden');
                    downloadBtn.disabled = false;
                    downloadBtn.textContent = 'Download Assessment Summary PDF';
                    downloadBtn.classList.remove('bg-green-600', 'opacity-70', 'cursor-not-allowed');
                    downloadBtn.classList.add('bg-indigo-600');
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
            setCurrentQuestion(null);
            buttonArea.classList.add('hidden');
            inputArea.classList.remove('hidden');
            downloadBtn.classList.remove('hidden');
            opportunitiesBtn.classList.remove('hidden');
            downloadBtn.disabled = false;
            downloadBtn.textContent = 'Download Assessment Summary PDF';
            downloadBtn.classList.remove('bg-green-600', 'opacity-70', 'cursor-not-allowed');
            downloadBtn.classList.add('bg-indigo-600');
        }

        async function clearChat() {
            try {
                const res = await fetch('/api/clear', {method: 'POST'});
                if (!res.ok) {
                    let errMsg = `Unable to clear conversation (status ${res.status})`;
                    try {
                        const data = await res.json();
                        if (data && data.message) {
                            errMsg = data.message;
                        }
                    } catch (_) {}
                    throw new Error(errMsg);
                }

                messagesDiv.innerHTML = '';
                addMsg('Conversation cleared. Restarting assessment...', false);
                clearBtn.classList.add('hidden');
                downloadBtn.classList.add('hidden');
                opportunitiesBtn.classList.add('hidden');
                assessmentMode = true;
                setCurrentQuestion(null);
                await startAssessment();
            } catch (error) {
                console.error('Clear chat error:', error);
                addMsg('Error clearing conversation: ' + error.message, false);
            }
        }

        async function downloadSummary() {
            if (!downloadBtn) return;

            let success = false;
            try {
                downloadBtn.disabled = true;
                downloadBtn.textContent = 'Preparing PDF...';
                downloadBtn.classList.add('opacity-70', 'cursor-not-allowed');
                downloadBtn.classList.remove('bg-red-600');

                const res = await fetch('/api/summary/pdf');
                if (!res.ok) {
                    let errMsg = `Unable to download summary (status ${res.status})`;
                    try {
                        const data = await res.json();
                        if (data && data.message) {
                            errMsg = data.message;
                        }
                    } catch (parseErr) {
                        console.warn('Failed to parse error response:', parseErr);
                    }
                    throw new Error(errMsg);
                }

                const blob = await res.blob();
                const url = window.URL.createObjectURL(blob);
                const link = document.createElement('a');
                link.href = url;
                link.download = 'GovCon_Assessment_Summary.pdf';
                document.body.appendChild(link);
                link.click();
                document.body.removeChild(link);
                window.URL.revokeObjectURL(url);

                downloadBtn.textContent = 'Download ready ✓';
                downloadBtn.classList.remove('bg-indigo-600', 'bg-red-600');
                downloadBtn.classList.add('bg-green-600');
                success = true;
            } catch (error) {
                console.error('Download error:', error);
                addMsg('Error downloading summary: ' + error.message, false);
                downloadBtn.textContent = 'Download failed – try again';
                downloadBtn.classList.remove('bg-green-600');
                downloadBtn.classList.add('bg-red-600');
            } finally {
                downloadBtn.disabled = false;
                downloadBtn.classList.remove('opacity-70', 'cursor-not-allowed');
                const resetDelay = success ? 2500 : 3500;
                setTimeout(() => {
                    downloadBtn.textContent = 'Download Assessment Summary PDF';
                    downloadBtn.classList.remove('bg-green-600', 'bg-red-600');
                    downloadBtn.classList.add('bg-indigo-600');
                }, resetDelay);
            }
        }

        async function loadOpportunities() {
            if (!opportunitiesBtn) return;
            let success = false;
            try {
                opportunitiesBtn.disabled = true;
                opportunitiesBtn.textContent = 'Fetching opportunities...';
                opportunitiesBtn.classList.add('opacity-70', 'cursor-not-allowed');

                const res = await fetch('/api/opportunities?limit=5');
                if (!res.ok) {
                    let errMsg = `Unable to load opportunities (status ${res.status})`;
                    try {
                        const data = await res.json();
                        if (data && data.message) {
                            errMsg = data.message;
                        }
                    } catch (parseErr) {
                        console.warn('Failed to parse opportunities error response:', parseErr);
                    }
                    throw new Error(errMsg);
                }

                const data = await res.json();
                if (!data.success) {
                    throw new Error(data.message || 'Unexpected response from SAM.gov service');
                }

                const results = data.results || [];
                if (results.length === 0) {
                    addMsg('No opportunities matched your profile in the selected window. Try adjusting NAICS, set-aside, or keywords.', false);
                } else {
                    const cards = results.map((op, index) => {
                        const title = op.title || 'Untitled Opportunity';
                        const agency = op.agency ? `<span class="text-sm text-gray-600">Agency: ${op.agency}</span>` : '';
                        const deadline = op.responseDeadline ? `<span class="text-sm text-gray-600">Response Deadline: ${op.responseDeadline}</span>` : '';
                        const setAside = op.setAside ? `<span class="text-sm text-gray-600">Set-Aside: ${op.setAside}</span>` : '';
                        const naics = op.naicsCode ? `<span class="text-sm text-gray-600">NAICS: ${op.naicsCode}</span>` : '';
                        const location = op.placeOfPerformance ? `<span class="text-sm text-gray-600">Place of Performance: ${op.placeOfPerformance}</span>` : '';
                        const link = op.url ? `<a href="${op.url}" target="_blank" rel="noopener" class="text-indigo-600 underline">View on SAM.gov</a>` : '';
                        return `
                            <div class="space-y-1">
                                <div class="font-semibold text-indigo-700">${index + 1}. ${title}</div>
                                ${agency}
                                ${deadline}
                                ${setAside}
                                ${naics}
                                ${location}
                                ${link}
                            </div>
                        `;
                    }).join('<br>');
                    addMsg(`Here are the latest matches from SAM.gov:<br><br>${cards}`, false);
                    success = true;
                }
            } catch (error) {
                console.error('Opportunities error:', error);
                addMsg('Error loading opportunities: ' + error.message, false);
            } finally {
                opportunitiesBtn.disabled = false;
                opportunitiesBtn.classList.remove('opacity-70', 'cursor-not-allowed');
                opportunitiesBtn.textContent = success ? 'View more opportunities' : 'View recommended opportunities';
            }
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
            downloadBtn.classList.add('hidden');
            opportunitiesBtn.classList.add('hidden');
            downloadBtn.disabled = false;
            downloadBtn.textContent = 'Download Assessment Summary PDF';
            downloadBtn.classList.remove('bg-green-600', 'opacity-70', 'cursor-not-allowed');
            downloadBtn.classList.add('bg-indigo-600');
            
            if (data.assessment_completed) {
                assessmentMode = false;
                skipBtn.classList.add('hidden');
                clearBtn.classList.remove('hidden');
                inputArea.classList.remove('hidden');
                buttonArea.classList.add('hidden');
                downloadBtn.classList.remove('hidden');
                opportunitiesBtn.classList.remove('hidden');
                downloadBtn.disabled = false;
                downloadBtn.textContent = 'Download Assessment Summary PDF';
                downloadBtn.classList.remove('bg-indigo-600', 'opacity-70', 'cursor-not-allowed');
                downloadBtn.classList.add('bg-green-600');
                setCurrentQuestion(null);
            } else if (data.first_question) {
                totalQuestions = data.total_questions;
                currentQuestion = 1;
                progressBar.classList.remove('hidden');
                updateProgress();
                addMsg(data.first_question.question, false);
                setCurrentQuestion(data.first_question.question);
                if (data.first_question.options && data.first_question.options.length > 0) {
                    showOptions(data.first_question.options, data.first_question.id);
                }
            }
        }

        document.addEventListener('DOMContentLoaded', () => {
            if (adminMode) {
                document.getElementById('authContainer').classList.add('hidden');
                document.getElementById('chatContainer').classList.remove('hidden');
                document.getElementById('userLabel').textContent = adminDisplayName || 'Admin';
                assessmentMode = false;
                progressBar.classList.add('hidden');
                skipBtn.classList.add('hidden');
                clearBtn.classList.remove('hidden');
                downloadBtn.classList.add('hidden');
                opportunitiesBtn.classList.remove('hidden');
                addMsg('Admin mode activated. You can use the chatbot without completing the assessment.', false);
                setCurrentQuestion(null);
            }
        });
    </script>
</body>
</html>
"""


def get_current_user():
    session_token = request.cookies.get('session_token')
    if not session_token:
        return None
    try:
        return mysql_helper.validate_session(session_token)
    except Exception as exc:
        print(f"Error validating session: {exc}")
        return None


def require_admin_user():
    user = get_current_user()
    if not user:
        abort(401)
    email = (user.get('email') or "").lower()
    if email not in Config.ADMIN_EMAILS:
        abort(403)
    return user


SET_ASIDE_KEYWORDS = {
    "HUBZONE": ("HUBZone", "Historically Underutilized Business Zone"),
    "SDVOSB": ("SDVOSB", "Service-Disabled Veteran-Owned Small Business"),
    "SERVICE-DISABLED": ("SDVOSB", "Service-Disabled Veteran-Owned Small Business"),
    "VOSB": ("VOSB", "Veteran-Owned Small Business"),
    "WOSB": ("WOSB", "Women-Owned Small Business"),
    "EDWOSB": ("EDWOSB", "Economically Disadvantaged Women-Owned Small Business"),
    "8(A)": ("8A", "8(a) Program"),
    "8A": ("8A", "8(a) Program"),
    "SMALL DISADV": ("SDB", "Small Disadvantaged Business"),
    "TOTAL SMALL": ("SB", "Total Small Business"),
    "SMALL BUSINESS": ("SB", "Total Small Business"),
}


def extract_set_aside_filters(answer: str) -> Dict[str, str]:
    codes = []
    descriptions = []
    upper = answer.upper()
    for keyword, (code, description) in SET_ASIDE_KEYWORDS.items():
        if keyword in upper:
            if code not in codes:
                codes.append(code)
            if description not in descriptions:
                descriptions.append(description)
    filters: Dict[str, str] = {}
    if codes:
        filters["typeOfSetAside"] = codes[0]
    elif descriptions:
        filters["typeOfSetAsideDescription"] = descriptions[0]
    return filters


def derive_opportunity_filters(responses: List[Dict[str, str]]) -> Dict[str, str]:
    filters: Dict[str, str] = {}
    keyword_candidates: List[str] = []
    naics_candidates: List[str] = []

    for entry in responses:
        qid = entry.get("question_id")
        answer = (entry.get("answer") or "").strip()
        if not answer:
            continue

        if qid == "q3_company_sells":
            keyword_candidates.append(answer)
        elif qid == "q10_set_asides":
            filters.update(extract_set_aside_filters(answer))
        elif qid == "q13_market_intelligence":
            keyword_candidates.append(answer)
        elif qid == "q23_target_clients":
            keyword_candidates.append(answer)

        naics_codes = re.findall(r"\b\d{6}\b", answer)
        if naics_codes:
            naics_candidates.extend(naics_codes)

    if keyword_candidates and "title" not in filters:
        filters["title"] = keyword_candidates[0][:120]
    if naics_candidates and "ncode" not in filters:
        filters["ncode"] = naics_candidates[0]

    return filters


def parse_date_param(name: str, default: datetime) -> datetime:
    value = request.args.get(name)
    if not value:
        return default
    try:
        return datetime.strptime(value, "%m/%d/%Y")
    except ValueError:
        return default

ADMIN_DASHBOARD_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>GovCon Admin Dashboard</title>
    <script src="https://cdn.tailwindcss.com"></script>
</head>
<body class="bg-slate-100 min-h-screen">
    <div class="bg-gradient-to-r from-indigo-600 via-purple-600 to-pink-500 text-white shadow-lg">
        <div class="max-w-6xl mx-auto px-6 py-10 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
            <div>
                <p class="uppercase tracking-wide text-indigo-200 text-xs">GovCon Insights</p>
                <h1 class="text-3xl font-bold mt-1">Admin Dashboard</h1>
                <p class="text-indigo-100 mt-2 max-w-xl">Monitor usage trends, track assessment progress, and stay on top of engagement without leaving this hub.</p>
            </div>
            <div class="flex gap-3">
                <button onclick="goToChat()" class="px-5 py-2.5 rounded-lg bg-white/20 border border-white/30 backdrop-blur-sm text-white font-medium hover:bg-white/30 transition">Open Chat</button>
                <button onclick="logout()" class="px-5 py-2.5 rounded-lg bg-white text-indigo-700 font-semibold shadow hover:bg-indigo-50 transition">Logout</button>
            </div>
        </div>
    </div>

    <div class="max-w-6xl mx-auto px-4 pb-12 -mt-10">
        <div id="errorBanner" class="hidden mb-6 p-4 border border-red-200 bg-red-50 text-red-700 rounded-lg shadow"></div>

        <div class="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-6 mb-10">
            <div class="bg-white rounded-2xl shadow-lg p-6 border border-slate-100">
                <div class="flex items-center justify-between">
                    <p class="text-xs font-semibold uppercase tracking-wide text-slate-400">Registered Users</p>
                    <span class="text-indigo-500 text-lg">●</span>
                </div>
                <p class="text-3xl font-semibold text-slate-800 mt-3" id="statTotalUsers">--</p>
                <p class="text-xs text-slate-400 mt-2">All-time accounts created</p>
            </div>
            <div class="bg-white rounded-2xl shadow-lg p-6 border border-slate-100">
                <div class="flex items-center justify-between">
                    <p class="text-xs font-semibold uppercase tracking-wide text-slate-400">Assessments Completed</p>
                    <span class="text-purple-500 text-lg">●</span>
                </div>
                <p class="text-3xl font-semibold text-slate-800 mt-3" id="statAssessments">--</p>
                <p class="text-xs text-slate-400 mt-2">Finished readiness assessments</p>
            </div>
            <div class="bg-white rounded-2xl shadow-lg p-6 border border-slate-100">
                <div class="flex items-center justify-between">
                    <p class="text-xs font-semibold uppercase tracking-wide text-slate-400">Assessment Responses</p>
                    <span class="text-pink-500 text-lg">●</span>
                </div>
                <p class="text-3xl font-semibold text-slate-800 mt-3" id="statAnswers">--</p>
                <p class="text-xs text-slate-400 mt-2">Captured question responses</p>
            </div>
            <div class="bg-white rounded-2xl shadow-lg p-6 border border-slate-100">
                <div class="flex items-center justify-between">
                    <p class="text-xs font-semibold uppercase tracking-wide text-slate-400">Active Sessions</p>
                    <span class="text-emerald-500 text-lg">●</span>
                </div>
                <p class="text-3xl font-semibold text-slate-800 mt-3" id="statSessions">--</p>
                <p class="text-xs text-slate-400 mt-2">Currently valid session tokens</p>
            </div>
        </div>

        <div class="bg-white rounded-2xl shadow-lg border border-slate-100 overflow-hidden">
            <div class="flex items-center justify-between px-6 pt-6 pb-4">
                <div>
                    <h2 class="text-xl font-semibold text-slate-800">Recent Signups</h2>
                    <p class="text-sm text-slate-400">Latest five onboarded accounts</p>
                </div>
                <span class="text-xs font-semibold uppercase tracking-wide text-indigo-500 bg-indigo-50 px-3 py-1 rounded-full">Live</span>
            </div>
            <div class="overflow-x-auto">
                <table class="min-w-full text-left text-sm text-slate-700">
                    <thead class="bg-slate-50 border-y border-slate-200 text-xs uppercase tracking-wide text-slate-500">
                        <tr>
                            <th class="py-3 px-6">Name</th>
                            <th class="py-3 px-6">Email</th>
                            <th class="py-3 px-6">Joined</th>
                        </tr>
                    </thead>
                    <tbody id="recentUsersBody" class="divide-y divide-slate-100">
                        <tr>
                            <td class="py-5 px-6 text-slate-400" colspan="3">Loading...</td>
                        </tr>
                    </tbody>
                </table>
            </div>
        </div>
    </div>

    <script>
        async function loadDashboard() {
            try {
                const res = await fetch('/api/admin/stats');
                if (!res.ok) {
                    throw new Error('Failed to load dashboard data');
                }
                const data = await res.json();
                if (!data.success) {
                    throw new Error(data.message || 'Failed to load dashboard data');
                }
                const stats = data.stats || {};
                document.getElementById('statTotalUsers').textContent = stats.total_users ?? '--';
                document.getElementById('statAssessments').textContent = stats.completed_assessments ?? '--';
                document.getElementById('statAnswers').textContent = stats.total_answers ?? '--';
                document.getElementById('statSessions').textContent = stats.total_sessions ?? '--';

                const tbody = document.getElementById('recentUsersBody');
                tbody.innerHTML = '';
                const users = data.recent_users || [];
                if (users.length === 0) {
                    tbody.innerHTML = '<tr><td colspan="3" class="py-5 px-6 text-slate-400">No users found.</td></tr>';
                } else {
                    users.forEach(user => {
                        const name = [user.first_name, user.last_name].filter(Boolean).join(' ') || '—';
                        const joined = user.created_at ? new Date(user.created_at).toLocaleString() : '—';
                        const row = document.createElement('tr');
                        row.className = 'hover:bg-slate-50 transition';
                        row.innerHTML = `
                            <td class="py-4 px-6">${name}</td>
                            <td class="py-4 px-6">${user.email || '—'}</td>
                            <td class="py-4 px-6 text-sm text-slate-500">${joined}</td>
                        `;
                        tbody.appendChild(row);
                    });
                }
            } catch (err) {
                const banner = document.getElementById('errorBanner');
                banner.textContent = err.message;
                banner.classList.remove('hidden');
            }
        }

        function goToChat() {
            window.location.href = '/admin/chat';
        }

        async function logout() {
            await fetch('/api/logout', { method: 'POST' });
            location.href = '/';
        }

        loadDashboard();
    </script>
</body>
</html>
"""
@app.route('/')
def home():
    html = render_template_string(HTML_TEMPLATE, admin_mode=False, admin_name="")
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
    is_admin = (user.get('email') or "").lower() in Config.ADMIN_EMAILS
    user['is_admin'] = is_admin
    session_token = mysql_helper.create_session(user['id'])
    resp = jsonify({"success": True, "user": user})
    resp.set_cookie('session_token', session_token, max_age=60*60*24, httponly=True, samesite='Lax')
    user_token = secrets.token_urlsafe(24)
    resp.set_cookie('user_token', user_token, max_age=60*60*24*365, httponly=True, samesite='Lax')
    try:
        if mysql_helper.is_user_assessment_completed(user['id']):
            mysql_helper.mark_assessment_completed(user_token, user['id'])
    except Exception as exc:
        print(f"Error syncing assessment completion for user {user['id']}: {exc}")
    return resp

@app.route('/api/logout', methods=['POST'])
def api_logout():
    resp = jsonify({"success": True})
    resp.set_cookie('session_token', '', expires=0)
    resp.set_cookie('user_token', '', expires=0)
    return resp

@app.route('/api/start-assessment', methods=['POST'])
def start_assessment():
    current_user = get_current_user()
    user_completed = False
    if current_user:
        try:
            user_completed = mysql_helper.is_user_assessment_completed(current_user['id'])
        except Exception as exc:
            print(f"Error checking user completion: {exc}")
    token = request.cookies.get('user_token')
    if not token:
        token = secrets.token_urlsafe(24)
    
    mysql_helper.ensure_user_token(token)

    if user_completed:
        try:
            mysql_helper.mark_assessment_completed(token, current_user['id'])
        except Exception as exc:
            print(f"Error syncing token completion: {exc}")
        resp = jsonify({
            'message': 'Welcome back! Your assessment is already complete. You can start asking questions.',
            'first_question': None,
            'assessment_completed': True
        })
        resp.set_cookie('user_token', token, max_age=60*60*24*365, httponly=True, samesite='Lax')
        return resp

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
        session_token = request.cookies.get('session_token')
        user = mysql_helper.validate_session(session_token) if session_token else None
        if token or user:
            try:
                new_token = token or secrets.token_urlsafe(24)
                mysql_helper.mark_assessment_completed(new_token, user['id'] if user else None)
                if not token:
                    resp = make_response(jsonify({
                        'complete': True,
                        'message': 'Thank you! I now have a good understanding of your business. Based on your profile, I can provide personalized guidance. What questions do you have about government contracting?'
                    }))
                    resp.set_cookie('user_token', new_token, max_age=60*60*24*365, httponly=True, samesite='Lax')
                    return resp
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
    session_token = request.cookies.get('session_token')
    user = mysql_helper.validate_session(session_token) if session_token else None
    if token or user:
        try:
            new_token = token or secrets.token_urlsafe(24)
            mysql_helper.mark_assessment_completed(new_token, user['id'] if user else None)
            if not token:
                resp = jsonify({
                    'message': 'No problem! Feel free to ask me any questions about government contracting.'
                })
                resp.set_cookie('user_token', new_token, max_age=60*60*24*365, httponly=True, samesite='Lax')
                return resp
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

@app.route('/admin/dashboard', methods=['GET'])
def admin_dashboard():
    require_admin_user()
    return render_template_string(ADMIN_DASHBOARD_TEMPLATE)

@app.route('/admin/chat', methods=['GET'])
def admin_chat():
    user = require_admin_user()
    name = " ".join(filter(None, [user.get('first_name'), user.get('last_name')])).strip() or (user.get('email') or "Admin")
    html = render_template_string(HTML_TEMPLATE, admin_mode=True, admin_name=name)
    return make_response(html)

@app.route('/api/admin/stats', methods=['GET'])
def admin_stats():
    require_admin_user()
    try:
        stats = mysql_helper.get_dashboard_stats()
        recent_users = mysql_helper.get_recent_users()
        for user in recent_users:
            created_at = user.get('created_at')
            if isinstance(created_at, datetime):
                user['created_at'] = created_at.isoformat()
        return jsonify({
            "success": True,
            "stats": stats,
            "recent_users": recent_users
        })
    except Exception as exc:
        print(f"Admin stats error: {exc}")
        return jsonify({"success": False, "message": "Unable to load admin stats."}), 500

@app.route('/api/opportunities', methods=['GET'])
def api_opportunities():
    user = get_current_user()
    if not user:
        return jsonify({"success": False, "message": "Authentication required"}), 401

    try:
        responses = mysql_helper.get_user_assessment_responses(user['id'])
    except Exception as exc:
        print(f"Error fetching responses for opportunities: {exc}")
        responses = []

    filters = derive_opportunity_filters(responses)

    title_override = request.args.get('title') or request.args.get('keyword')
    if title_override:
        filters['title'] = title_override.strip()

    naics_override = request.args.get('naics') or request.args.get('ncode')
    if naics_override:
        filters['ncode'] = naics_override.strip()

    set_aside_override = request.args.get('setAside')
    if set_aside_override:
        filters['typeOfSetAside'] = set_aside_override.strip()

    set_aside_desc_override = request.args.get('setAsideDesc')
    if set_aside_desc_override:
        filters['typeOfSetAsideDescription'] = set_aside_desc_override.strip()

    state_override = request.args.get('state')
    if state_override:
        filters['state'] = state_override.strip()

    try:
        limit = max(1, min(int(request.args.get('limit', 10)), 100))
    except ValueError:
        limit = 10

    try:
        offset = max(0, int(request.args.get('offset', 0)))
    except ValueError:
        offset = 0

    days_back = request.args.get('days')
    try:
        days_range = int(days_back) if days_back else 90
    except ValueError:
        days_range = 30
    days_range = max(1, min(days_range, 180))

    today = datetime.utcnow()
    default_from = today - timedelta(days=days_range)
    posted_from = parse_date_param('postedFrom', default_from)
    posted_to = parse_date_param('postedTo', today)

    try:
        response = sam_client.search(
            posted_from=posted_from,
            posted_to=posted_to,
            limit=limit,
            offset=offset,
            **filters
        )
    except SamApiError as exc:
        return jsonify({"success": False, "message": str(exc)}), 502
    except Exception as exc:
        print(f"SAM.gov integration error: {exc}")
        return jsonify({"success": False, "message": "Unable to retrieve opportunities."}), 500

    results = [opportunity.to_dict() for opportunity in response["results"]]
    applied_filters = response.get("params", {})
    return jsonify({
        "success": True,
        "results": results,
        "total": response.get("total", len(results)),
        "filters": applied_filters,
        "user_filters": filters,
    })

@app.route('/api/summary/pdf', methods=['GET'])
def download_summary_pdf():
    session_token = request.cookies.get('session_token')
    user = mysql_helper.validate_session(session_token) if session_token else None
    if not user:
        return jsonify({"success": False, "message": "Authentication required"}), 401

    try:
        responses = mysql_helper.get_user_assessment_responses(user['id'])
    except Exception as exc:
        print(f"Error fetching assessment responses: {exc}")
        return jsonify({"success": False, "message": "Unable to retrieve assessment responses"}), 500

    if not responses:
        return jsonify({"success": False, "message": "Complete the assessment to download a summary."}), 400

    profile_answers = {}
    response_entries = []
    for row in responses:
        question_id = row.get('question_id')
        answer = row.get('answer', '')
        question_meta = QUESTION_LOOKUP.get(question_id, {})
        question_text = question_meta.get('question', question_id)
        profile_answers[question_text] = answer
        response_entries.append({
            "question": question_text,
            "answer": answer
        })

    try:
        summary = chatbot.generate_assessment_summary(profile_answers, user_info=user)
    except Exception as exc:
        print(f"Error generating summary: {exc}")
        return jsonify({"success": False, "message": "Unable to generate summary at this time."}), 502
    try:
        pdf_buffer = generate_summary_pdf(summary, user, response_entries)
    except Exception as exc:
        print(f"Error creating PDF: {exc}")
        return jsonify({"success": False, "message": "Unable to render PDF summary."}), 500
    filename = f"govcon_summary_{user['id']}.pdf"

    return send_file(
        pdf_buffer,
        mimetype='application/pdf',
        as_attachment=True,
        download_name=filename
    )

if __name__ == '__main__':
    app.run(debug=True, port=5000)