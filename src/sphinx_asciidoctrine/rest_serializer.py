"""AST visitor to serialize AsciiDoc docstrings to reStructuredText for Sphinx."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from asciidoctrine.nodes import NodeVisitor

if TYPE_CHECKING:
    from asciidocstring import AsciiDocStringDocument

__all__ = [
    "ReSTSerializerVisitor",
    "docstring_to_rest",
    "is_semantic_or_lifecycle_block",
    "iter_semantic_fields",
    "iter_version_directives",
]

_SEMANTIC_BLOCK_ROLES: frozenset[str] = frozenset(
    {
        "parameters",
        "params",
        "args",
        "arguments",
        "other_parameters",
        "other parameters",
        "returns",
        "return",
        "yields",
        "yield",
        "raises",
        "raise",
        "exceptions",
        "except",
        "receives",
        "receive",
        "warns",
        "warn",
        "warnings",
        "attributes",
        "attrs",
    }
)

_LIFECYCLE_BLOCK_ROLES: frozenset[str] = frozenset(
    {
        "versionadded",
        "versionchanged",
        "deprecated",
        "experimental",
    }
)

_CONSUMED_ROLES: frozenset[str] = _SEMANTIC_BLOCK_ROLES | _LIFECYCLE_BLOCK_ROLES


def is_semantic_or_lifecycle_block(node: Any) -> bool:
    """Return True if *node* is a semantic or lifecycle block extracted by asciidocstring."""
    roles = getattr(node, "roles", None) or ()
    for role in roles:
        if str(role).strip().lower() in _CONSUMED_ROLES:
            return True
    attrs = getattr(node, "attributes", None) or {}
    style = attrs.get("style")
    if isinstance(style, str) and style.strip().lower() in _CONSUMED_ROLES:
        return True
    for key in ("1", "role"):
        val = attrs.get(key)
        if isinstance(val, str) and val.strip().lower() in _CONSUMED_ROLES:
            return True
    variant = getattr(node, "variant", None)
    if isinstance(variant, str) and variant.strip().lower() in _LIFECYCLE_BLOCK_ROLES:
        return True
    has_marker = getattr(node, "has_marker", None)
    if callable(has_marker):
        for cand in _CONSUMED_ROLES:
            if has_marker(cand):
                return True
    return False


def iter_semantic_fields(doc: AsciiDocStringDocument) -> list[tuple[str, str]]:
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
    doc: AsciiDocStringDocument,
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


def _format_rest_field(name: str, body: str) -> str:
    lines = body.splitlines() if body else []
    if not lines:
        return f":{name}:\n"
    first = f":{name}: {lines[0].strip()}\n"
    rest = "".join(
        f"   {line.strip()}\n" if line.strip() else "\n" for line in lines[1:]
    )
    return first + rest


def _format_rest_directive(directive: str, version: str, note: str) -> str:
    arg = f" {version}" if version else ""
    header = f".. {directive}::{arg}\n"
    if not note:
        return header + "\n"
    body_lines = [
        f"   {line.strip()}" if line.strip() else "" for line in note.splitlines()
    ]
    return header + "\n" + "\n".join(body_lines) + "\n\n"


def _render_lazy_narrative_to_rest(doc: AsciiDocStringDocument) -> str:
    """Render narrative and examples directly when *doc._ast* is unmaterialized."""
    parts: list[str] = []
    narrative = doc.description or doc.summary
    if narrative:
        parts.append(narrative.strip() + "\n\n")
    for ex in doc.examples:
        lang = ex.language or "python"
        parts.append(f".. code-block:: {lang}\n\n")
        indented = "\n".join(
            f"   {line}" if line.strip() else "" for line in ex.code.splitlines()
        )
        parts.append(f"{indented}\n\n")
    return "".join(parts)


def docstring_to_rest(doc: AsciiDocStringDocument) -> str:
    """Serialize a parsed `AsciiDocStringDocument` into reStructuredText.

    Emits narrative and non-semantic blocks from the AST (or directly from
    semantic models when the AST is lazy) followed by native Sphinx info-field
    lists and version directives.

    [parameters]
    `doc` (AsciiDocStringDocument):: Parsed AsciiDoc docstring document.

    [returns]
    `str`:: Sphinx-compatible reStructuredText string.
    """
    parts: list[str] = []
    if getattr(doc, "_ast", None) is not None:
        visitor = ReSTSerializerVisitor(skip_semantic_blocks=True)
        body = visitor.serialize(doc.ast).strip()
        if body:
            parts.append(body + "\n\n")
    else:
        lazy_body = _render_lazy_narrative_to_rest(doc).strip()
        if lazy_body:
            parts.append(lazy_body + "\n\n")

    fields = iter_semantic_fields(doc)
    if fields:
        parts.append("".join(_format_rest_field(n, b) for n, b in fields) + "\n")

    directives = iter_version_directives(doc)
    if directives:
        parts.append("".join(_format_rest_directive(d, v, n) for d, v, n in directives))

    rendered = "".join(parts).rstrip()
    return rendered + "\n" if rendered else "\n"


class ReSTSerializerVisitor(NodeVisitor):
    """AST visitor to serialize parsed AsciiDoc to reStructuredText.

    Walks the asciidoctrine AST hierarchy and constructs Sphinx-compatible
    reStructuredText output with proper section adornments and directive syntax.
    """

    def __init__(self, *, skip_semantic_blocks: bool = False) -> None:
        self.output: list[str] = []
        self._indent_level = 0
        self._current_list_depth = 0
        self._footnotes: list[tuple[str | None, list[Any]]] = []
        self._footnote_ids: set[str] = set()
        self._skip_semantic_blocks = skip_semantic_blocks

    def serialize(self, node: Any) -> str:
        """Reset state, walk AST, and return reST representation.

        [parameters]
        `node` (Any):: The root AST node or document hierarchy to serialize.

        [returns]
        `str`:: Sphinx-compatible reStructuredText string.
        """
        self.output = []
        self._indent_level = 0
        self._current_list_depth = 0
        self._footnotes = []
        self._footnote_ids = set()
        self.visit(node)

        if self._footnotes:
            self.output.append("\n")
            for fn_id, inlines in self._footnotes:
                content = "".join(self.render_inline(sub) for sub in inlines)
                if fn_id:
                    self.output.append(f".. [{fn_id}] {content}\n")
                else:
                    self.output.append(f".. [#] {content}\n")

        # Strip excess trailing newlines from end of document
        return "".join(self.output).rstrip() + "\n"

    def render_inline(self, node: Any) -> str:
        """Recursively render inline nodes and format their styles.

        [parameters]
        `node` (Any):: Inline AST node to render as formatted text.

        [returns]
        `str`:: Formatted reStructuredText inline string representation.
        """
        if node.name == "text":
            return str(node.value)
        elif node.name == "span":
            content = "".join(self.render_inline(sub) for sub in node.inlines)
            if node.variant == "strong":
                return f"**{content}**"
            elif node.variant == "emphasis":
                return f"*{content}*"
            elif node.variant == "code":
                return f"``{content}``"
            return content
        elif node.name == "ref":
            variant = getattr(node, "variant", "")
            if variant == "footnote":
                target = getattr(node, "target", "")
                if target:
                    if node.inlines:
                        if target not in self._footnote_ids:
                            self._footnote_ids.add(target)
                            self._footnotes.append((target, node.inlines))
                    return f"[{target}]_"
                else:
                    self._footnotes.append((None, node.inlines))
                    return "[#]_"
            else:
                content = "".join(self.render_inline(sub) for sub in node.inlines)
                target = getattr(node, "target", "")
                return f"`{content} <{target}>`_"
        return ""

    def visit_document(self, node: Any) -> None:
        """Render Document header title and traverse block content."""
        if hasattr(node, "header") and node.header and node.header.title:
            title_text = "".join(
                self.render_inline(inline) for inline in node.header.title.inlines
            )
            underline = "=" * len(title_text)
            self.output.append(f"{title_text}\n{underline}\n\n")

        for block in node.blocks:
            self.visit(block)

    def visit_section(self, node: Any) -> None:
        """Render Section title with standard depth-based underline indicators."""
        if self._skip_semantic_blocks and is_semantic_or_lifecycle_block(node):
            return
        level = getattr(node, "level", 1)
        # Underline character mapping: depth 0 is Document (=), depth 1 is Section (-)
        char_map = {0: "=", 1: "-", 2: "~", 3: "^"}
        underline_char = char_map.get(level, "-")

        if node.title:
            title_text = "".join(
                self.render_inline(inline) for inline in node.title.inlines
            )
            underline = underline_char * len(title_text)
            self.output.append(f"{title_text}\n{underline}\n\n")

        for block in node.blocks:
            self.visit(block)

    def visit_paragraph(self, node: Any) -> None:
        """Render a plain paragraph with the current block level indentation."""
        if self._skip_semantic_blocks and is_semantic_or_lifecycle_block(node):
            return
        content = "".join(self.render_inline(inline) for inline in node.inlines)
        indent = " " * self._indent_level

        lines = []
        for line in content.splitlines():
            stripped = line.strip()
            if stripped:
                lines.append(f"{indent}{stripped}")
            else:
                lines.append("")

        indented_content = "\n".join(lines)
        self.output.append(f"{indented_content}\n\n")

    def visit_listing(self, node: Any) -> None:
        """Render code block listing using Sphinx-standard code-block directives."""
        attrs = node.attributes or {}
        lang = attrs.get("language", "python")

        content = node.plain_text

        indent = " " * self._indent_level
        self.output.append(f"{indent}.. code-block:: {lang}\n\n")

        body_indent = " " * (self._indent_level + 3)
        indented_lines = []
        for line in content.splitlines():
            if line.strip():
                indented_lines.append(f"{body_indent}{line}")
            else:
                indented_lines.append("")
        body = "\n".join(indented_lines)
        self.output.append(f"{body}\n\n")

    def visit_list(self, node: Any) -> None:
        """Render bullets and handle list level nesting contexts."""
        old_depth = self._current_list_depth
        self._current_list_depth += 1

        for item in node.items:
            self.visit(item)

        self._current_list_depth = old_depth
        self._ensure_blank_line()

    def visit_listitem(self, node: Any) -> None:
        """Render list item formatting, preserving ordered vs unordered marker."""
        indent_size = (self._current_list_depth - 1) * 2
        indent = " " * indent_size

        content = ""
        if hasattr(node, "principal") and node.principal:
            content = "".join(self.render_inline(inline) for inline in node.principal)

        marker = getattr(node, "marker", "*") or "*"
        is_ordered = marker.startswith(".") or (marker and marker[0].isdigit())
        bullet = "#." if is_ordered else "*"

        self.output.append(f"{indent}{bullet} {content}\n")

        # Render nested block children under this item
        old_indent = self._indent_level
        self._indent_level += indent_size + 2
        for block in node.blocks:
            self.visit(block)
        self._indent_level = old_indent

    def visit_descriptionlist(self, node: Any) -> None:
        """Render description lists."""
        if self._skip_semantic_blocks and is_semantic_or_lifecycle_block(node):
            return
        for item in node.items:
            self.visit(item)

    def visit_open(self, node: Any) -> None:
        """Render open blocks, skipping semantic/lifecycle blocks when configured."""
        if self._skip_semantic_blocks and is_semantic_or_lifecycle_block(node):
            return
        self.generic_visit(node)

    def visit_example(self, node: Any) -> None:
        """Render example blocks, skipping semantic/lifecycle blocks when configured."""
        if self._skip_semantic_blocks and is_semantic_or_lifecycle_block(node):
            return
        self.generic_visit(node)

    def _ensure_blank_line(self) -> None:
        """Ensure the output ends with exactly one blank line."""
        last_str = ""
        for s in reversed(self.output):
            if s:
                last_str = s
                break
        if not last_str:
            return

        trailing_newlines = len(last_str) - len(last_str.rstrip("\n"))
        if trailing_newlines == 0:
            self.output.append("\n\n")
        elif trailing_newlines == 1:
            self.output.append("\n")

    def visit_descriptionlistitem(self, node: Any) -> None:
        """Render a single description list item (definition)."""
        for term in node.terms:
            term_text = "".join(self.render_inline(inline) for inline in term.inlines)
            self.output.append(f"{term_text}\n")

        old_indent = self._indent_level
        # reST standard definition block is indented by 3 spaces
        self._indent_level += 3
        for block in node.blocks:
            self.visit(block)
        self._indent_level = old_indent
        self._ensure_blank_line()

    def visit_admonition(self, node: Any) -> None:
        """Render standard admonition blocks."""
        if self._skip_semantic_blocks and is_semantic_or_lifecycle_block(node):
            return
        indent = " " * self._indent_level
        variant = getattr(node, "variant", "note").lower()
        self.output.append(f"{indent}.. {variant}::\n\n")

        old_indent = self._indent_level
        self._indent_level += 3
        for block in getattr(node, "blocks", []):
            self.visit(block)
        self._indent_level = old_indent

    def visit_thematic_break(self, node: Any) -> None:
        """Render thematic breaks (horizontal lines)."""
        indent = " " * self._indent_level
        self.output.append(f"{indent}----\n\n")

    def visit_table(self, node: Any) -> None:
        """Render table blocks using Sphinx list-table directives."""
        indent = " " * self._indent_level
        title = ""
        if getattr(node, "title_text", None):
            title = f" {node.title_text}"
        elif hasattr(node, "title") and node.title:
            title_text = "".join(
                self.render_inline(inl) for inl in getattr(node.title, "inlines", [])
            )
            title = f" {title_text}"

        self.output.append(f"{indent}.. list-table::{title}\n\n")

        rows = getattr(node, "rows", [])
        body_indent = " " * (self._indent_level + 3)
        continuation_indent = body_indent + "    "

        for _row_idx, row in enumerate(rows):
            cells = getattr(row, "cells", [])
            for col_idx, cell in enumerate(cells):
                cell_blocks = getattr(cell, "blocks", [])
                cell_parts = []
                for b in cell_blocks:
                    inlines = getattr(b, "inlines", [])
                    cell_parts.append(
                        "".join(self.render_inline(inl) for inl in inlines).strip()
                    )
                cell_text = " ".join(cell_parts).strip()
                prefix = "* - " if col_idx == 0 else "  - "
                lines = cell_text.splitlines()
                if lines:
                    self.output.append(f"{body_indent}{prefix}{lines[0]}\n")
                    for extra_line in lines[1:]:
                        self.output.append(f"{continuation_indent}{extra_line}\n")
                else:
                    self.output.append(f"{body_indent}{prefix}\n")
        self.output.append("\n")
