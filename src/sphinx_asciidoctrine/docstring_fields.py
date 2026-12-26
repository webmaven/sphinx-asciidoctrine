"""Shared Sphinx field and lifecycle-directive extraction for ``asciidocstring`` models."""

from __future__ import annotations

from typing import TYPE_CHECKING

import asciidocstring

if TYPE_CHECKING:
    from asciidocstring import AsciiDocstringDocument
    from asciidoctrine.nodes import Node

__all__ = [
    "is_semantic_or_lifecycle_block",
    "iter_semantic_fields",
    "iter_version_directives",
]


def is_semantic_or_lifecycle_block(node: Node) -> bool:
    """Return True if *node* is a semantic or lifecycle block extracted by asciidocstring."""
    return asciidocstring.classify_block(node) is not None


def iter_semantic_fields(doc: AsciiDocstringDocument) -> list[tuple[str, str]]:
    """Build native Sphinx info-field ``(field_name, body)`` pairs from *doc*."""
    fields: list[tuple[str, str]] = []

    for param in doc.parameters:
        fields.append((f"param {param.name}", param.description))
        if param.type_name:
            fields.append((f"type {param.name}", param.type_name))

    for attr in doc.attributes:
        fields.append((f"ivar {attr.name}", attr.description))
        if attr.type_name:
            fields.append((f"vartype {attr.name}", attr.type_name))

    for rec in doc.receives:
        body = (
            f"({rec.type_name}) {rec.description}".strip()
            if rec.type_name
            else rec.description
        )
        fields.append(("receives", body))

    for ret in doc.returns:
        body = (
            f"{ret.name}: {ret.description}".strip(": ")
            if ret.name
            else ret.description
        )
        fields.append(("returns", body))
        if ret.type_name:
            fields.append(("rtype", ret.type_name))

    for yld in doc.yields:
        body = (
            f"{yld.name}: {yld.description}".strip(": ")
            if yld.name
            else yld.description
        )
        fields.append(("yields", body))
        if yld.type_name and not doc.returns:
            fields.append(("rtype", yld.type_name))

    for exc in doc.raises:
        fname = f"raises {exc.type_name}" if exc.type_name else "raises"
        fields.append((fname, exc.description))

    for warn in doc.warns:
        fname = f"warns {warn.type_name}" if warn.type_name else "warns"
        fields.append((fname, warn.description))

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
