# Pact

**Intent-first programming for the AI-collaborative era.**

You don't write code. You write pacts. AI honors them.

Pact is a domain-specific language (DSL) and compiler that lets you declare *what* your software should do — its inputs, outputs, constraints, and guarantees — and then compiles it into a working, verified application using AI.

## How It Works

1. **Write a `.pact` file** describing your intent in structured natural language
2. **Run `pact compile`** — AI generates the implementation, tests, and a web app
3. **Guarantees are verified automatically** — if tests fail, the compiler retries
4. **Get a running app** with backend logic, API endpoints, and frontend UI

## Quick Start

```bash
# Install
pip install -e .

# Configure your API key (saved to ~/.pactrc)
pact setup

# Compile a .pact file into a working app
pact compile examples/voicenotes.pact

# Run the generated app
cd examples/voicenotes_app
pip install -r requirements.txt
python app.py
```

## Example `.pact` File

```pact
meta {
    name: "voicenotes"
    version: "0.2.0"
    description: "Extract structured notes from conversation transcripts"
}

type TaskItem {
    title: String[1..200]       -> "Short actionable description starting with a verb"
    assignee: String            -> "Person responsible, or 'self', or 'unassigned'"
    priority: String["high" | "medium" | "low"]
    source_quote: String        -> "Exact sentence from the transcript"
}

intent extract_voicenotes {
    inputs {
        transcript: String      -> "Full conversation transcript"
    }
    outputs {
        tasks: List<TaskItem>   -> "Action items found in the conversation"
        summary: String         -> "2-4 sentence executive summary"
    }
    guarantees {
        assert: all(task.source_quote in transcript for task in tasks)
            tag: "traceable_tasks"
            reason: "Every task must link back to something actually said"
    }
}
```

## CLI Commands

| Command | Description |
|---------|-------------|
| `pact setup` | Configure your API key |
| `pact compile <file>` | Compile a `.pact` file into implementation + tests + web app |
| `pact verify <file>` | Run guarantee tests on a compiled `.pact` file |
| `pact view <file>` | View a `.pact` file in human-readable format |
| `pact run <file>` | Run the compiled implementation with JSON input |
| `pact fix <file>` | Fix a specific part of a compiled app using natural language |
| `pact export <file>` | Export compiled app as a zip for deployment |

## Project Structure

```
pact/
├── pact/                    # Core compiler and runtime
│   ├── cli.py               # CLI commands
│   ├── config.py            # API key and config management
│   ├── fixer.py             # AI-powered targeted fixes
│   ├── viewer.py            # Human-readable .pact viewer
│   ├── exporter.py          # App export/packaging
│   ├── parser/              # .pact file parser (Lark grammar)
│   ├── compiler/            # AI code generation and orchestration
│   └── runtime/             # Test verification engine
├── examples/                # Example .pact files and generated apps
│   ├── voicenotes.pact
│   ├── voicenotes_app/      # Generated web app
│   ├── calculator.pact
│   └── dedup_records.pact
└── setup.py
```

## Configuration

Pact stores your API key in `~/.pactrc` (excluded from version control). You can also set it via environment variable:

```bash
export ANTHROPIC_API_KEY=your-key-here
```

## Requirements

- Python >= 3.10
- An Anthropic API key (or OpenAI)

## License

MIT
