"""Viewer — renders Pact files in different formats.

Natural language view makes Pact specs readable by anyone,
including non-technical stakeholders.
"""
from pact.parser.ast_nodes import PactFile


def render_natural_language(pact: PactFile) -> str:
    """Render a Pact file as a natural language description."""
    lines = []

    # Header
    lines.append(f"  {pact.meta.name.replace('_', ' ').title()} (v{pact.meta.version})")
    lines.append(f"  Domain: {pact.meta.domain.replace('.', ' / ').title()}")
    lines.append("")

    # Description
    if pact.meta.description:
        lines.append(f"  PURPOSE: {pact.meta.description}")
        lines.append("")

    # Context
    if pact.context.knowledge:
        lines.append("  DOMAIN KNOWLEDGE:")
        for k in pact.context.knowledge:
            lines.append(f"    - {k}")
        lines.append("")

    if pact.context.assumptions:
        lines.append("  ASSUMPTIONS:")
        for a in pact.context.assumptions:
            lines.append(f"    - {a}")
        lines.append("")

    # Intents
    for intent in pact.intents:
        lines.append(f"  WHAT IT DOES: {intent.description}")
        lines.append("")

        if intent.inputs:
            lines.append("  EXPECTS:")
            for f in intent.inputs:
                desc = f.annotation or f.type_expr.base
                lines.append(f"    - {f.name}: {desc}")
            lines.append("")

        if intent.outputs:
            lines.append("  PRODUCES:")
            for f in intent.outputs:
                desc = f.annotation or f.type_expr.base
                lines.append(f"    - {f.name}: {desc}")
            lines.append("")

        if intent.constraints:
            lines.append("  RULES:")
            for c in intent.constraints:
                reason = c.reason or c.else_msg or c.expression
                lines.append(f"    - [{c.kind}] {reason}")
            lines.append("")

        if intent.guarantees:
            lines.append("  GUARANTEES (must always be true):")
            for g in intent.guarantees:
                desc = g.reason or g.expression
                lines.append(f"    - [{g.tag}] {desc}")
            lines.append("")

    return '\n'.join(lines)
