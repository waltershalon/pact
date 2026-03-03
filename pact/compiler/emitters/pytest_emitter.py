"""Pytest Emitter — generates test suites from Pact guarantees.

Each guarantee becomes a test function. When tests fail,
the verifier translates failures into Pact-level diagnostics.

This emitter is GENERIC — it works for any intent by analyzing
the guarantee expressions and generating appropriate test code.
"""
import re
from pact.parser.ast_nodes import PactFile, IntentBlock, Guarantee


def emit_pytest_suite(pact: PactFile, intent: IntentBlock) -> str:
    """Generate a pytest test suite from an intent's guarantees."""
    lines = [
        '"""Auto-generated Pact guarantee tests.',
        f'Source: {pact.source_path or "unknown"}',
        f'Intent: {intent.name}',
        f'Pact: {pact.meta.name} v{pact.meta.version}',
        '',
        'DO NOT EDIT — regenerate with: pact compile',
        '"""',
        'import pytest',
        'import json',
        'import sys',
        'import os',
        '',
        '# Add parent to path so we can import the implementation',
        'sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))',
        '',
        f'from {intent.name}_impl import {intent.name}',
        '',
        '',
    ]

    # Generate fixtures
    lines.extend(_emit_fixtures(pact, intent))
    lines.append('')
    lines.append('')

    # Generate a test class for each guarantee
    for g in intent.guarantees:
        lines.extend(_emit_guarantee_test(intent, g))
        lines.append('')
        lines.append('')

    return '\n'.join(lines)


def _emit_fixtures(pact: PactFile, intent: IntentBlock) -> list[str]:
    """Generate test fixtures based on the intent's input/output types."""
    # Detect what kind of input the intent expects
    input_fields = intent.inputs
    intent_name = intent.name

    lines = ['# === Test Fixtures ===', '']

    # Build a sample input fixture based on input types
    lines.extend([
        '@pytest.fixture',
        f'def sample_result():',
        f'    """Run {intent_name} with sample data and return the result."""',
    ])

    # Generate sample input based on what the intent expects
    sample_input = _generate_sample_input(pact, intent)
    lines.append(f'    result = {intent_name}({sample_input})')
    lines.append('    return result')
    lines.append('')
    lines.append('')

    # Also provide the raw input for traceability checks
    lines.extend([
        '@pytest.fixture',
        'def sample_input():',
        '    """The raw input data for traceability checks."""',
    ])
    lines.append(f'    return {_generate_sample_input_value(pact, intent)}')
    lines.append('')

    return lines


def _generate_sample_input(pact: PactFile, intent: IntentBlock) -> str:
    """Generate a function call with sample arguments."""
    args = []
    for field in intent.inputs:
        val = _sample_value_for_type(pact, field)
        args.append(f'{field.name}={val}')
    return ', '.join(args)


def _generate_sample_input_value(pact: PactFile, intent: IntentBlock) -> str:
    """Generate a dict of sample input values."""
    pairs = []
    for field in intent.inputs:
        val = _sample_value_for_type(pact, field)
        pairs.append(f'"{field.name}": {val}')
    return '{' + ', '.join(pairs) + '}'


def _sample_value_for_type(pact, field) -> str:
    """Generate a sample value based on the field's type."""
    te = field.type_expr
    base = te.base

    if base == 'String' or (not te.is_generic and base not in ('Int', 'Float', 'Bool')):
        # Check if this might be a transcript/text field
        name_lower = field.name.lower()
        if any(kw in name_lower for kw in ['transcript', 'text', 'content', 'body', 'message']):
            return _get_sample_transcript()
        return '"sample text"'

    if base == 'Int':
        return '42'
    if base == 'Float':
        return '0.5'
    if base == 'Bool':
        return 'True'

    if te.is_generic and te.generic_name == 'List':
        # Generate sample list based on inner type
        inner = te.generic_args[0] if te.generic_args else None
        if inner:
            inner_name = inner.base
            # Look up the type definition
            for td in pact.types:
                if td.name == inner_name and td.fields:
                    return _sample_list_of_struct(td)
        return '[]'

    return '"sample"'


