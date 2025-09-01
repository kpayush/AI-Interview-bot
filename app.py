# Import necessary libraries
from flask import Flask, request, jsonify, render_template, session, redirect, url_for, flash
from flask_cors import CORS
import os
import PyPDF2
import requests
import json
from dotenv import load_dotenv
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

# Load environment variables from a .env file
load_dotenv()

app = Flask(__name__)
CORS(app)  # Enable CORS for all routes

# --- MODIFICATION: Set a secret key for session management ---
app.config['SECRET_KEY'] = os.urandom(24)
app.config['UPLOAD_FOLDER'] = "uploads"
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# --- MODIFICATION: Get API key from environment variables ---
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY")

if not OPENROUTER_API_KEY:
    raise ValueError("OPENROUTER_API_KEY not found in environment variables. Please create a .env file.")

# Database initialization (SQLite only)
def init_db():
    conn = sqlite3.connect('instance/users.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            firebase_uid TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

# Initialize database
init_db()

def call_openrouter_api(messages):
    try:
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json"
        }
        data = {
            "model": "gpt-4o-mini",
            "messages": messages,
            "temperature": 0.7
        }
        response = requests.post(url, headers=headers, json=data, timeout=45) # Increased timeout for longer reports
        response.raise_for_status()
        resp_json = response.json()
        return resp_json["choices"][0]["message"]["content"]
    except requests.exceptions.RequestException as e:
        print(f"API Error: {e}")
        return "I apologize, but I'm having trouble connecting to my AI service. Please try again in a moment."

