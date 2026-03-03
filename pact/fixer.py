"""Pact Fixer — targeted AI-powered patching of generated app files.

Instead of recompiling everything, `pact fix` lets you describe what to change
in natural language and patches just the file that needs it.

    pact fix voicenotes.pact --instruction "make the button green"
    pact fix voicenotes.pact --file app.py --instruction "add a /health endpoint"
"""
import os
import re
import json
import time
from pathlib import Path
from anthropic import Anthropic
from pact.parser import parse_pact_file
from pact.parser.ast_nodes import PactFile, IntentBlock
from pact.compiler.emitters.app_emitter import _build_shared_context, _extract_code_block


class FixResult:
    def __init__(self):
        self.success = False
        self.file_fixed = ""
        self.instruction = ""
        self.verification_report = None
        self.errors = []


def fix_app(pact_path: str, instruction: str, target_file: str = None,
            api_key: str = None) -> FixResult:
    """Fix a specific file in a Pact-compiled app using natural language.

    Args:
        pact_path: Path to the .pact file
        instruction: Natural language description of what to change
        target_file: Specific file to fix (auto-detected if None)
        api_key: Claude API key

    Returns:
        FixResult with success status and details
    """
    result = FixResult()
    result.instruction = instruction

    try:
        from pact.config import get_api_key
        api_key = get_api_key(api_key)
        if not api_key:
            raise RuntimeError("No API key found. Run 'pact setup' to configure.")

        client = Anthropic(api_key=api_key)

        # 1. Parse the .pact file for context
        pact = parse_pact_file(pact_path)
        intent = pact.intents[0] if pact.intents else None

        # 2. Find the app directory
        app_dir = _find_app_dir(pact_path, pact)
        if not app_dir or not Path(app_dir).exists():
            raise RuntimeError(
                f"No compiled app found. Run 'pact compile {pact_path}' first."
            )

        # 3. Determine which file to fix
        if target_file:
            resolved = _resolve_target_file(target_file, app_dir, intent)
        else:
            resolved = _auto_detect_file(instruction, app_dir, intent, client, pact)

        file_path, file_label = resolved
        if not Path(file_path).exists():
            raise RuntimeError(f"File not found: {file_path}")

        print(f"  Target: {file_label}")

        # 4. Read the current file
        current_content = Path(file_path).read_text()

        # 5. Build the fix prompt and call AI
        print(f"  Calling Claude API to apply fix...")
        patched = _generate_fix(
            client, pact, intent, file_path, current_content, instruction
        )

        # 6. Write the patched file
        Path(file_path).write_text(patched)
        result.file_fixed = file_path
        print(f"  Patched: {file_label}")

        # 7. If we touched the implementation, re-verify guarantees
        is_impl = file_path.endswith("_impl.py")
        if is_impl and intent:
            print(f"\n  Re-verifying guarantees (implementation was changed)...")
            from pact.runtime.verifier import verify_intent, format_report

            build_dir = str(Path(pact_path).parent / ".pact_build")

            # Also copy patched impl to build dir so tests can find it
            build_impl = Path(build_dir) / f"{intent.name}_impl.py"
            build_impl.write_text(patched)

            report = verify_intent(build_dir, intent.name, pact_path)
            result.verification_report = report
            print(format_report(report))

            if not report.all_passed:
                print("  WARNING: Guarantees failed after fix.")
                print("  Options:")
                print("    1. Run 'pact fix' again with a different instruction")
                print("    2. Run 'pact compile' to regenerate from scratch")
                print("    3. Edit the .pact file and recompile")

        # 8. Update requirements.txt if we changed a Python file
        if file_path.endswith(".py"):
            _update_requirements_if_needed(app_dir, patched)

        # 9. Update lock file with fix metadata
        _update_lock_file(pact_path, pact, file_label, instruction)

        result.success = True
        if is_impl and result.verification_report:
            result.success = result.verification_report.all_passed

    except Exception as e:
        result.errors.append(str(e))
        print(f"\n  ERROR: {e}")

    return result


def _find_app_dir(pact_path: str, pact: PactFile) -> str:
    """Find the app directory for a compiled .pact file."""
    pact_dir = Path(pact_path).parent
    app_dir = pact_dir / f"{pact.meta.name}_app"

    # Check lock file for app_dir
    lock_path = pact_dir / ".pact_build" / f"{pact.meta.name}.pact.lock"
    if lock_path.exists():
        lock = json.loads(lock_path.read_text())
        if "app_dir" in lock:
            return lock["app_dir"]

    return str(app_dir)


def _resolve_target_file(target: str, app_dir: str, intent: IntentBlock) -> tuple:
    """Resolve a user-specified target to a real file path.

    Accepts shortcuts like 'app', 'html', 'css', 'js', 'impl'.
    Returns (absolute_path, display_label).
    """
    shortcuts = {
        "app": "app.py",
        "app.py": "app.py",
        "server": "app.py",
        "html": "templates/index.html",
        "index.html": "templates/index.html",
        "template": "templates/index.html",
        "css": "static/css/style.css",
        "style": "static/css/style.css",
        "style.css": "static/css/style.css",
        "js": "static/js/app.js",
        "app.js": "static/js/app.js",
        "script": "static/js/app.js",
        "impl": f"pact_impl/{intent.name}_impl.py" if intent else None,
        "implementation": f"pact_impl/{intent.name}_impl.py" if intent else None,
    }

    rel_path = shortcuts.get(target.lower(), target)
    if rel_path is None:
        raise RuntimeError(f"Cannot resolve target '{target}' — no intent found.")

    full_path = os.path.join(app_dir, rel_path)
    return (full_path, rel_path)


