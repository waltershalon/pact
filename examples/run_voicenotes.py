#!/usr/bin/env python3
"""Run the voicenotes app — the real-world test for Pact.

Usage:
    # Step 1: Compile the pact file (generates AI implementation + tests)
    pact compile examples/voicenotes.pact

    # Step 2: Run it on a transcript
    python examples/run_voicenotes.py examples/sample_transcript.txt

    # Or pipe in text:
    echo "We need to ship the feature by Friday. John will handle the backend." | python examples/run_voicenotes.py
"""
import sys
import json
from pathlib import Path

def main():
    # Read transcript from file arg or stdin
    if len(sys.argv) > 1:
        transcript = Path(sys.argv[1]).read_text()
    elif not sys.stdin.isatty():
        transcript = sys.stdin.read()
    else:
        print("Usage: python run_voicenotes.py <transcript.txt>")
        print("   or: cat transcript.txt | python run_voicenotes.py")
        sys.exit(1)

    # Import the Pact-compiled implementation
    build_dir = str(Path(__file__).parent / ".pact_build")
    sys.path.insert(0, build_dir)

    try:
        from extract_voicenotes_impl import extract_voicenotes
    except ImportError:
        print("\n  No compiled implementation found.")
        print("  Run 'pact compile examples/voicenotes.pact' first.\n")
        sys.exit(1)

    # Run it
    result = extract_voicenotes(transcript=transcript)

    # Display results nicely
    print("\n" + "=" * 60)
    print("  VOICENOTES — Extracted from transcript")
    print("=" * 60)

    print(f"\n  SUMMARY")
    print(f"  {result['summary']}")

    if result.get("tasks"):
        print(f"\n  ACTION ITEMS ({len(result['tasks'])})")
        print("  " + "-" * 40)
        for i, task in enumerate(result["tasks"], 1):
            print(f"  {i}. {task['title']}")
            print(f"     Assignee: {task['assignee']}  |  Deadline: {task['deadline']}  |  Priority: {task['priority']}")
            print(f"     Source: \"{task['source_quote'][:80]}{'...' if len(task['source_quote']) > 80 else ''}\"")
            print()

    if result.get("insights"):
        print(f"\n  KEY INSIGHTS ({len(result['insights'])})")
        print("  " + "-" * 40)
        for insight in result["insights"]:
            icon = {
                "decision": "DECISION",
                "question": "QUESTION",
                "risk": "RISK",
                "idea": "IDEA",
                "followup": "FOLLOWUP",
            }.get(insight["category"], insight["category"].upper())
            print(f"  [{icon}] {insight['summary']}")
            print(f"     Source: \"{insight['source_quote'][:80]}{'...' if len(insight['source_quote']) > 80 else ''}\"")
            print()

    print("=" * 60)


if __name__ == "__main__":
    main()