def _sample_list_of_struct(typedef) -> str:
    """Generate a sample list of structs."""
    # Build one sample record
    fields = []
    for f in typedef.fields:
        if f.type_expr.base in ('String', 'DateTime'):
            if 'id' in f.name.lower():
                fields.append(f'"{f.name}": "A"')
            elif 'timestamp' in f.name.lower():
                fields.append(f'"{f.name}": "2024-01-01T00:00:00Z"')
            else:
                fields.append(f'"{f.name}": "sample"')
        elif f.type_expr.base == 'Int':
            fields.append(f'"{f.name}": 1')
        elif f.type_expr.base == 'Float':
            fields.append(f'"{f.name}": 0.5')
        else:
            fields.append(f'"{f.name}": "sample"')
    record = '{' + ', '.join(fields) + '}'
    return f'[{record}]'


def _get_sample_transcript() -> str:
    """Return a realistic sample transcript for testing voicenotes-style intents."""
    return '''"""Sarah: We need to finish the report by Friday. Jake can you handle the data section?
Jake: Sure, I will have it done by Thursday.
Sarah: Great. Also, should we include the Q3 projections or just Q2 actuals?
Jake: I think we should include both. The Q3 numbers will make the case stronger.
Sarah: Agreed, lets go with both quarters. One risk though - if the Q3 data is not finalized we might need to add a disclaimer.
Jake: Good point. I will check with finance tomorrow to confirm the numbers are locked.
Sarah: Perfect. Make sure to also update the executive summary once the data section is done."""'''


def _emit_guarantee_test(intent: IntentBlock, g: Guarantee) -> list[str]:
    """Generate a test class for a guarantee — analyzes the expression to write smart tests."""
    tag = g.tag or "unnamed"
    safe_tag = tag.replace("-", "_").replace(" ", "_")
    expr = g.expression

    lines = [
        f'class TestGuarantee_{safe_tag}:',
        f'    """Guarantee [{tag}]: {g.reason or expr}"""',
        '',
    ]

    # Analyze the expression to determine what kind of test to generate
    if _is_traceability_check(expr):
        lines.extend(_emit_traceability_test(intent, g, safe_tag))
    elif _is_length_comparison(expr):
        lines.extend(_emit_length_test(intent, g, safe_tag))
    elif _is_all_check(expr):
        lines.extend(_emit_all_items_test(intent, g, safe_tag))
    elif _is_uniqueness_check(expr):
        lines.extend(_emit_uniqueness_test(intent, g, safe_tag))
    else:
        lines.extend(_emit_generic_test(intent, g, safe_tag))

    return lines


def _is_traceability_check(expr: str) -> bool:
    """Check if this is a 'source_quote in transcript' style guarantee."""
    return 'source_quote' in expr and 'in transcript' in expr


def _is_length_comparison(expr: str) -> bool:
    """Check if this is a len() comparison."""
    return expr.strip().startswith('len(')


def _is_all_check(expr: str) -> bool:
    """Check if this is an all(...) guarantee."""
    return expr.strip().startswith('all(')


def _is_uniqueness_check(expr: str) -> bool:
    """Check if this checks for uniqueness via set."""
    return 'set(' in expr and 'len(' in expr


# === Test Generators ===

def _emit_traceability_test(intent, g, safe_tag) -> list[str]:
    """Test that source_quote fields appear in the input transcript."""
    # Figure out which output field contains the items
    collection_name = _extract_collection_from_expr(g.expression)

    return [
        f'    def test_{safe_tag}(self, sample_result, sample_input):',
        f'        """Every source_quote must appear in the original transcript."""',
        f'        transcript = sample_input.get("transcript", "")',
        f'        items = sample_result.get("{collection_name}", [])',
        f'        for item in items:',
        f'            quote = item.get("source_quote", "")',
        f'            assert quote in transcript, \\',
        f'                f"GUARANTEE FAILED: [{g.tag}] Quote not found in transcript: \'{{quote[:80]}}...\'"',
    ]


