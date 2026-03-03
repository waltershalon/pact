"""AI Bridge — sends Pact intent specs to Claude API and gets implementations back.

This is the "AI compiler" — the core of what makes Pact work.
It translates human intent into working code.
"""
import json
import os
import time
from anthropic import Anthropic
from pact.parser.ast_nodes import PactFile, IntentBlock


def generate_implementation(pact: PactFile, intent: IntentBlock, api_key: str | None = None) -> dict:
    """Call Claude API to generate an implementation for a Pact intent.

    Returns a dict with:
        - code: str — the Python function body
        - generation_id: str — unique ID for this generation
        - model: str — which model was used
        - reasoning: str — AI's explanation of its approach
    """
    from pact.config import get_api_key
    api_key = get_api_key(api_key)
    if not api_key:
        raise RuntimeError(
            "No API key found. Run 'pact setup' to configure, "
            "set ANTHROPIC_API_KEY environment variable, or pass --api-key."
        )

    client = Anthropic(api_key=api_key)
    prompt = _build_prompt(pact, intent)

    response = client.messages.create(
        model="claude-sonnet-4-5-20250929",
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )

    raw_text = response.content[0].text
    code = _extract_code(raw_text)
    reasoning = _extract_reasoning(raw_text)

    generation_id = f"gen_{int(time.time())}_{intent.name}"

    return {
        "code": code,
        "generation_id": generation_id,
        "model": "claude-sonnet-4-5-20250929",
        "reasoning": reasoning,
        "raw_response": raw_text,
    }


def _build_prompt(pact: PactFile, intent: IntentBlock) -> str:
    """Build the prompt that tells Claude what to implement."""

    # Format inputs
    inputs_str = ""
    for field in intent.inputs:
        type_desc = _format_type(field.type_expr)
        ann = f"  # {field.annotation}" if field.annotation else ""
        inputs_str += f"    {field.name}: {type_desc}{ann}\n"

    # Format outputs
    outputs_str = ""
    for field in intent.outputs:
        type_desc = _format_type(field.type_expr)
        ann = f"  # {field.annotation}" if field.annotation else ""
        outputs_str += f"    {field.name}: {type_desc}{ann}\n"

    # Format constraints
    constraints_str = ""
    for c in intent.constraints:
        constraints_str += f"  - [{c.kind}] {c.expression}"
        if c.reason:
            constraints_str += f"  (reason: {c.reason})"
        if c.else_msg:
            constraints_str += f"  (error: {c.else_msg})"
        constraints_str += "\n"

    # Format guarantees
    guarantees_str = ""
    for g in intent.guarantees:
        guarantees_str += f"  - [{g.tag}] {g.expression}"
        if g.reason:
            guarantees_str += f"\n    reason: {g.reason}"
        guarantees_str += "\n"

    # Format context
    context_str = ""
    if pact.context.knowledge:
        context_str += "Domain Knowledge:\n"
        for k in pact.context.knowledge:
            context_str += f"  - {k}\n"
    if pact.context.assumptions:
        context_str += "Assumptions:\n"
        for a in pact.context.assumptions:
            context_str += f"  - {a}\n"

    # Format type definitions
    types_str = ""
    for td in pact.types:
        if td.fields:
            types_str += f"  {td.name}:\n"
            for f in td.fields:
                types_str += f"    - {f.name}: {_format_type(f.type_expr)}"
                if f.annotation:
                    types_str += f"  ({f.annotation})"
                types_str += "\n"

    # Format feedback from previous failures
    feedback_str = ""
    if intent.feedback:
        feedback_str = "\nFEEDBACK FROM PREVIOUS FAILED GENERATIONS:\n"
        for fb in intent.feedback:
            feedback_str += f"  - {fb}\n"

    prompt = f"""You are a precise implementation generator for the Pact language.
Your job is to write a Python function that satisfies all guarantees listed below.

INTENT: {intent.name}
DESCRIPTION: {intent.description}

TYPE DEFINITIONS:
{types_str}

INPUTS:
{inputs_str}

OUTPUTS:
{outputs_str}

CONSTRAINTS:
{constraints_str}

GUARANTEES (these are assertions that MUST pass at runtime):
{guarantees_str}

CONTEXT:
{context_str}
{feedback_str}

INSTRUCTIONS:
1. Write a Python function called `{intent.name}` that takes the inputs as keyword arguments
2. Each input will be a dict (parsed from Pydantic models) with the fields described in TYPE DEFINITIONS
3. The function must return a dict matching the outputs specification
4. Every guarantee assertion must pass at runtime when tested
5. Pay special attention to guarantees marked with [tags] — each one will be tested individually
6. Include a brief docstring explaining your approach

IMPORTANT:
- The function receives plain Python types (dicts, lists, strings, etc.)
- Return a dict with the output field names as keys
- Focus on CORRECTNESS — every guarantee must pass
- Handle edge cases (empty lists, single elements, all duplicates, etc.)

Return your response in this format:

REASONING:
<brief explanation of your approach>

```python
<your function code here>
```"""

    return prompt


def _format_type(te) -> str:
    """Format a TypeExpr for the prompt."""
    base = te.base
    if te.is_generic and te.generic_args:
        args = ', '.join(_format_type(a) for a in te.generic_args)
        base = f"{te.generic_name}<{args}>"
    if te.bounds:
        b = te.bounds
        if b.range_min is not None and b.range_max is not None:
            base += f"[{b.range_min}..{b.range_max}]"
        elif b.min_only is not None:
            base += f"[{b.min_only}..]"
        elif b.pattern:
            base += f"[/{b.pattern}/]"
        elif b.enum_values:
            base += f'[{" | ".join(b.enum_values)}]'
    return base


def _extract_code(response: str) -> str:
    """Extract Python code from the AI response."""
    # Look for code between ```python and ```
    import re
    match = re.search(r'```python\s*\n(.*?)```', response, re.DOTALL)
    if match:
        return match.group(1).strip()

    # Fallback: look for any code block
    match = re.search(r'```\s*\n(.*?)```', response, re.DOTALL)
    if match:
        return match.group(1).strip()

    # Last resort: return everything after REASONING section
    if 'def ' in response:
        idx = response.index('def ')
        return response[idx:].strip()

    raise ValueError("Could not extract code from AI response")


def _extract_reasoning(response: str) -> str:
    """Extract the reasoning section from the AI response."""
    import re
    match = re.search(r'REASONING:\s*\n(.*?)(?=```)', response, re.DOTALL)
    if match:
        return match.group(1).strip()
    return ""
