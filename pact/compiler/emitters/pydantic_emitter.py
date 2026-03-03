"""Pydantic Emitter — generates Pydantic v2 models from Pact type definitions.

Converts Pact bounded types into Pydantic models with validators:
  Float[0.0..1.0]     → Field(ge=0.0, le=1.0)
  String[1..255]      → Field(min_length=1, max_length=255)
  String[/regex/]     → field_validator with regex
  String["a" | "b"]   → Literal["a", "b"]
  List<T>[1..50]      → Field(min_length=1, max_length=50)
"""
from pact.parser.ast_nodes import TypeDef, TypeField, TypeExpr, TypeBounds, PactFile


def emit_pydantic_models(pact: PactFile) -> str:
    """Generate Pydantic model code from all type definitions in a PactFile."""
    lines = [
        '"""Auto-generated Pydantic models from Pact type definitions.',
        f'Source: {pact.source_path or "unknown"}',
        f'Pact: {pact.meta.name} v{pact.meta.version}',
        '"""',
        'from __future__ import annotations',
        'from pydantic import BaseModel, Field, field_validator',
        'from typing import Optional, Literal',
        'import re',
        '',
        '',
    ]

    for typedef in pact.types:
        if typedef.alias_of:
            lines.extend(_emit_alias_type(typedef))
        else:
            lines.extend(_emit_struct_type(typedef))
        lines.append('')
        lines.append('')

    return '\n'.join(lines)


def _emit_alias_type(typedef: TypeDef) -> list[str]:
    """Emit a type alias like: type ICD10Code = String[/regex/]"""
    te = typedef.alias_of
    python_type = _type_expr_to_python(te)
    lines = [f'# Type alias: {typedef.name}']

    if te.bounds and te.bounds.pattern:
        # Pattern-bounded string → class with validator
        lines.extend([
            f'class {typedef.name}(BaseModel):',
            f'    """Pact type: {typedef.name}"""',
            f'    value: str',
            f'',
            f'    @field_validator("value")',
            f'    @classmethod',
            f'    def validate_pattern(cls, v: str) -> str:',
            f'        if not re.match(r"{te.bounds.pattern}", v):',
            f'            raise ValueError(f"{{v}} does not match pattern {te.bounds.pattern}")',
            f'        return v',
        ])
    elif te.bounds and te.bounds.enum_values:
        vals = ', '.join(f'"{v}"' for v in te.bounds.enum_values)
        lines.append(f'{typedef.name} = Literal[{vals}]')
    else:
        lines.append(f'{typedef.name} = {python_type}')

    return lines


def _emit_struct_type(typedef: TypeDef) -> list[str]:
    """Emit a struct type like: type Record { id: String, ... }"""
    lines = [
        f'class {typedef.name}(BaseModel):',
        f'    """Pact type: {typedef.name}"""',
    ]

    validators = []

    for tf in typedef.fields:
        python_type = _type_expr_to_python(tf.type_expr)
        field_args = _type_bounds_to_field_args(tf.type_expr)
        desc = tf.annotation or ''

        if field_args:
            if desc:
                field_args.append(f'description="{desc}"')
            lines.append(f'    {tf.name}: {python_type} = Field({", ".join(field_args)})')
        elif desc:
            lines.append(f'    {tf.name}: {python_type} = Field(description="{desc}")')
        else:
            lines.append(f'    {tf.name}: {python_type}')

        # Add pattern validator if needed
        if tf.type_expr.bounds and tf.type_expr.bounds.pattern:
            validators.append(_emit_pattern_validator(tf.name, tf.type_expr.bounds.pattern))

    if validators:
        lines.append('')
        for v in validators:
            lines.extend(v)

    return lines


def _type_expr_to_python(te: TypeExpr) -> str:
    """Convert a Pact TypeExpr to a Python type annotation."""
    base_map = {
        'Int': 'int',
        'Float': 'float',
        'String': 'str',
        'Bool': 'bool',
        'DateTime': 'str',  # ISO 8601 string for v0.1
        'Duration': 'str',
    }

    if te.is_generic:
        inner_types = ', '.join(_type_expr_to_python(a) for a in te.generic_args)
        if te.generic_name == 'List':
            return f'list[{inner_types}]'
        elif te.generic_name == 'Set':
            return f'set[{inner_types}]'
        elif te.generic_name == 'Map':
            return f'dict[{inner_types}]'
        elif te.generic_name == 'Optional':
            return f'Optional[{inner_types}]'
        return f'{te.generic_name}[{inner_types}]'

    if te.bounds and te.bounds.enum_values:
        vals = ', '.join(f'"{v}"' for v in te.bounds.enum_values)
        return f'Literal[{vals}]'

    return base_map.get(te.base, te.base)


def _type_bounds_to_field_args(te: TypeExpr) -> list[str]:
    """Convert Pact bounds to Pydantic Field arguments."""
    if not te.bounds:
        return []

    args = []
    b = te.bounds

    if b.range_min is not None and b.range_max is not None:
        if te.base in ('Int', 'Float'):
            args.append(f'ge={b.range_min}')
            args.append(f'le={b.range_max}')
        elif te.base == 'String':
            args.append(f'min_length={int(b.range_min)}')
            args.append(f'max_length={int(b.range_max)}')

    if b.min_only is not None:
        if te.base in ('Int', 'Float'):
            args.append(f'ge={b.min_only}')
        elif te.base == 'String':
            args.append(f'min_length={int(b.min_only)}')

    # Handle collection bounds
    if te.is_generic and te.generic_name in ('List', 'Set'):
        if b.range_min is not None:
            args.append(f'min_length={int(b.range_min)}')
        if b.range_max is not None:
            args.append(f'max_length={int(b.range_max)}')
        if b.min_only is not None:
            args.append(f'min_length={int(b.min_only)}')

    return args


def _emit_pattern_validator(field_name: str, pattern: str) -> list[str]:
    return [
        f'    @field_validator("{field_name}")',
        f'    @classmethod',
        f'    def validate_{field_name}_pattern(cls, v: str) -> str:',
        f'        if not re.match(r"{pattern}", v):',
        f'            raise ValueError(f"{{v}} does not match pattern {pattern}")',
        f'        return v',
    ]