def _auto_detect_file(instruction: str, app_dir: str, intent: IntentBlock,
                      client: Anthropic, pact: PactFile) -> tuple:
    """Auto-detect which file to fix based on the instruction.

    Uses keyword matching first, falls back to AI classification.
    """
    lower = instruction.lower()

    # Keyword-based detection
    html_keywords = [
        "button", "input", "form", "placeholder", "text", "heading", "title",
        "header", "footer", "page", "layout", "section", "div", "html",
        "template", "label", "textarea", "upload", "ui"
    ]
    css_keywords = [
        "color", "font", "style", "theme", "dark", "light", "responsive",
        "margin", "padding", "border", "shadow", "gradient", "animation",
        "size", "width", "height", "background", "hover", "css", "design",
        "look", "feel", "pretty", "ugly", "spacing", "align", "center"
    ]
    js_keywords = [
        "spinner", "loading", "fetch", "click", "submit", "render",
        "display", "show", "hide", "toggle", "error message", "validation",
        "javascript", "js", "event", "listener", "async", "api call",
        "results", "cards", "format"
    ]
    server_keywords = [
        "endpoint", "route", "server", "port", "cors", "api", "flask",
        "500", "404", "error handler", "middleware", "response", "request",
        "json", "health check"
    ]
    impl_keywords = [
        "function", "logic", "algorithm", "output", "result", "implementation",
        "backend", "processing", "parsing", "extraction", "calculation",
        "accuracy", "wrong result", "incorrect"
    ]

    scores = {
        "templates/index.html": sum(1 for k in html_keywords if k in lower),
        "static/css/style.css": sum(1 for k in css_keywords if k in lower),
        "static/js/app.js": sum(1 for k in js_keywords if k in lower),
        "app.py": sum(1 for k in server_keywords if k in lower),
    }
    if intent:
        scores[f"pact_impl/{intent.name}_impl.py"] = sum(
            1 for k in impl_keywords if k in lower
        )

    # If we got a clear winner, use it
    max_score = max(scores.values())
    if max_score > 0:
        winners = [f for f, s in scores.items() if s == max_score]
        if len(winners) == 1:
            rel_path = winners[0]
            full_path = os.path.join(app_dir, rel_path)
            return (full_path, rel_path)

    # Ambiguous — ask AI to classify
    print("  Auto-detecting target file...")
    file_list = "\n".join(f"  - {f}" for f in scores.keys())

    response = client.messages.create(
        model="claude-sonnet-4-5-20250929",
        max_tokens=100,
        messages=[{"role": "user", "content": f"""Given this instruction for modifying a web application:
"{instruction}"

Which ONE file should be modified? Choose from:
{file_list}

Reply with ONLY the filename, nothing else."""}],
    )

    detected = response.content[0].text.strip()

    # Match against known files
    for rel_path in scores.keys():
        if detected in rel_path or rel_path in detected:
            full_path = os.path.join(app_dir, rel_path)
            return (full_path, rel_path)

    # Default to HTML template (most common target for UI fixes)
    rel_path = "templates/index.html"
    full_path = os.path.join(app_dir, rel_path)
    return (full_path, rel_path)