def _emit_length_test(intent, g, safe_tag) -> list[str]:
    """Test length comparisons."""
    expr = g.expression.strip()

    return [
        f'    def test_{safe_tag}(self, sample_result, sample_input):',
        f'        """Check: {g.reason or expr}"""',
        f'        # Guarantee: {expr}',
        f'        result = sample_result',
        f'        # Bind output names',
    ] + _bind_outputs(intent) + [
        f'        # Bind input names',
    ] + _bind_inputs(intent) + [
        f'        assert {_translate_expr(expr)}, \\',
        f'            f"GUARANTEE FAILED: [{g.tag}] {g.reason or expr}"',
    ]


def _emit_all_items_test(intent, g, safe_tag) -> list[str]:
    """Test all(...) style guarantees."""
    expr = g.expression.strip()

    return [
        f'    def test_{safe_tag}(self, sample_result, sample_input):',
        f'        """Check: {g.reason or expr}"""',
        f'        result = sample_result',
    ] + _bind_outputs(intent) + _bind_inputs(intent) + [
        f'        # Guarantee: {expr}',
        f'        assert {_translate_expr(expr)}, \\',
        f'            f"GUARANTEE FAILED: [{g.tag}] {g.reason or expr}"',
    ]


def _emit_uniqueness_test(intent, g, safe_tag) -> list[str]:
    """Test uniqueness guarantees."""
    expr = g.expression.strip()

    return [
        f'    def test_{safe_tag}(self, sample_result, sample_input):',
        f'        """Check: {g.reason or expr}"""',
        f'        result = sample_result',
    ] + _bind_outputs(intent) + [
        f'        assert {_translate_expr(expr)}, \\',
        f'            f"GUARANTEE FAILED: [{g.tag}] {g.reason or expr}"',
    ]


def _emit_generic_test(intent, g, safe_tag) -> list[str]:
    """Fallback test for guarantees we can't specifically analyze."""
    return [
        f'    def test_{safe_tag}(self, sample_result, sample_input):',
        f'        """Check: {g.reason or g.expression}"""',
        f'        result = sample_result',
    ] + _bind_outputs(intent) + _bind_inputs(intent) + [
        f'        # Guarantee expression: {g.expression}',
        f'        assert result is not None, "Implementation returned None"',
        f'        # Note: this guarantee requires manual verification or more specific expression parsing',
    ]


# === Helpers ===

def _bind_outputs(intent) -> list[str]:
    """Generate lines that bind output field names to variables."""
    lines = []
    for f in intent.outputs:
        lines.append(f'        {f.name} = result.get("{f.name}")')
    return lines


def _bind_inputs(intent) -> list[str]:
    """Generate lines that bind input names from sample_input."""
    lines = []
    for f in intent.inputs:
        lines.append(f'        {f.name} = sample_input.get("{f.name}")')
    return lines


def _translate_expr(expr: str) -> str:
    """Translate a Pact expression to valid Python.

    Key translation: dot access on iteration variables becomes dict access.
    e.g. task.title → task["title"]
         insight.category → insight["category"]
         r.id → r["id"]
    """
    # Find all iteration variables from 'for X in Y' patterns
    iter_vars = set(re.findall(r'for\s+(\w+)\s+in\s+', expr))

    result = expr
    for var in iter_vars:
        # Replace var.field with var["field"] — but not var.method()
        result = re.sub(
            rf'\b{var}\.(\w+)\b(?!\s*\()',
            rf'{var}["\1"]',
            result
        )

    # Also handle dot access on output variables (e.g. conversation_type.detected_type)
    # These are bound as dicts, so any remaining X.Y should become X["Y"]
    # but only for identifiers, not builtins like len()
    result = re.sub(
        r'\b([a-z_][a-z0-9_]*)\.([a-z_][a-z0-9_]*)\b(?!\s*\()',
        r'\1["\2"]',
        result
    )

    return result


def _extract_collection_from_expr(expr: str) -> str:
    """Extract the collection name from an expression like 'all(task.source_quote in transcript for task in tasks)'."""
    m = re.search(r'for \w+ in (\w+)', expr)
    if m:
        return m.group(1)
    return "items"
