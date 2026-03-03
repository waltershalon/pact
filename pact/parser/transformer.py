"""Pact parser — recursive descent parser for .pact files.

Parses .pact source into AST nodes. Uses a token-based approach
with custom expression handling for constraints and guarantees.
"""
import re
from pathlib import Path
from .ast_nodes import (
    PactFile, MetaBlock, ContextBlock, TypeDef, TypeField, TypeExpr,
    TypeBounds, IntentBlock, Constraint, Guarantee, FlowBlock, FlowStep,
)


class PactParseError(Exception):
    def __init__(self, message: str, line: int = 0, col: int = 0):
        self.line = line
        self.col = col
        super().__init__(f"Parse error at line {line}: {message}")


class PactParser:
    """Recursive descent parser for the Pact language."""

    def __init__(self, source: str, filename: str = "<string>"):
        self.source = source
        self.filename = filename
        self.pos = 0
        self.line = 1
        self.col = 1

    def parse(self) -> PactFile:
        pact = PactFile()
        self._skip_ws()
        while self.pos < len(self.source):
            keyword = self._peek_keyword()
            if keyword == "meta":
                pact.meta = self._parse_meta()
            elif keyword == "context":
                pact.context = self._parse_context()
            elif keyword == "type":
                pact.types.append(self._parse_type_def())
            elif keyword == "intent":
                pact.intents.append(self._parse_intent())
            elif keyword == "flow":
                pact.flows.append(self._parse_flow())
            else:
                self._error(f"Unexpected keyword: '{keyword}'")
            self._skip_ws()
        return pact

    # === Helpers ===

    def _error(self, msg: str):
        raise PactParseError(msg, self.line, self.col)

    def _skip_ws(self):
        """Skip whitespace and comments."""
        while self.pos < len(self.source):
            if self.source[self.pos] in ' \t\r':
                self.pos += 1
                self.col += 1
            elif self.source[self.pos] == '\n':
                self.pos += 1
                self.line += 1
                self.col = 1
            elif self.source[self.pos] == '#':
                # Skip to end of line
                while self.pos < len(self.source) and self.source[self.pos] != '\n':
                    self.pos += 1
            else:
                break

    def _peek_keyword(self) -> str:
        """Peek at the next identifier without consuming it."""
        self._skip_ws()
        m = re.match(r'[a-zA-Z_][a-zA-Z0-9_]*', self.source[self.pos:])
        if m:
            return m.group(0)
        return ""

    def _expect_keyword(self, keyword: str):
        self._skip_ws()
        if self.source[self.pos:self.pos+len(keyword)] != keyword:
            self._error(f"Expected '{keyword}', got '{self.source[self.pos:self.pos+20]}'")
        self.pos += len(keyword)
        self.col += len(keyword)

    def _expect_char(self, ch: str):
        self._skip_ws()
        if self.pos >= len(self.source) or self.source[self.pos] != ch:
            actual = self.source[self.pos] if self.pos < len(self.source) else "EOF"
            self._error(f"Expected '{ch}', got '{actual}'")
        self.pos += 1
        self.col += 1

    def _read_ident(self) -> str:
        self._skip_ws()
        m = re.match(r'[a-zA-Z_][a-zA-Z0-9_.]*', self.source[self.pos:])
        if not m:
            self._error(f"Expected identifier at '{self.source[self.pos:self.pos+20]}'")
        self.pos += len(m.group(0))
        self.col += len(m.group(0))
        return m.group(0)

    def _read_string(self) -> str:
        self._skip_ws()
        if self.source[self.pos] != '"':
            self._error(f"Expected string, got '{self.source[self.pos]}'")
        self.pos += 1
        self.col += 1
        result = []
        while self.pos < len(self.source) and self.source[self.pos] != '"':
            if self.source[self.pos] == '\\':
                self.pos += 1
                self.col += 1
                if self.pos < len(self.source):
                    escape_map = {'n': '\n', 't': '\t', '"': '"', '\\': '\\'}
                    result.append(escape_map.get(self.source[self.pos], self.source[self.pos]))
            else:
                if self.source[self.pos] == '\n':
                    self.line += 1
                    self.col = 0
                result.append(self.source[self.pos])
            self.pos += 1
            self.col += 1
        if self.pos >= len(self.source):
            self._error("Unterminated string")
        self.pos += 1  # closing quote
        self.col += 1
        return ''.join(result)

    def _read_number(self) -> float:
        self._skip_ws()
        m = re.match(r'-?[0-9]+(?:\.[0-9]+)?', self.source[self.pos:])
        if not m:
            self._error("Expected number")
        self.pos += len(m.group(0))
        self.col += len(m.group(0))
        val = m.group(0)
        return float(val) if '.' in val else int(val)

    def _peek_char(self) -> str:
        self._skip_ws()
        if self.pos >= len(self.source):
            return ""
        return self.source[self.pos]

    def _read_expression(self) -> str:
        """Read an expression until we hit a known keyword boundary or closing brace.

        Expressions are opaque strings in v0.1 — they get passed through
        to the Python emitter as-is.
        """
        self._skip_ws()
        start = self.pos
        depth = 0
        # Read until we hit a line that starts with a keyword boundary
        while self.pos < len(self.source):
            ch = self.source[self.pos]
            if ch == '(' or ch == '[':
                depth += 1
                self.pos += 1
            elif ch == ')' or ch == ']':
                depth -= 1
                self.pos += 1
            elif ch == '"':
                # Skip over strings within expressions
                self.pos += 1
                while self.pos < len(self.source) and self.source[self.pos] != '"':
                    if self.source[self.pos] == '\\':
                        self.pos += 1
                    self.pos += 1
                if self.pos < len(self.source):
                    self.pos += 1
            elif ch == '\n' and depth == 0:
                # Check if next non-whitespace is a keyword boundary
                rest = self.source[self.pos+1:].lstrip(' \t')
                boundary_keywords = [
                    'else:', 'reason:', 'tag:', 'tolerance:', 'when:',
                    'assert:', 'require:', 'forbid:', 'prefer:',
                    'intent ', 'type ', 'flow ', 'meta ', 'context ',
                    'inputs ', 'outputs ', 'constraints ', 'guarantees ',
                    'implementation ', 'explain ', 'feedback ',
                    'description:', 'step ',
                    '}',
                ]
                if any(rest.startswith(kw) for kw in boundary_keywords):
                    break
                self.pos += 1
                self.line += 1
                self.col = 1
            elif ch == '}' and depth == 0:
                break
            else:
                self.pos += 1
                self.col += 1

        expr = self.source[start:self.pos].strip()
        if not expr:
            self._error("Expected expression")
        return expr

    # === Block Parsers ===

    def _parse_meta(self) -> MetaBlock:
        self._expect_keyword("meta")
        self._expect_char("{")
        meta = MetaBlock()
        while self._peek_char() != "}":
            key = self._read_ident()
            self._expect_char(":")
            value = self._read_string()
            meta.fields[key] = value
        self._expect_char("}")
        return meta

    def _parse_context(self) -> ContextBlock:
        self._expect_keyword("context")
        self._expect_char("{")
        ctx = ContextBlock()
        while self._peek_char() != "}":
            section = self._peek_keyword()
            if section == "knowledge":
                self._expect_keyword("knowledge")
                self._expect_char("{")
                while self._peek_char() != "}":
                    ctx.knowledge.append(self._read_string())
                self._expect_char("}")
            elif section == "assumptions":
                self._expect_keyword("assumptions")
                self._expect_char("{")
                while self._peek_char() != "}":
                    ctx.assumptions.append(self._read_string())
                self._expect_char("}")
            elif section == "references":
                self._expect_keyword("references")
                self._expect_char("{")
                while self._peek_char() != "}":
                    key = self._read_ident()
                    self._expect_char(":")
                    val = self._read_string()
                    ctx.references[key] = val
                self._expect_char("}")
            else:
                self._error(f"Unknown context section: '{section}'")
        self._expect_char("}")
        return ctx

    def _parse_type_expr(self) -> TypeExpr:
        """Parse a type expression like Float[0.0..1.0], List<Record>, etc."""
        name = self._read_ident()

        # Check for generic types: List<T>, Map<K,V>, Optional<T>, Set<T>
        generic_names = {"List", "Set", "Map", "Optional"}
        if name in generic_names and self._peek_char() == "<":
            self._expect_char("<")
            args = [self._parse_type_expr()]
            while self._peek_char() == ",":
                self._expect_char(",")
                args.append(self._parse_type_expr())
            self._expect_char(">")
            expr = TypeExpr(
                base=name,
                is_generic=True,
                generic_name=name,
                generic_args=args,
            )
        else:
            expr = TypeExpr(base=name)

        # Check for bounds: [0.0..1.0], [/regex/], ["a" | "b"], [1..]
        if self._peek_char() == "[":
            self._expect_char("[")
            self._skip_ws()
            if self.source[self.pos] == '/':
                # Pattern bound
                self.pos += 1
                pattern_start = self.pos
                while self.pos < len(self.source) and self.source[self.pos] != '/':
                    self.pos += 1
                pattern = self.source[pattern_start:self.pos]
                self.pos += 1  # closing /
                expr.bounds = TypeBounds(pattern=pattern)
            elif self.source[self.pos] == '"':
                # Enum bound
                values = [self._read_string()]
                while self._peek_char() == "|":
                    self._expect_char("|")
                    values.append(self._read_string())
                expr.bounds = TypeBounds(enum_values=values)
            else:
                # Range bound: N..M or N..
                low = self._read_number()
                self._skip_ws()
                if self.source[self.pos:self.pos+2] == '..':
                    self.pos += 2
                    self.col += 2
                    self._skip_ws()
                    if self._peek_char() == ']':
                        expr.bounds = TypeBounds(min_only=low)
                    else:
                        high = self._read_number()
                        expr.bounds = TypeBounds(range_min=low, range_max=high)
                else:
                    self._error("Expected '..' in range bound")
            self._expect_char("]")

        return expr

    def _parse_type_def(self) -> TypeDef:
        self._expect_keyword("type")
        name = self._read_ident()

        # Check for alias: type X = BaseType[...]
        if self._peek_char() == "=":
            self._expect_char("=")
            alias = self._parse_type_expr()
            td = TypeDef(name=name, alias_of=alias)
            # Optional meta block
            if self._peek_char() == "{":
                self._expect_char("{")
                while self._peek_char() != "}":
                    key = self._read_ident()
                    self._expect_char(":")
                    val = self._read_string()
                    td.meta[key] = val
                self._expect_char("}")
            return td

        # Struct-style type: type X { field: Type -> "desc" }
        self._expect_char("{")
        fields = []
        while self._peek_char() != "}":
            field_name = self._read_ident()
            self._expect_char(":")
            field_type = self._parse_type_expr()
            annotation = None
            if self._peek_char() == "-":
                # Check for -> annotation
                if self.source[self.pos:self.pos+2] == "->":
                    self.pos += 2
                    self.col += 2
                    annotation = self._read_string()
            fields.append(TypeField(name=field_name, type_expr=field_type, annotation=annotation))
        self._expect_char("}")
        return TypeDef(name=name, fields=fields)

    def _parse_intent(self) -> IntentBlock:
        self._expect_keyword("intent")
        name = self._read_ident()
        self._expect_char("{")
        intent = IntentBlock(name=name)

        while self._peek_char() != "}":
            section = self._peek_keyword()
            if section == "description":
                self._expect_keyword("description")
                self._expect_char(":")
                intent.description = self._read_string()
            elif section == "inputs":
                self._expect_keyword("inputs")
                self._expect_char("{")
                while self._peek_char() != "}":
                    intent.inputs.append(self._parse_typed_field())
                self._expect_char("}")
            elif section == "outputs":
                self._expect_keyword("outputs")
                self._expect_char("{")
                while self._peek_char() != "}":
                    intent.outputs.append(self._parse_typed_field())
                self._expect_char("}")
            elif section == "constraints":
                self._expect_keyword("constraints")
                self._expect_char("{")
                while self._peek_char() != "}":
                    intent.constraints.append(self._parse_constraint())
                self._expect_char("}")
            elif section == "guarantees":
                self._expect_keyword("guarantees")
                self._expect_char("{")
                while self._peek_char() != "}":
                    intent.guarantees.append(self._parse_guarantee())
                self._expect_char("}")
            elif section == "implementation":
                self._expect_keyword("implementation")
                self._expect_char("{")
                # Skip implementation content for v0.1
                depth = 1
                while depth > 0 and self.pos < len(self.source):
                    if self.source[self.pos] == '{':
                        depth += 1
                    elif self.source[self.pos] == '}':
                        depth -= 1
                    if depth > 0:
                        self.pos += 1
                self.pos += 1  # consume final }
            elif section == "explain":
                self._expect_keyword("explain")
                self._expect_char("{")
                depth = 1
                while depth > 0 and self.pos < len(self.source):
                    if self.source[self.pos] == '{':
                        depth += 1
                    elif self.source[self.pos] == '}':
                        depth -= 1
                    if depth > 0:
                        self.pos += 1
                self.pos += 1
            elif section == "feedback":
                self._expect_keyword("feedback")
                self._expect_char("{")
                depth = 1
                while depth > 0 and self.pos < len(self.source):
                    if self.source[self.pos] == '{':
                        depth += 1
                    elif self.source[self.pos] == '}':
                        depth -= 1
                    if depth > 0:
                        self.pos += 1
                self.pos += 1
            else:
                self._error(f"Unknown intent section: '{section}'")

        self._expect_char("}")
        return intent

    def _parse_typed_field(self) -> TypeField:
        name = self._read_ident()
        self._expect_char(":")
        type_expr = self._parse_type_expr()
        annotation = None
        if self._peek_char() == "-":
            if self.source[self.pos:self.pos+2] == "->":
                self.pos += 2
                self.col += 2
                annotation = self._read_string()
        return TypeField(name=name, type_expr=type_expr, annotation=annotation)

    def _parse_constraint(self) -> Constraint:
        kind = self._read_ident()  # require, forbid, prefer
        if kind not in ("require", "forbid", "prefer"):
            self._error(f"Expected 'require', 'forbid', or 'prefer', got '{kind}'")
        self._expect_char(":")
        expression = self._read_expression()

        else_msg = None
        reason = None
        while self._peek_keyword() in ("else", "reason"):
            kw = self._read_ident()
            self._expect_char(":")
            val = self._read_string()
            if kw == "else":
                else_msg = val
            elif kw == "reason":
                reason = val

        return Constraint(kind=kind, expression=expression, else_msg=else_msg, reason=reason)

    def _parse_guarantee(self) -> Guarantee:
        self._expect_keyword("assert")
        self._expect_char(":")
        expression = self._read_expression()

        tag = ""
        reason = None
        tolerance = None
        when_condition = None

        while self._peek_keyword() in ("tag", "reason", "tolerance", "when"):
            kw = self._read_ident()
            self._expect_char(":")
            if kw == "tag":
                tag = self._read_string()
            elif kw == "reason":
                reason = self._read_string()
            elif kw == "tolerance":
                tolerance = float(self._read_number())
            elif kw == "when":
                when_condition = self._read_expression()

        return Guarantee(
            expression=expression, tag=tag, reason=reason,
            tolerance=tolerance, when_condition=when_condition,
        )

    def _parse_flow(self) -> FlowBlock:
        self._expect_keyword("flow")
        name = self._read_ident()
        self._expect_char("{")
        flow = FlowBlock(name=name)

        while self._peek_char() != "}":
            kw = self._peek_keyword()
            if kw == "description":
                self._expect_keyword("description")
                self._expect_char(":")
                flow.description = self._read_string()
            elif kw == "step":
                self._expect_keyword("step")
                step_name = self._read_ident()
                self._expect_char(":")
                intent_ref = self._read_ident()
                requires = None
                annotation = None
                if self._peek_keyword() == "requires":
                    self._expect_keyword("requires")
                    self._expect_char(":")
                    requires = self._read_expression()
                if self._peek_char() == "-":
                    if self.source[self.pos:self.pos+2] == "->":
                        self.pos += 2
                        self.col += 2
                        annotation = self._read_string()
                flow.steps.append(FlowStep(
                    name=step_name, intent_ref=intent_ref,
                    requires=requires, annotation=annotation,
                ))
            elif kw == "guarantees":
                self._expect_keyword("guarantees")
                self._expect_char("{")
                while self._peek_char() != "}":
                    flow.guarantees.append(self._parse_guarantee())
                self._expect_char("}")
            else:
                self._error(f"Unknown flow section: '{kw}'")

        self._expect_char("}")
        return flow


def parse_pact_string(source: str, filename: str = "<string>") -> PactFile:
    """Parse a Pact source string into an AST."""
    parser = PactParser(source, filename)
    pact = parser.parse()
    pact.source_path = filename
    return pact


def parse_pact_file(path: str) -> PactFile:
    """Parse a .pact file into an AST."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Pact file not found: {path}")
    source = p.read_text()
    pact = parse_pact_string(source, str(p))
    pact.source_path = str(p)
    return pact
