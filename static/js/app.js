const state = {
    messages: [],
    isLoading: false,
    currentChatId: null,
    chatHistory: []
};

// DOM Elements
const messagesWrapper = document.getElementById('messagesWrapper');
const messagesContainer = document.getElementById('messagesContainer');
const messageInput = document.getElementById('messageInput');
const sendBtn = document.getElementById('sendBtn');
const welcomeState = document.getElementById('welcomeState');
const historyList = document.getElementById('historyList');

// ═══════════════ INITIALIZATION ═══════════════
document.addEventListener('DOMContentLoaded', () => {
    loadThemePreference();
    loadChatHistory();
    setupInputListener();
});

function setupInputListener() {
    messageInput.addEventListener('input', () => {
        sendBtn.disabled = !messageInput.value.trim();
    });
}

// ═══════════════ THEME MANAGEMENT ═══════════════
function toggleTheme() {
    const html = document.documentElement;
    const currentTheme = html.getAttribute('data-theme');
    const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
    
    html.setAttribute('data-theme', newTheme);
    localStorage.setItem('nexus-theme', newTheme);
    updateThemeUI(newTheme);
}

function loadThemePreference() {
    const savedTheme = localStorage.getItem('nexus-theme') || 'dark';
    document.documentElement.setAttribute('data-theme', savedTheme);
    updateThemeUI(savedTheme);
}

function updateThemeUI(theme) {
    const themeIcon = document.getElementById('themeIcon');
    const themeLabel = document.getElementById('themeLabel');
    
    if (theme === 'dark') {
        themeIcon.innerHTML = `<path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M12 3v2.25m6.364.386-1.591 1.591M21 12h-2.25m-.386 6.364-1.591-1.591M12 18.75V21m-4.773-4.227-1.591 1.591M5.25 12H3m4.227-4.773L5.636 5.636M15.75 12a3.75 3.75 0 1 1-7.5 0 3.75 3.75 0 0 1 7.5 0Z" />`;
        themeLabel.textContent = 'Light Mode';
    } else {
        themeIcon.innerHTML = `<path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M21.752 15.002A9.72 9.72 0 0 1 18 15.75c-5.385 0-9.75-4.365-9.75-9.75 0-1.33.266-2.597.748-3.752A9.753 9.753 0 0 0 3 11.25C3 16.635 7.365 21 12.75 21a9.753 9.753 0 0 0 9.002-5.998Z" />`;
        themeLabel.textContent = 'Dark Mode';
    }
}

// ═══════════════ CHAT FUNCTIONALITY ═══════════════
function handleKeyDown(event) {
    if (event.key === 'Enter' && !event.shiftKey) {
        event.preventDefault();
        if (messageInput.value.trim()) {
            sendMessage();
        }
    }
}

function autoResize(textarea) {
    textarea.style.height = 'auto';
    textarea.style.height = Math.min(textarea.scrollHeight, 200) + 'px';
}

function useSuggestion(text) {
    messageInput.value = text;
    sendBtn.disabled = false;
    messageInput.focus();
    autoResize(messageInput);
}

async function sendMessage() {
    const query = messageInput.value.trim();
    if (!query || state.isLoading) return;

    // Hide welcome state
    if (welcomeState) {
        welcomeState.style.display = 'none';
    }

    // Add user message
    addMessage('user', query);
    
    // Clear input
    messageInput.value = '';
    messageInput.style.height = 'auto';
    sendBtn.disabled = true;

    // Show loading
    state.isLoading = true;
    const loadingId = showTypingIndicator();

    try {
        const response = await fetch('/api/query', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ 
                query: query,
                k: 5 
            })
        });

        const data = await response.json();
        
        // Remove loading indicator
        removeTypingIndicator(loadingId);

        if (data.error) {
            addMessage('assistant', `I encountered an error: ${data.error}`, []);
        } else {
            addMessage('assistant', data.answer, data.sources || []);
        }

    } catch (error) {
        removeTypingIndicator(loadingId);
        addMessage('assistant', 'I apologize, but I encountered a connection error. Please try again.', []);
        console.error('Error:', error);
    }

    state.isLoading = false;
    saveChatToHistory(query);
}

