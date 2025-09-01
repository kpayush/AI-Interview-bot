
// DOM Elements
const uploadScreen = document.getElementById('uploadScreen');
const interviewScreen = document.getElementById('interviewScreen');
const fileUploadArea = document.getElementById('fileUploadArea');
const fileInput = document.getElementById('fileInput');
const uploadBtn = document.getElementById('uploadBtn');
const uploadStatus = document.getElementById('uploadStatus');
const chatContainer = document.getElementById('chatContainer');
const recordBtn = document.getElementById('recordBtn');
const muteBtn = document.getElementById('muteBtn');
const textInput = document.getElementById('textInput');
const sendBtn = document.getElementById('sendBtn');
const spokenText = document.getElementById('spokenText');
const spokenTextContent = document.getElementById('spokenTextContent');
const endBtn = document.getElementById('endBtn');
// --- NEW: DOM elements for report actions ---
const reportActions = document.getElementById('reportActions');
const copyReportBtn = document.getElementById('copyReportBtn');
const restartBtn = document.getElementById('restartBtn');


// State variables
let isListening = false;
let isMuted = false;
let speechSynthesis = window.speechSynthesis;
let speechRecognition = null;

// Initialize Speech Recognition
function initSpeechRecognition() {
    if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
        speechRecognition = new (window.SpeechRecognition || window.webkitSpeechRecognition)();
        speechRecognition.continuous = false;
        speechRecognition.interimResults = true;
        speechRecognition.lang = 'en-US';
        
        speechRecognition.onstart = () => isListening = true;
        
        speechRecognition.onresult = (event) => {
            let finalTranscript = '';
            let interimTranscript = '';
            for (let i = event.resultIndex; i < event.results.length; i++) {
                const transcript = event.results[i][0].transcript;
                if (event.results[i].isFinal) {
                    finalTranscript += transcript;
                } else {
                    interimTranscript += transcript;
                }
            }
            textInput.value = finalTranscript + interimTranscript;
            if (finalTranscript) {
                spokenTextContent.textContent = finalTranscript;
                spokenText.style.display = 'block';
            }
        };
        
        speechRecognition.onerror = (event) => {
            console.error('Speech recognition error:', event.error);
            isListening = false;
            recordBtn.classList.remove('recording');
            recordBtn.querySelector('span').textContent = 'Start Recording';
        };
        
        speechRecognition.onend = () => {
            isListening = false;
            recordBtn.classList.remove('recording');
            recordBtn.querySelector('span').textContent = 'Start Recording';
        };
    } else {
        console.log('Speech recognition not supported');
        recordBtn.disabled = true;
    }
}

// File upload functionality
uploadBtn.addEventListener('click', () => fileInput.click());
fileUploadArea.addEventListener('click', () => fileInput.click());
fileUploadArea.addEventListener('dragover', (e) => { e.preventDefault(); fileUploadArea.classList.add('dragover'); });
fileUploadArea.addEventListener('dragleave', () => fileUploadArea.classList.remove('dragover'));
fileUploadArea.addEventListener('drop', (e) => {
    e.preventDefault();
    fileUploadArea.classList.remove('dragover');
    const files = e.dataTransfer.files;
    if (files.length > 0) {
        fileInput.files = files;
        handleFileUpload();
    }
});
fileInput.addEventListener('change', handleFileUpload);

function handleFileUpload() {
    const file = fileInput.files[0];
    if (!file || !file.name.toLowerCase().endsWith('.pdf')) {
        showStatus('Please select a PDF file.', 'error');
        return;
    }
    const formData = new FormData();
    formData.append('resume', file);
    showStatus('Uploading and analyzing your resume...', 'loading');
    
    fetch('/upload', { method: 'POST', body: formData })
    .then(res => res.json())
    .then(data => {
        if (data.message) {
            showStatus(data.message, 'success');
            setTimeout(() => switchToInterviewScreen(data.first_question, file.name), 1500);
        } else {
            showStatus('Error: ' + data.error, 'error');
        }
    })
    .catch(error => {
        showStatus('Upload failed. Please try again.', 'error');
        console.error('Error:', error);
    });
}

function showStatus(message, type) {
    uploadStatus.textContent = message;
    uploadStatus.className = `status-message status-${type}`;
    uploadStatus.style.display = 'block';
}

function switchToInterviewScreen(firstQuestion, filename) {
    uploadScreen.classList.add('slide-out');
    setTimeout(() => {
        uploadScreen.style.display = 'none';
        interviewScreen.style.display = 'flex';
        interviewScreen.classList.add('slide-in');
        
        [recordBtn, textInput, sendBtn, muteBtn, endBtn].forEach(el => el.disabled = false);
        
        chatContainer.innerHTML = '';
        addMessage('AI Interviewer', firstQuestion, 'ai');
        speakText(firstQuestion);
        
        document.querySelector('.interview-header p').textContent = `Interviewing based on: ${filename}`;
    }, 500);
}

// Mute/Unmute functionality
muteBtn.addEventListener('click', () => {
    isMuted = !isMuted;
    muteBtn.querySelector('i').className = isMuted ? 'fas fa-volume-mute' : 'fas fa-volume-up';
    muteBtn.querySelector('span').textContent = isMuted ? 'Unmute AI' : 'Mute AI';
    muteBtn.classList.toggle('muted', isMuted);
    if (isMuted && speechSynthesis.speaking) speechSynthesis.cancel();
});

// Text-to-Speech functionality
function speakText(text) {
    if (isMuted || !speechSynthesis) return;
    if (speechSynthesis.speaking) speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    // Configuration and voice selection can be added here
    speechSynthesis.speak(utterance);
}

