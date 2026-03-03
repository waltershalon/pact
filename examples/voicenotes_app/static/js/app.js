// app.js - VoiceNotes Frontend

const API_ENDPOINT = '/api/extract_voicenotes';

// DOM Elements
const form = document.getElementById('voicenotesForm');
const transcriptInput = document.getElementById('transcript');
const loadingSpinner = document.getElementById('loading');
const resultsContainer = document.getElementById('results');
const errorContainer = document.getElementById('error');

// Category icons mapping
const CATEGORY_ICONS = {
  'decision': '✓',
  'question': '?',
  'risk': '⚠',
  'idea': '💡',
  'followup': '↻',
  'note': '📝',
  'default': '•'
};

// Priority icons
const PRIORITY_ICONS = {
  'high': '🔴',
  'medium': '🟡',
  'low': '🟢',
  'none': '⚪'
};

// Conversation type icons
const CONVERSATION_ICONS = {
  'personal': '🗣️',
  'meeting': '👥',
  'client_session': '📋',
  'default': '💬'
};

// Initialize app
document.addEventListener('DOMContentLoaded', () => {
  form.addEventListener('submit', handleSubmit);
});

// Main form submit handler
async function handleSubmit(e) {
  e.preventDefault();
  
  const transcript = transcriptInput.value.trim();
  
  // Validate input
  if (!transcript) {
    showError('Please enter a transcript to analyze.');
    return;
  }
  
  // Reset UI
  hideError();
  hideResults();
  showLoading();
  
  try {
    const response = await fetch(API_ENDPOINT, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({ transcript })
    });
    
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.error || `Server error: ${response.status}`);
    }
    
    const data = await response.json();
    
    hideLoading();
    renderResults(data);
    showResults();
    
  } catch (error) {
    hideLoading();
    showError(`Failed to process transcript: ${error.message}`);
    console.error('API Error:', error);
  }
}

// Render all results
function renderResults(data) {
  resultsContainer.innerHTML = '';
  
  // Conversation Type Section
  if (data.conversation_type) {
    const conversationSection = createConversationTypeSection(data.conversation_type);
    resultsContainer.appendChild(conversationSection);
  }
  
  // Summary Section
  if (data.summary) {
    const summarySection = createSummarySection(data.summary);
    resultsContainer.appendChild(summarySection);
  }
  
  // Tasks Section
  if (data.tasks && data.tasks.length > 0) {
    const tasksSection = createTasksSection(data.tasks);
    resultsContainer.appendChild(tasksSection);
  }
  
  // Insights Section
  if (data.insights && data.insights.length > 0) {
    const insightsSection = createInsightsSection(data.insights);
    resultsContainer.appendChild(insightsSection);
  }
  
  // Handle empty results
  if (!data.tasks?.length && !data.insights?.length) {
    const emptyMessage = document.createElement('div');
    emptyMessage.className = 'empty-message';
    emptyMessage.innerHTML = '<p>📭 No actionable items or insights found in this transcript.</p>';
    resultsContainer.appendChild(emptyMessage);
  }
}

// Create Conversation Type section
function createConversationTypeSection(conversationType) {
  const section = document.createElement('div');
  section.className = 'result-section conversation-type-section';
  
  const icon = CONVERSATION_ICONS[conversationType.detected_type] || CONVERSATION_ICONS.default;
  
  section.innerHTML = `
    <h2>${icon} Conversation Type</h2>
    <div class="conversation-meta">
      <span class="meta-badge type-badge">${escapeHtml(conversationType.detected_type)}</span>
      <span class="meta-badge">👤 ${escapeHtml(conversationType.speaker_count)} speaker(s)</span>
      <span class="meta-badge">📊 ${escapeHtml(conversationType.formality)} formality</span>
    </div>
  `;
  
  return section;
}

// Create Summary section
function createSummarySection(summary) {
  const section = document.createElement('div');
  section.className = 'result-section summary-section';
  
  section.innerHTML = `
    <h2>📝 Summary</h2>
    <div class="summary-text">${escapeHtml(summary)}</div>
  `;
  
  return section;
}

