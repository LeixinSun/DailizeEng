// DOM Elements
const mainInput = document.getElementById('mainInput');
const sendBtn = document.getElementById('sendBtn');
const historyList = document.getElementById('historyList');
const historySearch = document.getElementById('historySearch');
const messagesArea = document.getElementById('messagesArea');
const welcomeScreen = document.getElementById('welcomeScreen');
const loader = document.getElementById('loader');
const chatContainer = document.getElementById('chatContainer');
const currentModeSpan = document.getElementById('currentMode');

// Mode buttons
const modeBtns = document.querySelectorAll('.mode-btn');
const quickLearn = document.getElementById('quickLearn');
const quickSimple = document.getElementById('quickSimple');
const quickRandom = document.getElementById('quickRandom');

// Sidebar
const newChatBtn = document.getElementById('newChatBtn');
const settingsBtn = document.getElementById('settingsBtn');

// Settings Modal
const settingsModal = document.getElementById('settingsModal');
const settingsBackdrop = document.getElementById('settingsBackdrop');
const closeSettingsBtn = document.getElementById('closeSettingsBtn');
const serviceSelect = document.getElementById('serviceSelect');
const saveConfigBtn = document.getElementById('saveConfigBtn');
const deleteServiceBtn = document.getElementById('deleteServiceBtn');
const downloadBtn = document.getElementById('downloadBtn');
const addServiceBtn = document.getElementById('addServiceBtn');
const newServiceName = document.getElementById('newServiceName');
const newBaseUrl = document.getElementById('newBaseUrl');
const newApiKey = document.getElementById('newApiKey');
const newModel = document.getElementById('newModel');

// State
let currentWord = null;
let currentMode = 'learn'; // 'learn' or 'simple'
let allHistoryFiles = [];
let isLoading = false;

// Speaker name mapping
const SPEAKER_NAMES = {
    'speaker1': { name: 'Teacher', class: 'speaker-teacher' },
    'speaker2': { name: 'Student A', class: 'speaker-student-a' },
    'speaker3': { name: 'Student B', class: 'speaker-student-b' },
    'speaker4': { name: 'Summary', class: 'speaker-summary' },
    'asker': { name: 'You', class: 'speaker-you' }
};

// API Helper
async function apiCall(endpoint, method = 'GET', body = null) {
    const options = {
        method,
        headers: { 'Content-Type': 'application/json' }
    };
    if (body) {
        options.body = JSON.stringify(body);
    }
    const res = await fetch(endpoint, options);
    if (!res.ok) {
        const text = await res.text();
        throw new Error(text || res.statusText);
    }
    return res.json();
}

// UI State Management
function setLoading(loading) {
    isLoading = loading;
    loader.classList.toggle('active', loading);
    sendBtn.disabled = loading;
    mainInput.disabled = loading;
}

function showWelcome() {
    welcomeScreen.style.display = 'flex';
    messagesArea.classList.remove('active');
    currentWord = null;
    updateHistoryActive();
}

function showMessages() {
    welcomeScreen.style.display = 'none';
    messagesArea.classList.add('active');
}

function updateModeDisplay() {
    modeBtns.forEach(btn => {
        btn.classList.toggle('active', btn.dataset.mode === currentMode);
    });
    currentModeSpan.textContent = currentMode === 'learn' ? 'Learn Mode' : 'Simple Mode';
    mainInput.placeholder = currentMode === 'learn'
        ? 'Enter a word to learn...'
        : 'Enter a word to understand deeply...';
}

function updateHistoryActive() {
    document.querySelectorAll('.history-item').forEach(item => {
        const isActive = item.dataset.word === currentWord && item.dataset.mode === currentMode;
        item.classList.toggle('active', isActive);
    });
}

// Message Rendering
function parseDialogueLine(line) {
    const match = line.match(/^\[(speaker\d+|asker)\]/i);
    if (match) {
        const role = match[1].toLowerCase();
        const speaker = SPEAKER_NAMES[role] || { name: role, class: '' };
        const content = line.replace(/^\[(speaker\d+|asker)\]:?\s*/i, '');
        return { speaker, content, isDialogue: true };
    }
    return { content: line, isDialogue: false };
}

