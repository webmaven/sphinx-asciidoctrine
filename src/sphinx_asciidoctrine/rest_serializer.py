"""AST visitor to serialize AsciiDoc docstrings to reStructuredText for Sphinx."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from asciidoctrine.nodes import (
    Admonition,
    Break,
    Button,
    Callout,
    DescriptionList,
    DescriptionListItem,
    Document,
    Example,
    Icon,
    IndexTerm,
    InlineImage,
    InlinePassthrough,
    InlineStem,
    Kbd,
    Listing,
    ListItem,
    Menu,
    Node,
    NodeVisitor,
    Open,
    Paragraph,
    Ref,
    Section,
    Span,
    Table,
    Text,
    ThematicBreak,
)
from asciidoctrine.nodes import (
    List as ASTList,
)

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


def is_semantic_or_lifecycle_block(node: Node) -> bool:
    """Return True if *node* is a semantic or lifecycle block extracted by asciidocstring."""
    for role in node.roles:
        if role.strip().lower() in _CONSUMED_ROLES:
            return True
    attrs = node.attributes
    style = attrs.get("style")
    if isinstance(style, str) and style.strip().lower() in _CONSUMED_ROLES:
        return True
    for key in ("1", "role"):
        val = attrs.get(key)
        if isinstance(val, str) and val.strip().lower() in _CONSUMED_ROLES:
            return True
    if (
        isinstance(node, Admonition)
        and node.variant.strip().lower() in _LIFECYCLE_BLOCK_ROLES
    ):
        return True
    for cand in _CONSUMED_ROLES:
        if node.has_marker(cand):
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
    """Render narrative and examples directly when *doc.has_ast* is False."""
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
    if doc.has_ast:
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

    if doc.is_experimental:
        parts.append(
            _format_rest_directive(
                "warning",
                "",
                "Experimental: This API is experimental and subject to change.",
            )
        )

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
        self._footnotes: list[tuple[str | None, list[Node]]] = []
        self._footnote_ids: set[str] = set()
        self._inline_images: list[tuple[str, str, str]] = []
        self._skip_semantic_blocks = skip_semantic_blocks

    def serialize(self, node: Node) -> str:
        """Reset state, walk AST, and return reST representation.

        [parameters]
        `node` (Node):: The root AST node or document hierarchy to serialize.

        [returns]
        `str`:: Sphinx-compatible reStructuredText string.
        """
        self.output = []
        self._indent_level = 0
        self._current_list_depth = 0
        self._footnotes = []
        self._footnote_ids = set()
        self._inline_images = []
        self.visit(node)

        if self._inline_images:
            self.output.append("\n")
            for sub_name, target, alt in self._inline_images:
                self.output.append(f".. |{sub_name}| image:: {target}\n")
                if alt:
                    self.output.append(f"   :alt: {alt}\n")

        if self._footnotes:
            self.output.append("\n")
            for fn_id, inlines in self._footnotes:
                content = self._render_inlines(inlines)
                if fn_id:
                    self.output.append(f".. [{fn_id}] {content}\n")
                else:
                    self.output.append(f".. [#] {content}\n")

        # Strip excess trailing newlines from end of document
        return "".join(self.output).rstrip() + "\n"

    def _render_inlines(self, inlines: Sequence[Node]) -> str:
        """Render a sequence of inline nodes without duplicating break newlines."""
        parts: list[str] = []
        for idx, sub in enumerate(inlines):
            if isinstance(sub, Break):
                nxt = inlines[idx + 1] if idx + 1 < len(inlines) else None
                if isinstance(nxt, Text) and nxt.value.startswith("\n"):
                    continue
            parts.append(self.render_inline(sub))
        return "".join(parts)

    def render_inline(self, node: Node) -> str:
        """Recursively render inline nodes and format their styles.

        [parameters]
        `node` (Node):: Inline AST node to render as formatted text.

        [returns]
        `str`:: Formatted reStructuredText inline string representation.
        """
        if isinstance(node, Text):
            return self._render_inline_text(node)
        if isinstance(node, Span):
            return self._render_inline_span(node)
        if isinstance(node, Ref):
            return self._render_inline_ref(node)
        if isinstance(node, InlineStem):
            if not node.value:
                return ""
            if node.variant in ("latexmath", "latex"):
                return f":math:`{node.value}`"
            return f"``{node.value}``"
        if isinstance(node, InlinePassthrough):
            if node.value:
                return str(node.value)
            return self._render_inlines(node.inlines)
        if isinstance(node, InlineImage):
            sub_name = f"img_{len(self._inline_images) + 1}"
            self._inline_images.append((sub_name, node.target, node.alt))
            return f"|{sub_name}|"
        if isinstance(node, Icon):
            return node.alt or f"``{node.target}``"
        if isinstance(node, Kbd):
            return f":kbd:`{'+'.join(node.value)}`"
        if isinstance(node, Button):
            return f":guilabel:`{node.value}`"
        if isinstance(node, Menu):
            menu_parts = [node.menu, *node.items]
            return f":menuselection:`{' --> '.join(menu_parts)}`"
        if isinstance(node, Callout):
            return f"({node.value})"
        if isinstance(node, Break):
            return "\n"
        if isinstance(node, IndexTerm):
            if node.variant == "flow_double":
                return self._render_inlines(node.inlines) or node.primary
            joined = "; ".join(t for t in node.terms if t)
            return f":index:`{joined}`" if joined else ""
        return node.plain_text if isinstance(node, Node) else ""

    def _render_inline_text(self, node: Text) -> str:
        return str(node.value)

    def _render_inline_span(self, node: Span) -> str:
        content = self._render_inlines(node.inlines)
        if node.variant == "strong":
            return f"**{content}**"
        if node.variant == "emphasis":
            return f"*{content}*"
        if node.variant == "code":
            return f"``{content}``"
        if node.variant == "superscript":
            return f":sup:`{content}`"
        if node.variant == "subscript":
            return f":sub:`{content}`"
        return content

    def _render_inline_ref(self, node: Ref) -> str:
        if node.variant == "footnote":
            target = node.target
            if target:
                if node.inlines:
                    if target not in self._footnote_ids:
                        self._footnote_ids.add(target)
                        self._footnotes.append((target, node.inlines))
                return f"[{target}]_"
            self._footnotes.append((None, node.inlines))
            return "[#]_"
        content = self._render_inlines(node.inlines)
        return f"`{content} <{node.target}>`_"

    def visit_document(self, node: Document) -> None:
        """Render Document header title and traverse block content."""
        if node.header and node.header.title:
            title_text = self._render_inlines(node.header.title.inlines)
            underline = "=" * len(title_text)
            self.output.append(f"{title_text}\n{underline}\n\n")

        for block in node.blocks:
            self.visit(block)

    def visit_section(self, node: Section) -> None:
        """Render Section title with standard depth-based underline indicators."""
        if self._skip_semantic_blocks and is_semantic_or_lifecycle_block(node):
            return
        level = node.level
        # Underline character mapping: depth 0 is Document (=), depth 1 is Section (-)
        char_map = {0: "=", 1: "-", 2: "~", 3: "^"}
        underline_char = char_map.get(level, "-")

        if node.title:
            title_text = self._render_inlines(node.title.inlines)
            underline = underline_char * len(title_text)
            self.output.append(f"{title_text}\n{underline}\n\n")

        for block in node.blocks:
            self.visit(block)

    def visit_paragraph(self, node: Paragraph) -> None:
        """Render a plain paragraph with the current block level indentation."""
        if self._skip_semantic_blocks and is_semantic_or_lifecycle_block(node):
            return
        content = self._render_inlines(node.inlines)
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

    def visit_listing(self, node: Listing) -> None:
        """Render code block listing using Sphinx-standard code-block directives."""
        lang = node.attributes.get("language", "python")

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

    def visit_list(self, node: ASTList) -> None:
        """Render bullets and handle list level nesting contexts."""
        old_depth = self._current_list_depth
        self._current_list_depth += 1

        for item in node.items:
            self.visit(item)

        self._current_list_depth = old_depth
        self._ensure_blank_line()

    def visit_listitem(self, node: ListItem) -> None:
        """Render list item formatting, preserving ordered vs unordered marker."""
        indent_size = (self._current_list_depth - 1) * 2
        indent = " " * indent_size

        content = ""
        if node.principal:
            content = self._render_inlines(node.principal)

        marker = node.marker or "*"
        is_ordered = marker.startswith(".") or marker[0].isdigit()
        bullet = "#." if is_ordered else "*"

        self.output.append(f"{indent}{bullet} {content}\n")

        # Render nested block children under this item
        old_indent = self._indent_level
        self._indent_level += indent_size + 2
        for block in node.blocks:
            self.visit(block)
        self._indent_level = old_indent

    def visit_descriptionlist(self, node: DescriptionList) -> None:
        """Render description lists."""
        if self._skip_semantic_blocks and is_semantic_or_lifecycle_block(node):
            return
        for item in node.items:
            self.visit(item)

    def visit_open(self, node: Open) -> None:
        """Render open blocks, skipping semantic/lifecycle blocks when configured."""
        if self._skip_semantic_blocks and is_semantic_or_lifecycle_block(node):
            return
        self.generic_visit(node)

    def visit_example(self, node: Example) -> None:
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

    def visit_descriptionlistitem(self, node: DescriptionListItem) -> None:
        """Render a single description list item (definition)."""
        for term in node.terms:
            term_text = self._render_inlines(term.inlines)
            self.output.append(f"{term_text}\n")

        old_indent = self._indent_level
        # reST standard definition block is indented by 3 spaces
        self._indent_level += 3
        for block in node.blocks:
            self.visit(block)
        self._indent_level = old_indent
        self._ensure_blank_line()

    def visit_admonition(self, node: Admonition) -> None:
        """Render standard admonition blocks."""
        if self._skip_semantic_blocks and is_semantic_or_lifecycle_block(node):
            return
        indent = " " * self._indent_level
        variant = node.variant.lower()
        self.output.append(f"{indent}.. {variant}::\n\n")

        old_indent = self._indent_level
        self._indent_level += 3
        for block in node.blocks:
            self.visit(block)
        self._indent_level = old_indent

    def visit_thematic_break(self, node: ThematicBreak) -> None:
        """Render thematic breaks (horizontal lines)."""
        indent = " " * self._indent_level
        self.output.append(f"{indent}----\n\n")

    def _serialize_embedded_block(self, block: Node) -> str:
        """Serialize *block* into a temporary buffer while sharing document footnotes/images."""
        saved_output = self.output
        saved_indent = self._indent_level
        saved_list_depth = self._current_list_depth
        self.output = []
        self._indent_level = 0
        self._current_list_depth = 0
        try:
            self.visit(block)
            return "".join(self.output).strip()
        finally:
            self.output = saved_output
            self._indent_level = saved_indent
            self._current_list_depth = saved_list_depth

    def visit_table(self, node: Table) -> None:
        """Render table blocks using Sphinx list-table directives."""
        indent = " " * self._indent_level
        title = ""
        if node.title_text:
            title = f" {node.title_text}"
        elif node.title:
            title_text = self._render_inlines(node.title.inlines)
            title = f" {title_text}"

        sections = node.partition_rows()
        self.output.append(f"{indent}.. list-table::{title}\n")
        if sections.header:
            self.output.append(f"{indent}   :header-rows: {len(sections.header)}\n")
        self.output.append("\n")

        body_indent = " " * (self._indent_level + 3)
        continuation_indent = body_indent + "    "

        all_rows = (*sections.header, *sections.body, *sections.footer)
        for row in all_rows:
            for col_idx, cell in enumerate(row.cells):
                cell_parts: list[str] = []
                for b in cell.blocks:
                    if isinstance(b, Paragraph):
                        rendered = self._render_inlines(b.inlines).strip()
                    else:
                        rendered = self._serialize_embedded_block(b)
                    if rendered:
                        cell_parts.append(rendered)
                cell_text = "\n\n".join(cell_parts).strip()
                prefix = "* - " if col_idx == 0 else "  - "
                lines = cell_text.splitlines()
                if lines:
                    self.output.append(f"{body_indent}{prefix}{lines[0]}\n")
                    for extra_line in lines[1:]:
                        if extra_line:
                            self.output.append(f"{continuation_indent}{extra_line}\n")
                        else:
                            self.output.append("\n")
                else:
                    self.output.append(f"{body_indent}{prefix}\n")
        self.output.append("\n")