// Chat functionality
function addMessage(sender, content, type) {
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${type} fade-in`;
    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    // Use marked.js to parse markdown for the report
    contentDiv.innerHTML = (type === 'system' && window.marked) ? marked.parse(content) : content;
    
    // Store raw text for copying
    if (type === 'system') {
        messageDiv.dataset.rawText = content;
    }

    messageDiv.innerHTML = `<div class="message-header">${sender}</div>`;
    messageDiv.appendChild(contentDiv);
    
    chatContainer.appendChild(messageDiv);
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

// Send message functionality
textInput.addEventListener('keypress', (e) => { if (e.key === 'Enter') sendMessage(); });
sendBtn.addEventListener('click', sendMessage);

function sendMessage() {
    const message = textInput.value.trim();
    if (!message) return;

    addMessage('You', message, 'user');
    textInput.value = '';
    spokenText.style.display = 'none';
    
    // --- MODIFIED: Show typing indicator ---
    const loadingDiv = document.createElement('div');
    loadingDiv.className = 'message ai fade-in';
    loadingDiv.innerHTML = `
        <div class="message-header">AI Interviewer</div>
        <div class="message-content">
            <div class="typing-indicator">
                <span></span><span></span><span></span>
            </div>
        </div>`;
    chatContainer.appendChild(loadingDiv);
    chatContainer.scrollTop = chatContainer.scrollHeight;

    fetch('/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: message })
    })
    .then(res => res.json())
    .then(data => {
        loadingDiv.remove();
        if (data.response) {
            addMessage('AI Interviewer', data.response, 'ai');
            speakText(data.response);
        } else {
            addMessage('System', `Error: ${data.error}`, 'system');
        }
    })
    .catch(error => {
        loadingDiv.remove();
        addMessage('System', 'Error: Failed to get response.', 'system');
        console.error('Error:', error);
    });
}

// Voice recording functionality
recordBtn.addEventListener('click', () => {
    if (!isListening) {
        try {
            textInput.value = '';
            spokenText.style.display = 'none';
            speechRecognition.start();
            recordBtn.classList.add('recording');
            recordBtn.querySelector('span').textContent = 'Stop Recording';
        } catch (error) {
            alert('Cannot start recording. Please check microphone permissions.');
        }
    } else {
        speechRecognition.stop();
    }
});

// End Interview functionality
endBtn.addEventListener('click', () => {
    if (!confirm("Are you sure you want to end the interview?")) return;

    [recordBtn, muteBtn, sendBtn, textInput, endBtn].forEach(el => el.disabled = true);
    addMessage('System', 'Generating your performance report, please wait...', 'system');

    fetch('/end_interview', { method: 'POST' })
    .then(res => res.json())
    .then(data => {
        chatContainer.querySelector('.message.system:last-child').remove(); // Remove "generating" message
        if (data.report) {
            addMessage('Performance Report', data.report, 'system');
            speakText("Here is your performance report.");
            // --- NEW: Show report action buttons ---
            reportActions.style.display = 'flex';
        } else {
            addMessage('System', `Error: ${data.error}`, 'system');
        }
    })
    .catch(error => {
        addMessage('System', 'Error: Failed to generate report.', 'system');
        console.error('Error:', error);
    });
});

// --- NEW: Report actions logic ---
copyReportBtn.addEventListener('click', () => {
    const reportElement = chatContainer.querySelector('.message.system:last-child');
    if (reportElement && reportElement.dataset.rawText) {
        navigator.clipboard.writeText(reportElement.dataset.rawText)
            .then(() => {
                copyReportBtn.querySelector('span').textContent = 'Copied!';
                setTimeout(() => {
                    copyReportBtn.querySelector('span').textContent = 'Copy Report';
                }, 2000);
            })
            .catch(err => console.error('Failed to copy report: ', err));
    }
});

restartBtn.addEventListener('click', () => {
    window.location.reload();
});


// Background particles animation
function createBackgroundParticle() {
    const particles = document.getElementById('backgroundParticles');
    if (!particles) return;
    
    const particle = document.createElement('div');
    particle.className = 'bg-particle';
    particle.style.left = Math.random() * 100 + '%';
    particle.style.animationDuration = (Math.random() * 5 + 8) + 's';
    particle.style.animationDelay = Math.random() * 3 + 's';
    particles.appendChild(particle);
    
    // Remove particle after animation
    setTimeout(() => {
        if (particle.parentNode) {
            particle.parentNode.removeChild(particle);
        }
    }, 12000);
}

// Enhanced animations for upload area
function enhanceUploadArea() {
    const uploadArea = document.getElementById('fileUploadArea');
    if (uploadArea) {
        uploadArea.addEventListener('mouseenter', function() {
            this.style.transform = 'scale(1.02)';
        });
        
        uploadArea.addEventListener('mouseleave', function() {
            this.style.transform = 'scale(1)';
        });
    }
}

// Initialize the interface
document.addEventListener('DOMContentLoaded', () => {
    initSpeechRecognition();
    
    // Start background particles
    setInterval(createBackgroundParticle, 500);
    
    // Enhance upload area animations
    enhanceUploadArea();
    
    // Add hover effects to buttons
    const buttons = document.querySelectorAll('.upload-btn, .send-btn, .control-btn');
    buttons.forEach(button => {
        button.addEventListener('mouseenter', function() {
            this.style.transform = 'translateY(-2px) scale(1.05)';
        });
        
        button.addEventListener('mouseleave', function() {
            this.style.transform = 'translateY(0) scale(1)';
        });
    });
});
