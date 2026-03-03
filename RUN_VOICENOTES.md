# How to Test Pact with the Voicenotes App

## Setup (one time)

```bash
cd pact
pip install -e .
export ANTHROPIC_API_KEY="your-key-here"
```

## The Test Run (3 commands)

### 1. See what the Pact file says (plain English)
```bash
pact view examples/voicenotes.pact
```

### 2. Compile it (AI generates the implementation)
```bash
pact compile examples/voicenotes.pact
```
This calls Claude API, generates:
- The Python implementation (you never touch this)
- Pydantic models from your types
- Pytest tests from your guarantees
- Then auto-verifies all guarantees pass

### 3. Run it on the sample meeting transcript
```bash
python examples/run_voicenotes.py examples/sample_transcript.txt
```

## What to Look For

The voicenotes app should extract from the sample meeting:
- ~6 action items (Jake follow up with Priya, Marcus fix auth bug, etc.)
- Key decisions (move to new cloud provider discussion, hire frontend dev)
- Questions (Q3 projections? contractor in meantime?)
- An executive summary

Every extracted item has a `source_quote` — the exact sentence from the transcript it came from. The `traceable_tasks` and `traceable_insights` guarantees verify that every quote actually appears in the original transcript. If the AI hallucinated a quote, the guarantee fails.

## If Something Fails

You'll see something like:
```
PACT VERIFICATION FAILED: extract_voicenotes
  [FAIL] Guarantee: traceable_tasks
         Quote not found in transcript: 'We should deploy by Monday...'
```

Fix it by editing `examples/voicenotes.pact` — add more context, tighten constraints, add feedback about what went wrong. Then run `pact compile` again. Never touch the generated Python.

## Try Your Own Transcript

Record a meeting, get a transcript (from Otter.ai, Whisper, or just type it), save it as a .txt file, and:
```bash
python examples/run_voicenotes.py your_meeting.txt
```