@app.route('/')
def index():
    if 'user_id' in session:
        return render_template("index.html")
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.get_json()
        email = data.get('email')
        password = data.get('password')
        
        # Use SQLite authentication only
        conn = sqlite3.connect('instance/users.db')
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE email = ?', (email,))
        user = cursor.fetchone()
        conn.close()
        
        if user and check_password_hash(user[3], password):
            session['user_id'] = user[0]
            session['username'] = user[1]
            session['firebase_uid'] = user[4] if len(user) > 4 else None
            return jsonify({"success": True, "message": "Login successful!"})
        else:
            return jsonify({"success": False, "message": "Invalid email or password"}), 401
    
    return render_template("login.html")

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        data = request.get_json()
        username = data.get('username')
        email = data.get('email')
        password = data.get('password')
        
        if not username or not email or not password:
            return jsonify({"success": False, "message": "All fields are required"}), 400
        
        if len(password) < 6:
            return jsonify({"success": False, "message": "Password must be at least 6 characters long"}), 400
        
        conn = sqlite3.connect('instance/users.db')
        cursor = conn.cursor()
        
        # Check if user already exists
        cursor.execute('SELECT * FROM users WHERE email = ? OR username = ?', (email, username))
        existing_user = cursor.fetchone()
        
        if existing_user:
            conn.close()
            return jsonify({"success": False, "message": "User already exists with this email or username"}), 400
        
        try:
            # Create new user in SQLite only (no Firebase)
            password_hash = generate_password_hash(password)
            cursor.execute('INSERT INTO users (username, email, password_hash, firebase_uid) VALUES (?, ?, ?, ?)', 
                          (username, email, password_hash, None))
            conn.commit()
            conn.close()
            
            return jsonify({"success": True, "message": "Account created successfully! Please login."})
            
        except Exception as e:
            conn.close()
            print(f"Signup error: {e}")
            return jsonify({"success": False, "message": "Error creating account. Please try again."}), 500
    
    return render_template("signup.html")

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/upload', methods=['POST'])
def upload_resume():
    try:
        file = request.files.get('resume')
        if not file:
            return jsonify({"error": "No file uploaded."}), 400

        if not file.filename.lower().endswith('.pdf'):
            return jsonify({"error": "Please upload a PDF file."}), 400

        filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(filepath)

        text = ""
        try:
            with open(filepath, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                for page in reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
        except Exception as e:
            return jsonify({"error": "Unable to read PDF file. Please ensure it's not corrupted."}), 400

        if not text.strip():
            return jsonify({"error": "No text could be extracted from the PDF. Please ensure it contains readable text."}), 400

        messages = [
            {"role": "system", "content": "You are a helpful assistant that extracts and summarizes technical skills and projects from resumes."},
            {"role": "user", "content": f"Extract and summarize the technical skills and projects from this resume:\n{text}"}
        ]
        
        session['resume_summary'] = call_openrouter_api(messages)

        session['chat_history'] = [
            {"role": "system", "content": "You are a friendly and encouraging senior engineer at a fast-growing tech startup. Your goal is to understand the candidate's true skills, not to trick them. Be conversational, ask one question at a time, and start with some easy questions before diving into technical details from their resume. Keep your feedback positive and constructive."},
            {"role": "user", "content": f"Candidate summary: {session['resume_summary']}"}
        ]

        first_question_prompt = (
            f"Based on the candidate's background: {session['resume_summary']}, "
            "ask the first basic interview question. Start with a standard question like: "
            "'Tell me about yourself' or 'Can you give me a brief introduction about your background and experience?' "
            "Keep it general and welcoming."
        )
        first_question = call_openrouter_api([
            {"role": "system", "content": "You are an AI interviewer. Start with basic, standard interview questions."},
            {"role": "user", "content": first_question_prompt}
        ])

        session['chat_history'].append({"role": "assistant", "content": first_question})

        return jsonify({
            "message": "Resume uploaded and processed successfully!",
            "first_question": first_question,
            "filename": file.filename
        })
        
    except Exception as e:
        print(f"Upload error: {e}")
        return jsonify({"error": "An error occurred while processing your resume. Please try again."}), 500

@app.route('/chat', methods=['POST'])
def chat():
    try:
        data = request.get_json()
        user_msg = data.get("message", "") if data else ""
        
        if not user_msg:
            return jsonify({"error": "No message received"}), 400

        if 'chat_history' not in session:
            return jsonify({"error": "Session expired or not found. Please upload your resume again."}), 400
            
        session['chat_history'].append({"role": "user", "content": user_msg})

        prompt = (
            "You are an AI interview coach. Give brief, constructive feedback on the candidate's answer "
            "(1-2 sentences), then ask the next relevant interview question based on their resume summary and the conversation so far. "
            "Keep your responses conversational and professional. Ask only one question at a time."
        )
        
        messages_with_prompt = session['chat_history'] + [{"role": "system", "content": prompt}]

        response_text = call_openrouter_api(messages_with_prompt)

        session['chat_history'].append({"role": "assistant", "content": response_text})

        if len(session['chat_history']) > 20:
            system_msg = session['chat_history'][0]
            recent_messages = session['chat_history'][-10:]
            session['chat_history'] = [system_msg] + recent_messages

        return jsonify({"response": response_text})
        
    except Exception as e:
        print(f"Chat error: {e}")
        return jsonify({"error": "An error occurred while processing your message. Please try again."}), 500

# --- NEW: Route to end the interview and generate a report ---
@app.route('/end_interview', methods=['POST'])
def end_interview():
    if 'chat_history' not in session or len(session['chat_history']) < 2:
        return jsonify({"error": "Not enough conversation to generate a report."}), 400

    try:
        # Prepare the full conversation transcript
        transcript = "\n".join([f"{msg['role']}: {msg['content']}" for msg in session['chat_history']])

        # Create a detailed prompt for the final report
        report_prompt = f"""
        Based on the following interview transcript, please provide a comprehensive performance report for the candidate.
        The report should be encouraging and constructive. Format the response using Markdown.

        Interview Transcript:
        {transcript}

        Please structure the report with the following sections, using Markdown for formatting (e.g., ### for headers, * for bullet points):
        ### Overall Summary
        A brief, 2-3 sentence summary of the candidate's performance.

        ### Key Strengths
        - Identify 3-4 key strengths the candidate demonstrated.
        - Refer to specific examples from their answers if possible.

        ### Areas for Improvement
        - Suggest 2-3 areas where the candidate could improve.
        - Be constructive and provide actionable advice.

        ### Final Encouragement
        End with a positive and encouraging closing statement.
        """

        # Generate the report
        final_report = call_openrouter_api([{"role": "user", "content": report_prompt}])
        
        # Save interview session to SQLite database (removed Firebase dependency)
        try:
            conn = sqlite3.connect('instance/users.db')
            cursor = conn.cursor()
            
            # Create interview_sessions table if it doesn't exist
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS interview_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    resume_summary TEXT,
                    transcript TEXT,
                    final_report TEXT,
                    questions_asked INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
            ''')
            
            # Insert the interview session
            cursor.execute('''
                INSERT INTO interview_sessions (user_id, resume_summary, transcript, final_report, questions_asked)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                session.get('user_id'),
                session.get('resume_summary', ''),
                transcript,
                final_report,
                len([msg for msg in session['chat_history'] if msg['role'] == 'assistant'])
            ))
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"Error saving interview session to SQLite: {e}")
        
        # Clear the session after generating the report
        session.clear()

        return jsonify({"report": final_report})

    except Exception as e:
        print(f"Report generation error: {e}")
        return jsonify({"error": "An error occurred while generating your report. Please try again."}), 500


@app.route('/health')
def health_check():
    return jsonify({"status": "healthy", "message": "AI Interview Bot is running"})

if __name__ == "__main__":
    app.run(debug=True, host='0.0.0.0', port=5000)