def _generate_fix(client: Anthropic, pact: PactFile, intent: IntentBlock,
                  file_path: str, current_content: str,
                  instruction: str) -> str:
    """Generate a targeted patch for a file using search-and-replace operations.

    Instead of rewriting the whole file, asks the AI to return only the
    specific chunks that need to change. This is:
    - Cheaper (fewer tokens)
    - Safer (can't accidentally break unrelated code)
    - Faster (smaller response)
    """
    filename = os.path.basename(file_path)

    # Build context
    context = _build_shared_context(pact, intent) if intent else f"APP: {pact.meta.name}"
    rel_path = file_path.split(f"{pact.meta.name}_app/")[-1] if f"{pact.meta.name}_app/" in file_path else filename

    # Number the lines so the AI can reference them
    numbered = "\n".join(
        f"{i+1:4d} | {line}"
        for i, line in enumerate(current_content.splitlines())
    )

    prompt = f"""You are making a targeted fix to a file in a Pact-compiled web application.

{context}

THE CURRENT FILE ({rel_path}) with line numbers:
{numbered}

INSTRUCTION:
{instruction}

RESPOND WITH SEARCH-AND-REPLACE BLOCKS. For each change, use this exact format:

<<<SEARCH
(exact lines from the current file that need to be replaced — copy them exactly)
>>>REPLACE
(the new lines that should replace them)
<<<END

RULES:
- The SEARCH block must match EXACTLY what's in the file (whitespace matters)
- Only include the minimal chunk of code that needs to change
- You can have multiple SEARCH/REPLACE blocks if the fix touches several places
- If you need to ADD new code (not replace), use an adjacent line as the SEARCH anchor
- If you need to DELETE code, use an empty REPLACE block
- Do NOT change code unrelated to the instruction
- Do NOT add comments like "// changed" or "# modified"

If the change is so extensive that search-and-replace doesn't make sense (e.g., rewriting
more than 60% of the file), respond with FULL_REWRITE on a line by itself, followed by
the complete new file in a code block. But prefer targeted patches when possible."""

    response = client.messages.create(
        model="claude-sonnet-4-5-20250929",
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = response.content[0].text

    # Check if AI decided a full rewrite is needed
    if "FULL_REWRITE" in raw.split("\n")[0:3]:
        print("  (full rewrite — change was too extensive for patching)")
        return _extract_code_block(raw, filename)

    # Parse and apply the search-and-replace patches
    patches = _parse_patches(raw)
    if not patches:
        # Fallback: maybe the AI returned a code block instead
        try:
            return _extract_code_block(raw, filename)
        except ValueError:
            raise ValueError("AI response contained no patches and no code block.")

    patched_content, applied = _apply_patches(current_content, patches)

    if applied == 0:
        raise ValueError(
            f"None of the {len(patches)} patches matched the file content. "
            "The AI may have modified the search text. Try again or use a more specific instruction."
        )

    print(f"  Applied {applied}/{len(patches)} patches")
    return patched_content


def _parse_patches(response: str) -> list:
    """Parse <<<SEARCH ... >>>REPLACE ... <<<END blocks from AI response.

    Returns list of (search_text, replace_text) tuples.
    """
    patches = []
    pattern = r'<<<SEARCH\n(.*?)>>>REPLACE\n(.*?)<<<END'
    matches = re.findall(pattern, response, re.DOTALL)

    for search_text, replace_text in matches:
        # Strip trailing newline only (preserve internal whitespace)
        search = search_text.rstrip('\n')
        replace = replace_text.rstrip('\n')
        if search:  # search block must have content
            patches.append((search, replace))

    return patches


def _apply_patches(content: str, patches: list) -> tuple:
    """Apply search-and-replace patches to file content.

    Returns (patched_content, num_applied).
    Each patch is applied exactly once (first match only).
    """
    result = content
    applied = 0

    for search_text, replace_text in patches:
        if search_text in result:
            result = result.replace(search_text, replace_text, 1)
            applied += 1
        else:
            # Try with normalized whitespace (common AI mistake: tabs vs spaces)
            search_normalized = search_text.replace('\t', '    ')
            content_normalized = result.replace('\t', '    ')
            if search_normalized in content_normalized:
                # Find the position in normalized space, apply to original
                idx = content_normalized.index(search_normalized)
                end = idx + len(search_normalized)
                result = result[:idx] + replace_text + result[end:]
                applied += 1
            else:
                # Try stripping trailing whitespace from each line
                search_stripped = "\n".join(l.rstrip() for l in search_text.splitlines())
                content_stripped = "\n".join(l.rstrip() for l in result.splitlines())
                if search_stripped in content_stripped:
                    idx = content_stripped.index(search_stripped)
                    # Map back to original content position
                    # Count which line we're on
                    line_start = content_stripped[:idx].count('\n')
                    line_end = content_stripped[:idx + len(search_stripped)].count('\n')
                    lines = result.splitlines(keepends=True)
                    before = "".join(lines[:line_start])
                    after = "".join(lines[line_end + 1:]) if line_end + 1 < len(lines) else ""
                    result = before + replace_text + ("\n" if after and not replace_text.endswith("\n") else "") + after
                    applied += 1

    return result, applied


def _update_requirements_if_needed(app_dir: str, patched_code: str):
    """If the patched Python file added new imports, update requirements.txt."""
    from pact.compiler.emitters.app_emitter import _detect_requirements

    # Gather all Python files in the app
    app_files = {}
    for root, dirs, files in os.walk(app_dir):
        for f in files:
            if f.endswith(".py"):
                fpath = os.path.join(root, f)
                rel = os.path.relpath(fpath, app_dir)
                app_files[rel] = Path(fpath).read_text()

    requirements = _detect_requirements(app_files, "")
    req_path = os.path.join(app_dir, "requirements.txt")
    Path(req_path).write_text("\n".join(sorted(requirements)) + "\n")


def _update_lock_file(pact_path: str, pact: PactFile, file_label: str,
                      instruction: str):
    """Update the .pact.lock file with fix metadata."""
    lock_path = Path(pact_path).parent / ".pact_build" / f"{pact.meta.name}.pact.lock"

    if lock_path.exists():
        lock = json.loads(lock_path.read_text())
    else:
        lock = {}

    if "fixes" not in lock:
        lock["fixes"] = []

    lock["fixes"].append({
        "fix_id": f"fix_{int(time.time())}",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "file": file_label,
        "instruction": instruction,
    })

    lock_path.write_text(json.dumps(lock, indent=2))
