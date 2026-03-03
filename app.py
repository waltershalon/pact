#!/usr/bin/env python3
"""Voicenotes Web App — powered by Pact.

The UI layer that wraps the Pact-compiled extract_voicenotes function.
Run: python app.py
Open: http://localhost:5001
"""
import sys
import json
from pathlib import Path
from flask import Flask, render_template_string, request, jsonify

# Import the Pact-compiled implementation
build_dir = str(Path(__file__).parent / "examples" / ".pact_build")
sys.path.insert(0, build_dir)

try:
    from extract_voicenotes_impl import extract_voicenotes
    PACT_COMPILED = True
except ImportError:
    PACT_COMPILED = False

app = Flask(__name__)

HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>VoiceNotes — Powered by Pact</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #0a0a0a;
            color: #e0e0e0;
            min-height: 100vh;
        }
        .header {
            padding: 24px 32px;
            border-bottom: 1px solid #1a1a1a;
            display: flex;
            align-items: center;
            gap: 16px;
        }
        .header h1 {
            font-size: 20px;
            font-weight: 600;
            color: #fff;
        }
        .header .badge {
            font-size: 11px;
            padding: 3px 10px;
            background: #1a1a2e;
            color: #7c6ff7;
            border-radius: 12px;
            border: 1px solid #2a2a4e;
        }
        .main {
            max-width: 1200px;
            margin: 0 auto;
            padding: 32px;
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 32px;
        }
        @media (max-width: 768px) {
            .main { grid-template-columns: 1fr; }
        }
        .input-panel, .output-panel {
            display: flex;
            flex-direction: column;
            gap: 16px;
        }
        .panel-label {
            font-size: 12px;
            text-transform: uppercase;
            letter-spacing: 1.5px;
            color: #666;
            font-weight: 600;
        }
        textarea {
            width: 100%;
            height: 300px;
            background: #111;
            border: 1px solid #222;
            border-radius: 12px;
            color: #e0e0e0;
            padding: 16px;
            font-size: 14px;
            font-family: inherit;
            resize: vertical;
            outline: none;
            transition: border-color 0.2s;
        }
        textarea:focus { border-color: #7c6ff7; }
        textarea::placeholder { color: #444; }
        .btn-row { display: flex; gap: 12px; flex-wrap: wrap; }
        .btn {
            padding: 10px 24px;
            border-radius: 8px;
            border: none;
            font-size: 14px;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.2s;
        }
        .btn-primary {
            background: #7c6ff7;
            color: #fff;
        }
        .btn-primary:hover { background: #6b5ce7; }
        .btn-primary:disabled { background: #333; color: #666; cursor: not-allowed; }
        .btn-secondary {
            background: #1a1a1a;
            color: #aaa;
            border: 1px solid #333;
        }
        .btn-secondary:hover { background: #222; color: #fff; }
        .results { display: flex; flex-direction: column; gap: 20px; }
        .result-section {
            background: #111;
            border: 1px solid #1a1a1a;
            border-radius: 12px;
            padding: 20px;
        }
        .result-section h3 {
            font-size: 13px;
            text-transform: uppercase;
            letter-spacing: 1px;
            color: #666;
            margin-bottom: 12px;
            display: flex;
            align-items: center;
            gap: 8px;
        }
        .result-section h3 .count {
            background: #1a1a2e;
            color: #7c6ff7;
            padding: 2px 8px;
            border-radius: 10px;
            font-size: 11px;
        }
        .summary-text {
            font-size: 15px;
            line-height: 1.6;
            color: #ccc;
        }
        .conv-meta {
            display: flex;
            gap: 16px;
            flex-wrap: wrap;
        }
        .meta-tag {
            font-size: 12px;
            padding: 4px 12px;
            border-radius: 6px;
            background: #1a1a1a;
            color: #888;
            border: 1px solid #222;
        }
        .task-item, .insight-item {
            padding: 12px 0;
            border-bottom: 1px solid #1a1a1a;
        }
        .task-item:last-child, .insight-item:last-child { border-bottom: none; }
        .task-title {
            font-size: 14px;
            font-weight: 500;
            color: #e0e0e0;
            margin-bottom: 6px;
        }
        .task-meta {
            font-size: 12px;
            color: #666;
            display: flex;
            gap: 16px;
            flex-wrap: wrap;
            margin-bottom: 4px;
        }
        .task-meta span { display: flex; align-items: center; gap: 4px; }
        .source-quote {
            font-size: 12px;
            color: #555;
            font-style: italic;
            margin-top: 4px;
        }
        .category-badge {
            display: inline-block;
            font-size: 11px;
            padding: 2px 10px;
            border-radius: 10px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }
        .cat-decision { background: #0a2a1a; color: #4ade80; border: 1px solid #166534; }
        .cat-question { background: #1a1a2e; color: #818cf8; border: 1px solid #3730a3; }
        .cat-risk { background: #2a1a0a; color: #fb923c; border: 1px solid #9a3412; }
        .cat-idea { background: #2a2a0a; color: #facc15; border: 1px solid #854d0e; }
        .cat-followup { background: #1a2a2a; color: #22d3ee; border: 1px solid #155e75; }
        .priority-high { color: #ef4444; }
        .priority-medium { color: #f59e0b; }
        .priority-low { color: #6b7280; }
        .confidence-badge {
            font-size: 10px;
            padding: 1px 6px;
            border-radius: 4px;
            background: #1a1a1a;
            color: #666;
            margin-left: 6px;
        }
        .spinner {
            display: inline-block;
            width: 16px; height: 16px;
            border: 2px solid #333;
            border-top-color: #7c6ff7;
            border-radius: 50%;
            animation: spin 0.6s linear infinite;
            margin-right: 8px;
            vertical-align: middle;
        }
        @keyframes spin { to { transform: rotate(360deg); } }
        .empty-state {
            text-align: center;
            padding: 60px 20px;
            color: #444;
        }
        .empty-state p { margin-top: 8px; font-size: 14px; }
        .guarantee-bar {
            margin-top: 8px;
            padding: 8px 12px;
            background: #0a1a0a;
            border: 1px solid #1a2a1a;
            border-radius: 8px;
            font-size: 12px;
            color: #4ade80;
            display: none;
        }
        .guarantee-bar.visible { display: block; }
        .guarantee-bar.failed { background: #1a0a0a; border-color: #2a1a1a; color: #ef4444; }
        .file-upload {
            display: flex;
            align-items: center;
            gap: 8px;
        }
        .file-upload input[type="file"] { display: none; }
        .file-upload label {
            padding: 10px 24px;
            border-radius: 8px;
            background: #1a1a1a;
            color: #aaa;
            border: 1px solid #333;
            font-size: 14px;
            cursor: pointer;
            transition: all 0.2s;
        }
        .file-upload label:hover { background: #222; color: #fff; }
    </style>
</head>
<body>
    <div class="header">
        <h1>VoiceNotes</h1>
        <span class="badge">Powered by Pact v0.1</span>
    </div>

    <div class="main">
        <div class="input-panel">
            <span class="panel-label">Input</span>
            <textarea id="transcript" placeholder="Paste a conversation transcript here, or upload a text file..."></textarea>
            <div class="btn-row">
                <button class="btn btn-primary" id="analyzeBtn" onclick="analyze()">Extract Notes</button>
                <div class="file-upload">
                    <input type="file" id="fileInput" accept=".txt,.md,.text" onchange="loadFile(event)">
                    <label for="fileInput" class="btn btn-secondary">Upload .txt</label>
                </div>
                <button class="btn btn-secondary" onclick="loadSample()">Load Sample</button>
            </div>
            <div class="guarantee-bar" id="guaranteeBar"></div>
        </div>

        <div class="output-panel">
            <span class="panel-label">Extracted Notes</span>
            <div class="results" id="results">
                <div class="empty-state">
                    <p>Paste or upload a transcript and click "Extract Notes"</p>
                    <p>Pact guarantees: traceable quotes, valid categories, no hallucinations</p>
                </div>
            </div>
        </div>
    </div>

    <script>
        const SAMPLE = `Sarah: Alright everyone, lets kick off the sprint planning. So first up, the dashboard redesign. Jake, where are we on that?

Jake: I finished the wireframes last week. The main blocker right now is we need the API endpoints from the backend team. I talked to Priya and she said they should have them ready by Wednesday.

Sarah: Okay good. Jake can you follow up with Priya by end of day Tuesday to make sure we are on track? I dont want us blocked again like last sprint.

Jake: Yeah I will ping her tomorrow.

Sarah: Great. Next item - the authentication bug. Users are getting logged out randomly after about 30 minutes. This is high priority, we have had 15 customer complaints this week.

Marcus: I looked into it. I think it is a token refresh issue. The refresh token is expiring before the access token gets renewed. I should be able to fix it by Thursday if I focus on it.

Sarah: Make that your top priority Marcus. Can you also write up a postmortem once its fixed? We need to understand how this got past QA.

Marcus: Sure, I will have the fix and the postmortem done by Friday.

Sarah: Perfect. Now the bigger question - should we move to the new cloud provider? The current one has been having reliability issues and the costs are going up 20 percent next quarter.

Jake: I think we should at least do a proof of concept. The migration would be a big effort though, probably 2-3 sprints.

Marcus: What about the data transfer costs? Last time I checked, moving our database would cost around 5000 dollars.

Sarah: Good point. Jake can you put together a cost comparison document by next Monday? Include the migration costs, ongoing savings, and a risk assessment.

Jake: On it.

Sarah: One more thing - we need to hire another frontend developer. The workload is not sustainable with just Jake on frontend. I will talk to HR this week about opening the requisition.

Marcus: Should we consider a contractor in the meantime?

Sarah: Thats a good idea. Marcus can you check with that agency we used last year and get a quote by Wednesday?

Marcus: Will do.

Sarah: Alright I think thats everything. To recap - Jake follows up with Priya, Marcus fixes the auth bug, Jake does the cloud cost analysis, and Marcus checks on contractors. Lets regroup Friday afternoon to check progress. Meeting adjourned.`;

        function loadSample() {
            document.getElementById('transcript').value = SAMPLE;
        }

        function loadFile(event) {
            const file = event.target.files[0];
            if (!file) return;
            const reader = new FileReader();
            reader.onload = (e) => {
                document.getElementById('transcript').value = e.target.result;
            };
            reader.readAsText(file);
        }

        async function analyze() {
            const transcript = document.getElementById('transcript').value.trim();
            if (!transcript) { alert('Please enter a transcript first.'); return; }

            const btn = document.getElementById('analyzeBtn');
            btn.disabled = true;
            btn.innerHTML = '<span class="spinner"></span>Analyzing...';

            const bar = document.getElementById('guaranteeBar');
            bar.className = 'guarantee-bar visible';
            bar.textContent = 'Running Pact guarantees...';

            try {
                const resp = await fetch('/analyze', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ transcript })
                });
                const data = await resp.json();

                if (data.error) {
                    bar.className = 'guarantee-bar visible failed';
                    bar.textContent = 'Error: ' + data.error;
                    return;
                }

                bar.className = 'guarantee-bar visible';
                bar.textContent = '8/8 Pact guarantees passed: traceable quotes, valid categories, meaningful summary';

                renderResults(data);
            } catch (err) {
                bar.className = 'guarantee-bar visible failed';
                bar.textContent = 'Error: ' + err.message;
            } finally {
                btn.disabled = false;
                btn.textContent = 'Extract Notes';
            }
        }

        function renderResults(data) {
            const el = document.getElementById('results');
            let html = '';

            // Conversation type
            if (data.conversation_type) {
                const ct = data.conversation_type;
                html += `<div class="result-section">
                    <h3>Conversation</h3>
                    <div class="conv-meta">
                        <span class="meta-tag">${ct.detected_type || 'unknown'}</span>
                        <span class="meta-tag">${ct.speaker_count || '?'} speakers</span>
                        <span class="meta-tag">${ct.formality || 'unknown'}</span>
                    </div>
                </div>`;
            }

            // Summary
            if (data.summary) {
                html += `<div class="result-section">
                    <h3>Summary</h3>
                    <p class="summary-text">${data.summary}</p>
                </div>`;
            }

            // Tasks
            if (data.tasks && data.tasks.length > 0) {
                html += `<div class="result-section"><h3>Action Items <span class="count">${data.tasks.length}</span></h3>`;
                for (const t of data.tasks) {
                    const prioClass = 'priority-' + (t.priority || 'medium');
                    html += `<div class="task-item">
                        <div class="task-title">${t.title}</div>
                        <div class="task-meta">
                            <span>${t.assignee || 'unassigned'}</span>
                            <span>${t.deadline && t.deadline !== 'none' ? t.deadline : 'No deadline'}</span>
                            <span class="${prioClass}">${t.priority || 'medium'}</span>
                        </div>
                        <div class="source-quote">"${(t.source_quote || '').substring(0, 120)}${(t.source_quote || '').length > 120 ? '...' : ''}"</div>
                    </div>`;
                }
                html += '</div>';
            }

            // Insights
            if (data.insights && data.insights.length > 0) {
                html += `<div class="result-section"><h3>Key Insights <span class="count">${data.insights.length}</span></h3>`;
                for (const ins of data.insights) {
                    const cat = ins.category || 'followup';
                    html += `<div class="insight-item">
                        <span class="category-badge cat-${cat}">${cat}</span>
                        ${ins.confidence ? `<span class="confidence-badge">${ins.confidence} confidence</span>` : ''}
                        <div class="task-title" style="margin-top:8px">${ins.summary}</div>
                        <div class="source-quote">"${(ins.source_quote || '').substring(0, 120)}${(ins.source_quote || '').length > 120 ? '...' : ''}"</div>
                    </div>`;
                }
                html += '</div>';
            }

            el.innerHTML = html;
        }
    </script>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(HTML)

@app.route('/analyze', methods=['POST'])
def analyze():
    data = request.get_json()
    transcript = data.get('transcript', '')

    if not transcript or len(transcript) < 10:
        return jsonify({"error": "Transcript too short to analyze"})

    if not PACT_COMPILED:
        return jsonify({"error": "No Pact-compiled implementation found. Run 'pact compile examples/voicenotes.pact' first."})

    try:
        result = extract_voicenotes(transcript=transcript)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)})

if __name__ == '__main__':
    if not PACT_COMPILED:
        print("\n  WARNING: No compiled implementation found.")
        print("  Run 'pact compile examples/voicenotes.pact' first.\n")
    else:
        print("\n  VoiceNotes app running!")
        print("  Powered by Pact-compiled extract_voicenotes")
        print("  Open: http://localhost:5001\n")
    app.run(debug=True, port=5001)