function addMessage(role, content, sources = []) {
    const messageId = Date.now();
    state.messages.push({ id: messageId, role, content, sources });

    const messageEl = document.createElement('div');
    messageEl.className = `message ${role}`;
    messageEl.id = `msg-${messageId}`;

    const avatarIcon = role === 'user' 
        ? `<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15.75 6a3.75 3.75 0 1 1-7.5 0 3.75 3.75 0 0 1 7.5 0ZM4.501 20.118a7.5 7.5 0 0 1 14.998 0A17.933 17.933 0 0 1 12 21.75c-2.676 0-5.216-.584-7.499-1.632Z" /></svg>`
        : `<svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.813 15.904 9 18.75l-.813-2.846a4.5 4.5 0 0 0-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 0 0 3.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 0 0 3.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 0 0-3.09 3.09ZM18.259 8.715 18 9.75l-.259-1.035a3.375 3.375 0 0 0-2.455-2.456L14.25 6l1.036-.259a3.375 3.375 0 0 0 2.455-2.456L18 2.25l.259 1.035a3.375 3.375 0 0 0 2.456 2.456L21.75 6l-1.035.259a3.375 3.375 0 0 0-2.456 2.456ZM16.894 20.567 16.5 21.75l-.394-1.183a2.25 2.25 0 0 0-1.423-1.423L13.5 18.75l1.183-.394a2.25 2.25 0 0 0 1.423-1.423l.394-1.183.394 1.183a2.25 2.25 0 0 0 1.423 1.423l1.183.394-1.183.394a2.25 2.25 0 0 0-1.423 1.423Z" /></svg>`;

    const senderName = role === 'user' ? 'OPERATOR' : 'NEXUS';
    const timeStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

    let sourcesHTML = '';
    if (sources && sources.length > 0) {
        sourcesHTML = `
            <div class="sources-section">
                <div class="sources-label">Sources</div>
                <div class="sources-list">
                    ${sources.map(s => `
                        <span class="source-chip">
                            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19.5 14.25v-2.625a3.375 3.375 0 0 0-3.375-3.375h-1.5A1.125 1.125 0 0 1 13.5 7.125v-1.5a3.375 3.375 0 0 0-3.375-3.375H8.25m0 12.75h7.5m-7.5 3H12M10.5 2.25H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 0 0-9-9Z" />
                            </svg>
                            ${s.disease || s.pdd || 'Clinical Note'}
                        </span>
                    `).join('')}
                </div>
            </div>
        `;
    }

    const formattedContent = formatMessage(content);

    messageEl.innerHTML = `
        <div class="message-avatar">${avatarIcon}</div>
        <div class="message-content">
            <div class="message-header">
                <span class="message-sender">${senderName}</span>
                <span class="message-time">${timeStr}</span>
            </div>
            <div class="message-bubble">${formattedContent}</div>
            ${sourcesHTML}
            ${role === 'assistant' ? `
                <div class="message-actions">
                    <button class="action-btn" onclick="copyMessage('${messageId}')" title="Copy">
                        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15.75 17.25v3.375c0 .621-.504 1.125-1.125 1.125h-9.75a1.125 1.125 0 0 1-1.125-1.125V7.875c0-.621.504-1.125 1.125-1.125H6.75a9.06 9.06 0 0 1 1.5.124m7.5 10.376h3.375c.621 0 1.125-.504 1.125-1.125V11.25c0-4.46-3.243-8.161-7.5-8.876a9.06 9.06 0 0 0-1.5-.124H9.375c-.621 0-1.125.504-1.125 1.125v3.5m7.5 10.375H9.375a1.125 1.125 0 0 1-1.125-1.125v-9.25m12 6.625v-1.875a3.375 3.375 0 0 0-3.375-3.375h-1.5a1.125 1.125 0 0 1-1.125-1.125v-1.5a3.375 3.375 0 0 0-3.375-3.375H9.75" />
                        </svg>
                    </button>
                    <button class="action-btn" onclick="regenerateMessage('${messageId}')" title="Regenerate">
                        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16.023 9.348h4.992v-.001M2.985 19.644v-4.992m0 0h4.992m-4.993 0 3.181 3.183a8.25 8.25 0 0 0 13.803-3.7M4.031 9.865a8.25 8.25 0 0 1 13.803-3.7l3.181 3.182m0-4.991v4.99" />
                        </svg>
                    </button>
                </div>
            ` : ''}
        </div>
    `;

    messagesWrapper.appendChild(messageEl);
    scrollToBottom();
}

