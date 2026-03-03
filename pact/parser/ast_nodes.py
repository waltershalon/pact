"""AST node definitions for the Pact language."""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class MetaBlock:
    fields: dict[str, str] = field(default_factory=dict)

    @property
    def name(self) -> str:
        return self.fields.get("name", "unnamed")

    @property
    def version(self) -> str:
        return self.fields.get("version", "0.0.0")

    @property
    def domain(self) -> str:
        return self.fields.get("domain", "")

    @property
    def description(self) -> str:
        return self.fields.get("description", "")


@dataclass
class ContextBlock:
    knowledge: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    references: dict[str, str] = field(default_factory=dict)


@dataclass
class TypeBounds:
    range_min: Optional[float] = None
    range_max: Optional[float] = None
    pattern: Optional[str] = None
    enum_values: Optional[list[str]] = None
    min_only: Optional[float] = None  # for "1.." style bounds


@dataclass
class TypeExpr:
    base: str  # "Int", "Float", "String", "Bool", "DateTime", or custom type name
    bounds: Optional[TypeBounds] = None
    generic_args: list["TypeExpr"] = field(default_factory=list)
    is_generic: bool = False  # True for List<T>, Map<K,V>, etc.
    generic_name: Optional[str] = None  # "List", "Map", "Optional", etc.


@dataclass
class TypeField:
    name: str
    type_expr: TypeExpr
    annotation: Optional[str] = None


@dataclass
class TypeDef:
    name: str
    fields: list[TypeField] = field(default_factory=list)
    alias_of: Optional[TypeExpr] = None  # for "type X = String[...]"
    meta: dict[str, str] = field(default_factory=dict)


@dataclass
class Constraint:
    kind: str  # "require", "forbid", "prefer"
    expression: str
    else_msg: Optional[str] = None
    reason: Optional[str] = None


@dataclass
class Guarantee:
    expression: str
    tag: str = ""
    reason: Optional[str] = None
    tolerance: Optional[float] = None
    when_condition: Optional[str] = None


@dataclass
class IntentBlock:
    name: str
    description: str = ""
    inputs: list[TypeField] = field(default_factory=list)
    outputs: list[TypeField] = field(default_factory=list)
    constraints: list[Constraint] = field(default_factory=list)
    guarantees: list[Guarantee] = field(default_factory=list)
    implementation: dict[str, str] = field(default_factory=dict)
    feedback: list[dict] = field(default_factory=list)


@dataclass
class FlowStep:
    name: str
    intent_ref: str
    requires: Optional[str] = None
    annotation: Optional[str] = None


@dataclass
class FlowBlock:
    name: str
    description: str = ""
    steps: list[FlowStep] = field(default_factory=list)
    guarantees: list[Guarantee] = field(default_factory=list)


@dataclass
class PactFile:
    """Root AST node representing a complete .pact file."""
    meta: MetaBlock = field(default_factory=MetaBlock)
    context: ContextBlock = field(default_factory=ContextBlock)
    types: list[TypeDef] = field(default_factory=list)
    intents: list[IntentBlock] = field(default_factory=list)
    flows: list[FlowBlock] = field(default_factory=list)
    source_path: Optional[str] = None