function renderMessages(messages) {
    messagesArea.innerHTML = '';

    if (!messages || messages.length === 0) {
        showWelcome();
        return;
    }

    showMessages();

    messages.forEach(msg => {
        if (msg.role === 'system') return;

        // Skip setup prompts
        if (msg.role === 'user') {
            const content = msg.content.trim();
            if (content.startsWith('Generate the initial dialogue') ||
                content.startsWith('Generate an educational dialogue') ||
                content.includes('Reference Style:')) {
                return;
            }
        }

        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${msg.role}`;

        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';

        if (msg.role === 'assistant') {
            // Parse dialogue lines
            const lines = msg.content.split('\n');
            let currentBlock = null;

            lines.forEach(line => {
                if (!line.trim()) {
                    if (currentBlock) {
                        contentDiv.appendChild(currentBlock);
                        currentBlock = null;
                    }
                    return;
                }

                const parsed = parseDialogueLine(line);

                if (parsed.isDialogue) {
                    if (currentBlock) {
                        contentDiv.appendChild(currentBlock);
                    }
                    currentBlock = document.createElement('div');
                    currentBlock.style.marginBottom = '12px';

                    const tag = document.createElement('span');
                    tag.className = `speaker-tag ${parsed.speaker.class}`;
                    tag.textContent = parsed.speaker.name;
                    currentBlock.appendChild(tag);

                    const text = document.createElement('div');
                    text.textContent = parsed.content;
                    currentBlock.appendChild(text);
                } else {
                    if (!currentBlock) {
                        currentBlock = document.createElement('div');
                        currentBlock.style.marginBottom = '12px';
                    }
                    const text = document.createElement('div');
                    text.textContent = line;
                    currentBlock.appendChild(text);
                }
            });

            if (currentBlock) {
                contentDiv.appendChild(currentBlock);
            }
        } else {
            // User message
            let displayContent = msg.content;
            if (displayContent.startsWith('[Asker]:')) {
                displayContent = displayContent.replace('[Asker]:', '').trim();
            }
            contentDiv.textContent = displayContent;
        }

        messageDiv.appendChild(contentDiv);
        messagesArea.appendChild(messageDiv);
    });

    // Scroll to bottom
    chatContainer.scrollTop = chatContainer.scrollHeight;
}

// History Management
let allHistoryWithMode = [];

async function loadHistoryList() {
    try {
        const data = await apiCall('/api/history?mode=all');
        allHistoryFiles = data.files;
        allHistoryWithMode = data.files_with_mode || [];
        renderHistoryList(allHistoryWithMode);
    } catch (e) {
        console.error('Failed to load history:', e);
    }
}

function renderHistoryList(items) {
    historyList.innerHTML = '';
    items.forEach(item => {
        const word = typeof item === 'string' ? item : item.word;
        const mode = typeof item === 'string' ? 'learn' : item.mode;

        const li = document.createElement('li');
        li.className = 'history-item';
        li.dataset.word = word;
        li.dataset.mode = mode;

        // Add mode indicator
        const modeIcon = mode === 'simple' ? '💡' : '📚';
        li.textContent = `${modeIcon} ${word}`;

        li.onclick = () => loadSession(word, mode);
        if (word === currentWord && mode === currentMode) {
            li.classList.add('active');
        }
        historyList.appendChild(li);
    });
}

function filterHistory(query) {
    const filtered = allHistoryWithMode.filter(item => {
        const word = typeof item === 'string' ? item : item.word;
        return word.toLowerCase().includes(query.toLowerCase());
    });
    renderHistoryList(filtered);
}

// Session Management
async function startSession(word, mode = 'learn') {
    if (!word || isLoading) return;

    setLoading(true);
    currentWord = word;
    currentMode = mode;
    updateModeDisplay();
    mainInput.value = '';

    try {
        let data;
        if (mode === 'simple') {
            data = await apiCall('/api/simple/start', 'POST', { word });
        } else {
            data = await apiCall('/api/chat/start', 'POST', { word });
        }
        renderMessages(data.messages);
        loadHistoryList();
        updateHistoryActive();
    } catch (e) {
        alert('Error: ' + e.message);
        showWelcome();
    } finally {
        setLoading(false);
        mainInput.focus();
    }
}

async function loadSession(word, mode = 'learn') {
    if (!word || isLoading) return;

    setLoading(true);
    currentWord = word;
    currentMode = mode;
    updateModeDisplay();

    try {
        const data = await apiCall(`/api/history/${word}?mode=${mode}`);
        if (data.mode) {
            currentMode = data.mode;
            updateModeDisplay();
        }
        renderMessages(data.messages);
        updateHistoryActive();
    } catch (e) {
        alert('Error: ' + e.message);
    } finally {
        setLoading(false);
    }
}

async function sendMessage() {
    const text = mainInput.value.trim();
    if (!text || isLoading) return;

    // If no current session, start a new one
    if (!currentWord) {
        startSession(text, currentMode);
        return;
    }

    setLoading(true);
    mainInput.value = '';

    try {
        const data = await apiCall('/api/chat/message', 'POST', {
            word: currentWord,
            message: text,
            mode: currentMode
        });
        renderMessages(data.messages);
    } catch (e) {
        alert('Error: ' + e.message);
    } finally {
        setLoading(false);
        mainInput.focus();
    }
}

async function startRandom() {
    if (isLoading) return;

    setLoading(true);
    showMessages();
    messagesArea.innerHTML = '<div style="text-align:center;color:var(--text-secondary);padding:40px;">Selecting a word for you...</div>';

    try {
        const data = await apiCall('/api/random', 'POST', {});
        currentWord = data.word;
        currentMode = 'learn';
        updateModeDisplay();
        renderMessages(data.messages);
        loadHistoryList();
        updateHistoryActive();
    } catch (e) {
        alert('Error: ' + e.message);
        showWelcome();
    } finally {
        setLoading(false);
    }
}

// Settings
async function loadConfig() {
    try {
        const data = await apiCall('/api/config');
        serviceSelect.innerHTML = '';
        data.services.forEach(s => {
            const opt = document.createElement('option');
            opt.value = s;
            opt.textContent = s;
            if (s === data.active_service) opt.selected = true;
            serviceSelect.appendChild(opt);
        });
    } catch (e) {
        alert('Failed to load config: ' + e.message);
    }
}

function openSettings() {
    settingsModal.classList.add('active');
    loadConfig();
}

function closeSettings() {
    settingsModal.classList.remove('active');
}

async function saveConfig() {
    try {
        await apiCall('/api/config', 'POST', { service: serviceSelect.value });
        alert('Settings saved!');
    } catch (e) {
        alert('Error: ' + e.message);
    }
}

async function addService() {
    const name = newServiceName.value.trim();
    const baseUrl = newBaseUrl.value.trim();
    const apiKey = newApiKey.value.trim();
    const model = newModel.value.trim();

    if (!name || !baseUrl || !apiKey || !model) {
        alert('All fields are required.');
        return;
    }

    try {
        await apiCall('/api/config/add', 'POST', {
            name,
            base_url: baseUrl,
            api_key: apiKey,
            model
        });
        alert('Service added!');
        newServiceName.value = '';
        newBaseUrl.value = '';
        newApiKey.value = '';
        newModel.value = '';
        loadConfig();
    } catch (e) {
        alert('Error: ' + e.message);
    }
}

async function deleteService() {
    const selected = serviceSelect.value;
    if (!selected) return;

    if (!confirm(`Delete service "${selected}"?`)) return;

    try {
        await apiCall('/api/config/delete', 'POST', { name: selected });
        alert('Service deleted!');
        loadConfig();
    } catch (e) {
        alert('Error: ' + e.message);
    }
}

async function downloadWords() {
    try {
        const data = await apiCall('/api/history/export');
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'english_dailize_words.json';
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
    } catch (e) {
        alert('Download failed: ' + e.message);
    }
}

// Event Listeners
sendBtn.onclick = sendMessage;

mainInput.onkeypress = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
};

historySearch.oninput = (e) => {
    filterHistory(e.target.value);
};

modeBtns.forEach(btn => {
    btn.onclick = () => {
        currentMode = btn.dataset.mode;
        updateModeDisplay();
    };
});

quickLearn.onclick = () => {
    currentMode = 'learn';
    updateModeDisplay();
    mainInput.focus();
};

quickSimple.onclick = () => {
    currentMode = 'simple';
    updateModeDisplay();
    mainInput.focus();
};

quickRandom.onclick = startRandom;

newChatBtn.onclick = () => {
    showWelcome();
    mainInput.value = '';
    mainInput.focus();
};

settingsBtn.onclick = openSettings;
settingsBackdrop.onclick = closeSettings;
closeSettingsBtn.onclick = closeSettings;
saveConfigBtn.onclick = saveConfig;
addServiceBtn.onclick = addService;
deleteServiceBtn.onclick = deleteService;
downloadBtn.onclick = downloadWords;

// Keyboard shortcut to close modal
document.onkeydown = (e) => {
    if (e.key === 'Escape' && settingsModal.classList.contains('active')) {
        closeSettings();
    }
};

// Initialize
loadHistoryList();
updateModeDisplay();
mainInput.focus();

// Sidebar Resize
const sidebar = document.getElementById('sidebar');
const resizeHandle = document.getElementById('resizeHandle');

let isResizing = false;

resizeHandle.addEventListener('mousedown', (e) => {
    isResizing = true;
    resizeHandle.classList.add('active');
    document.body.style.cursor = 'col-resize';
    document.body.style.userSelect = 'none';
});

document.addEventListener('mousemove', (e) => {
    if (!isResizing) return;

    const newWidth = e.clientX;
    if (newWidth >= 200 && newWidth <= 400) {
        sidebar.style.width = newWidth + 'px';
        localStorage.setItem('sidebarWidth', newWidth);
    }
});

document.addEventListener('mouseup', () => {
    if (isResizing) {
        isResizing = false;
        resizeHandle.classList.remove('active');
        document.body.style.cursor = '';
        document.body.style.userSelect = '';
    }
});

// Restore sidebar width from localStorage
const savedWidth = localStorage.getItem('sidebarWidth');
if (savedWidth) {
    sidebar.style.width = savedWidth + 'px';
}
