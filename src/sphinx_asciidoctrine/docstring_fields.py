"""Shared Sphinx field and lifecycle-directive extraction for ``asciidocstring`` models."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import asciidocstring

if TYPE_CHECKING:
    from asciidocstring import AsciiDocstringDocument
    from asciidoctrine.nodes import InlineNode, Node

__all__ = [
    "SemanticFieldSpec",
    "is_semantic_or_lifecycle_block",
    "iter_semantic_fields",
    "iter_version_directives",
]


@dataclass(frozen=True, slots=True)
class SemanticFieldSpec:
    """Structured Sphinx info-field specification preserving inline AST nodes."""

    name: str
    text: str
    inlines: tuple[InlineNode, ...] = ()
    prefix: str = ""


def is_semantic_or_lifecycle_block(node: Node) -> bool:
    """Return True if *node* is a semantic or lifecycle block extracted by asciidocstring."""
    return asciidocstring.classify_block(node) is not None


def iter_semantic_fields(doc: AsciiDocstringDocument) -> list[SemanticFieldSpec]:
    """Build native Sphinx info-field specs from *doc*, preserving ``description_inlines``."""
    fields: list[SemanticFieldSpec] = []

    for param in doc.parameters:
        fields.append(
            SemanticFieldSpec(
                name=f"param {param.name}",
                text=param.description,
                inlines=param.description_inlines,
            )
        )
        if param.type_name:
            fields.append(
                SemanticFieldSpec(name=f"type {param.name}", text=param.type_name)
            )

    for attr in doc.attributes:
        fields.append(
            SemanticFieldSpec(
                name=f"ivar {attr.name}",
                text=attr.description,
                inlines=attr.description_inlines,
            )
        )
        if attr.type_name:
            fields.append(
                SemanticFieldSpec(name=f"vartype {attr.name}", text=attr.type_name)
            )

    for rec in doc.receives:
        prefix = f"({rec.type_name}) " if rec.type_name else ""
        body = f"{prefix}{rec.description}".strip()
        fields.append(
            SemanticFieldSpec(
                name="receives",
                text=body,
                inlines=rec.description_inlines,
                prefix=prefix if rec.description_inlines else "",
            )
        )

    for ret in doc.returns:
        prefix = f"{ret.name}: " if ret.name else ""
        body = f"{prefix}{ret.description}".strip(": ")
        fields.append(
            SemanticFieldSpec(
                name="returns",
                text=body,
                inlines=ret.description_inlines,
                prefix=prefix if ret.description_inlines else "",
            )
        )
        if ret.type_name:
            fields.append(SemanticFieldSpec(name="rtype", text=ret.type_name))

    for yld in doc.yields:
        prefix = f"{yld.name}: " if yld.name else ""
        body = f"{prefix}{yld.description}".strip(": ")
        fields.append(
            SemanticFieldSpec(
                name="yields",
                text=body,
                inlines=yld.description_inlines,
                prefix=prefix if yld.description_inlines else "",
            )
        )
        if yld.type_name and not doc.returns:
            fields.append(SemanticFieldSpec(name="rtype", text=yld.type_name))

    for exc in doc.raises:
        fname = f"raises {exc.type_name}" if exc.type_name else "raises"
        fields.append(
            SemanticFieldSpec(
                name=fname,
                text=exc.description,
                inlines=exc.description_inlines,
            )
        )

    for warn in doc.warns:
        fname = f"warns {warn.type_name}" if warn.type_name else "warns"
        fields.append(
            SemanticFieldSpec(
                name=fname,
                text=warn.description,
                inlines=warn.description_inlines,
            )
        )

    return fields


def iter_version_directives(
    doc: AsciiDocstringDocument,
) -> list[tuple[str, str, str]]:
    """Build Sphinx ``(directive, version, note)`` tuples from *doc* lifecycle models."""
    directives: list[tuple[str, str, str]] = []
    if doc.version_added is not None:
        directives.append(
            ("versionadded", doc.version_added.version, doc.version_added.note or "")
        )
    for vc in doc.version_changed:
        directives.append(("versionchanged", vc.version, vc.note or ""))
    if doc.deprecated is not None:
        directives.append(
            ("deprecated", doc.deprecated.version or "", doc.deprecated.reason or "")
        )
    return directives