function formatMessage(content) {
    // Convert markdown-like syntax to HTML
    let formatted = content
        // Code blocks
        .replace(/```(\w+)?\n([\s\S]*?)```/g, '<pre><code>$2</code></pre>')
        // Inline code
        .replace(/`([^`]+)`/g, '<code>$1</code>')
        // Bold
        .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
        // Italic
        .replace(/\*([^*]+)\*/g, '<em>$1</em>')
        // Line breaks
        .replace(/\n/g, '<br>');
    
    return formatted;
}

function showTypingIndicator() {
    const id = 'typing-' + Date.now();
    const typingEl = document.createElement('div');
    typingEl.className = 'message assistant';
    typingEl.id = id;
    
    typingEl.innerHTML = `
        <div class="message-avatar">
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.813 15.904 9 18.75l-.813-2.846a4.5 4.5 0 0 0-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 0 0 3.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 0 0 3.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 0 0-3.09 3.09ZM18.259 8.715 18 9.75l-.259-1.035a3.375 3.375 0 0 0-2.455-2.456L14.25 6l1.036-.259a3.375 3.375 0 0 0 2.455-2.456L18 2.25l.259 1.035a3.375 3.375 0 0 0 2.456 2.456L21.75 6l-1.035.259a3.375 3.375 0 0 0-2.456 2.456ZM16.894 20.567 16.5 21.75l-.394-1.183a2.25 2.25 0 0 0-1.423-1.423L13.5 18.75l1.183-.394a2.25 2.25 0 0 0 1.423-1.423l.394-1.183.394 1.183a2.25 2.25 0 0 0 1.423 1.423l1.183.394-1.183.394a2.25 2.25 0 0 0-1.423 1.423Z" />
            </svg>
        </div>
        <div class="message-content">
            <div class="message-header">
                <span class="message-sender">NEXUS</span>
            </div>
            <div class="typing-indicator">
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
            </div>
        </div>
    `;
    
    messagesWrapper.appendChild(typingEl);
    scrollToBottom();
    return id;
}

function removeTypingIndicator(id) {
    const el = document.getElementById(id);
    if (el) {
        el.remove();
    }
}

function scrollToBottom() {
    messagesContainer.scrollTo({
        top: messagesContainer.scrollHeight,
        behavior: 'smooth'
    });
}

// ═══════════════ MESSAGE ACTIONS ═══════════════
function copyMessage(messageId) {
    const message = state.messages.find(m => m.id === parseInt(messageId));
    if (message) {
        navigator.clipboard.writeText(message.content);
        // Could add a toast notification here
    }
}

function regenerateMessage(messageId) {
    // Find the previous user message and resend
    const msgIndex = state.messages.findIndex(m => m.id === parseInt(messageId));
    if (msgIndex > 0) {
        const userMessage = state.messages[msgIndex - 1];
        if (userMessage.role === 'user') {
            // Remove the assistant message
            document.getElementById(`msg-${messageId}`)?.remove();
            state.messages = state.messages.filter(m => m.id !== parseInt(messageId));
            
            // Resend
            messageInput.value = userMessage.content;
            sendMessage();
        }
    }
}

// ═══════════════ CHAT HISTORY ═══════════════
function startNewChat() {
    state.messages = [];
    state.currentChatId = Date.now();
    
    // Clear messages
    messagesWrapper.innerHTML = '';
    
    // Show welcome state
    messagesWrapper.innerHTML = `
        <div class="welcome-state" id="welcomeState">
            <div class="welcome-icon"></div>
            <h1 class="welcome-title">Neural Interface<span>NEXUS</span></h1>
            <p class="welcome-subtitle">
                Advanced clinical intelligence system with neural-semantic reasoning. 
                Query medical knowledge bases, analyze symptoms, and explore diagnostic pathways.
            </p>
            <div class="suggestions-grid">
                <div class="suggestion-card" onclick="useSuggestion('What are the diagnostic criteria for Heart Failure?')">
                    <div class="suggestion-icon">
                        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 8.25c0-2.485-2.099-4.5-4.688-4.5-1.935 0-3.597 1.126-4.312 2.733-.715-1.607-2.377-2.733-4.313-2.733C5.1 3.75 3 5.765 3 8.25c0 7.22 9 12 9 12s9-4.78 9-12Z" />
                        </svg>
                    </div>
                    <span class="suggestion-text">Scan: Heart Failure diagnostic matrix</span>
                </div>
                <div class="suggestion-card" onclick="useSuggestion('Explain the symptoms of COPD exacerbation')">
                    <div class="suggestion-icon">
                        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 18v-5.25m0 0a6.01 6.01 0 0 0 1.5-.189m-1.5.189a6.01 6.01 0 0 1-1.5-.189m3.75 7.478a12.06 12.06 0 0 1-4.5 0m3.75 2.383a14.406 14.406 0 0 1-3 0M14.25 18v-.192c0-.983.658-1.823 1.508-2.316a7.5 7.5 0 1 0-7.517 0c.85.493 1.509 1.333 1.509 2.316V18" />
                        </svg>
                    </div>
                    <span class="suggestion-text">Analyze: COPD exacerbation symptom map</span>
                </div>
                <div class="suggestion-card" onclick="useSuggestion('How to differentiate between types of stroke?')">
                    <div class="suggestion-icon">
                        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.879 7.519c1.171-1.025 3.071-1.025 4.242 0 1.172 1.025 1.172 2.687 0 3.712-.203.179-.43.326-.67.442-.745.361-1.45.999-1.45 1.827v.75M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Zm-9 5.25h.008v.008H12v-.008Z" />
                        </svg>
                    </div>
                    <span class="suggestion-text">Diff: Stroke type classification</span>
                </div>
                <div class="suggestion-card" onclick="useSuggestion('What are signs of diabetic ketoacidosis?')">
                    <div class="suggestion-icon">
                        <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.75 3.104v5.714a2.25 2.25 0 0 1-.659 1.591L5 14.5M9.75 3.104c-.251.023-.501.05-.75.082m.75-.082a24.301 24.301 0 0 1 4.5 0m0 0v5.714c0 .597.237 1.17.659 1.591L19.8 15.3M14.25 3.104c.251.023.501.05.75.082M19.8 15.3l-1.57.393A9.065 9.065 0 0 1 12 15a9.065 9.065 0 0 0-6.23-.693L5 14.5m14.8.8 1.402 1.402c1.232 1.232.65 3.318-1.067 3.611A48.309 48.309 0 0 1 12 21c-2.773 0-5.491-.235-8.135-.687-1.718-.293-2.3-2.379-1.067-3.61L5 14.5" />
                        </svg>
                    </div>
                    <span class="suggestion-text">Query: DKA indicator signals</span>
                </div>
            </div>
        </div>
    `;
    
    messageInput.focus();
}

function saveChatToHistory(firstMessage) {
    if (!state.currentChatId) {
        state.currentChatId = Date.now();
    }
    
    const existingIndex = state.chatHistory.findIndex(c => c.id === state.currentChatId);
    
    if (existingIndex === -1) {
        state.chatHistory.unshift({
            id: state.currentChatId,
            title: firstMessage.substring(0, 40) + (firstMessage.length > 40 ? '...' : ''),
            timestamp: Date.now()
        });
        
        // Keep only last 20 chats
        if (state.chatHistory.length > 20) {
            state.chatHistory = state.chatHistory.slice(0, 20);
        }
        
        localStorage.setItem('nexus-history', JSON.stringify(state.chatHistory));
        renderChatHistory();
    }
}

function loadChatHistory() {
    try {
        const saved = localStorage.getItem('nexus-history');
        if (saved) {
            state.chatHistory = JSON.parse(saved);
            renderChatHistory();
        }
    } catch (e) {
        console.error('Error loading chat history:', e);
    }
}

function renderChatHistory() {
    historyList.innerHTML = state.chatHistory.map(chat => `
        <div class="history-item ${chat.id === state.currentChatId ? 'active' : ''}" onclick="loadChat(${chat.id})">
            <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7.5 8.25h9m-9 3H12m-9.75 1.51c0 1.6 1.123 2.994 2.707 3.227 1.129.166 2.27.293 3.423.379.35.026.67.21.865.501L12 21l2.755-4.133a1.14 1.14 0 0 1 .865-.501 48.172 48.172 0 0 0 3.423-.379c1.584-.233 2.707-1.626 2.707-3.228V6.741c0-1.602-1.123-2.995-2.707-3.228A48.394 48.394 0 0 0 12 3c-2.392 0-4.744.175-7.043.513C3.373 3.746 2.25 5.14 2.25 6.741v6.018Z" />
            </svg>
            ${chat.title}
        </div>
    `).join('');
}

function loadChat(chatId) {
    // In a real app, you'd load messages from storage
    state.currentChatId = chatId;
    renderChatHistory();
}