// Create Tasks section
function createTasksSection(tasks) {
  const section = document.createElement('div');
  section.className = 'result-section tasks-section';
  
  section.innerHTML = `
    <h2>✅ Action Items <span class="count-badge">${tasks.length}</span></h2>
    <div class="cards-container"></div>
  `;
  
  const container = section.querySelector('.cards-container');
  
  tasks.forEach(task => {
    const card = createTaskCard(task);
    container.appendChild(card);
  });
  
  return section;
}

// Create individual task card
function createTaskCard(task) {
  const card = document.createElement('div');
  card.className = 'card task-card';
  
  const priorityIcon = PRIORITY_ICONS[task.priority?.toLowerCase()] || PRIORITY_ICONS.none;
  
  card.innerHTML = `
    <div class="card-header">
      <h3>${escapeHtml(task.title)}</h3>
      <span class="priority-badge priority-${task.priority?.toLowerCase() || 'none'}">
        ${priorityIcon} ${escapeHtml(task.priority || 'none')}
      </span>
    </div>
    <div class="card-body">
      <div class="card-field">
        <span class="field-label">👤 Assignee:</span>
        <span class="field-value">${escapeHtml(task.assignee)}</span>
      </div>
      <div class="card-field">
        <span class="field-label">📅 Deadline:</span>
        <span class="field-value">${escapeHtml(task.deadline)}</span>
      </div>
      ${task.source_quote ? `
        <div class="card-field source-quote">
          <span class="field-label">💬 Source:</span>
          <span class="field-value quote">"${escapeHtml(task.source_quote)}"</span>
        </div>
      ` : ''}
    </div>
  `;
  
  return card;
}

// Create Insights section
function createInsightsSection(insights) {
  const section = document.createElement('div');
  section.className = 'result-section insights-section';
  
  section.innerHTML = `
    <h2>💡 Key Insights <span class="count-badge">${insights.length}</span></h2>
    <div class="cards-container"></div>
  `;
  
  const container = section.querySelector('.cards-container');
  
  insights.forEach(insight => {
    const card = createInsightCard(insight);
    container.appendChild(card);
  });
  
  return section;
}

// Create individual insight card
function createInsightCard(insight) {
  const card = document.createElement('div');
  card.className = 'card insight-card';
  
  const categoryLower = insight.category?.toLowerCase() || 'default';
  const categoryIcon = CATEGORY_ICONS[categoryLower] || CATEGORY_ICONS.default;
  
  card.innerHTML = `
    <div class="card-header">
      <span class="category-badge category-${categoryLower}">
        ${categoryIcon} ${escapeHtml(insight.category)}
      </span>
      <span class="confidence-badge confidence-${insight.confidence?.toLowerCase() || 'medium'}">
        ${escapeHtml(insight.confidence || 'medium')} confidence
      </span>
    </div>
    <div class="card-body">
      <p class="insight-summary">${escapeHtml(insight.summary)}</p>
      ${insight.source_quote ? `
        <div class="card-field source-quote">
          <span class="field-label">💬 Source:</span>
          <span class="field-value quote">"${escapeHtml(insight.source_quote)}"</span>
        </div>
      ` : ''}
    </div>
  `;
  
  return card;
}

// UI Helper Functions
function showLoading() {
  loadingSpinner.style.display = 'flex';
  loadingSpinner.classList.add('show');
}

function hideLoading() {
  loadingSpinner.classList.remove('show');
  setTimeout(() => {
    loadingSpinner.style.display = 'none';
  }, 300);
}

function showResults() {
  resultsContainer.style.display = 'block';
  setTimeout(() => {
    resultsContainer.classList.add('show');
  }, 10);
}

function hideResults() {
  resultsContainer.classList.remove('show');
  setTimeout(() => {
    resultsContainer.style.display = 'none';
  }, 300);
}

function showError(message) {
  errorContainer.textContent = message;
  errorContainer.style.display = 'block';
  errorContainer.classList.add('show');
}

function hideError() {
  errorContainer.classList.remove('show');
  setTimeout(() => {
    errorContainer.style.display = 'none';
    errorContainer.textContent = '';
  }, 300);
}

// Utility function to escape HTML
function escapeHtml(text) {
  if (!text) return '';
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}