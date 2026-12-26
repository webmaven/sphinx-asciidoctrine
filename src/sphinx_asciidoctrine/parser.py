from __future__ import annotations

from typing import Any, ClassVar

import asciidocstring
from docutils import nodes
from docutils.parsers import Parser as DocutilsParser
from sphinx import addnodes
from sphinx.util import logging as sphinx_logging

from sphinx_asciidoctrine.docstring_fields import (
    is_semantic_or_lifecycle_block,
    iter_semantic_fields,
    iter_version_directives,
)
from sphinx_asciidoctrine.docutils_backend import DocutilsRenderer
from sphinx_asciidoctrine.rest_serializer import docstring_to_rest

logger = sphinx_logging.getLogger(__name__)


def translate_docstring_to_rest(
    inputstring: str, *, location: Any = None
) -> tuple[str, Exception | None]:
    """Translate a docstring to reStructuredText, logging warnings on failure."""
    try:
        return docstring_to_rest(asciidocstring.parse(inputstring)), None
    except Exception as exc:
        logger.warning(
            "AsciiDoc Docstring Error: %s",
            exc,
            location=location,
        )
        return "", exc


class _DocstringDocutilsRenderer(DocutilsRenderer):
    """DocutilsRenderer that skips semantic/lifecycle blocks rendered from models."""

    def visit(self, node: Any, **kwargs: Any) -> Any:
        if is_semantic_or_lifecycle_block(node):
            return None
        return super().visit(node, **kwargs)


def render_docstring_to_docutils(
    doc: asciidocstring.AsciiDocstringDocument, document: nodes.document
) -> None:
    """Render a parsed `AsciiDocstringDocument` directly into a Docutils document tree.

    Renders general narrative and example blocks via `DocutilsRenderer` (or
    directly from semantic models when the AST is lazy) and emits native
    Sphinx info-field lists (`nodes.field_list`) and version directives
    (`sphinx.addnodes.versionmodified`) from `doc`'s semantic models.
    """
    if doc.has_ast:
        renderer = _DocstringDocutilsRenderer(document)
        renderer.visit(doc.ast)
    else:
        narrative = doc.description or doc.summary
        if narrative:
            for para in narrative.split("\n\n"):
                stripped = para.strip()
                if stripped:
                    document += nodes.paragraph("", stripped)
        for ex in doc.examples:
            block = nodes.literal_block(ex.code, ex.code)
            block["language"] = ex.language or "python"
            document += block

    fields = iter_semantic_fields(doc)
    if fields:
        field_list = nodes.field_list()
        for fname, fbody in fields:
            field = nodes.field()
            field += nodes.field_name("", fname)
            body_node = nodes.field_body()
            if fbody:
                body_node += nodes.paragraph("", fbody)
            field += body_node
            field_list += field
        document += field_list

    for directive, version, note in iter_version_directives(doc):
        vm = addnodes.versionmodified("", type=directive, version=version)
        if note:
            vm += nodes.paragraph("", note)
        document += vm

    if doc.is_experimental:
        warn_node = nodes.warning(classes=["experimental"])
        warn_node += nodes.paragraph(
            "", "Experimental: This API is experimental and subject to change."
        )
        document += warn_node


class Parser(DocutilsParser):
    """
    Docutils/Sphinx-compliant AsciiDoc parser class for docstrings (`sphinx-autodoc2`).
    Parses AsciiDoc/Google/NumPy docstrings via `asciidocstring` and renders directly
    to Docutils nodes.
    """

    supported: ClassVar[tuple[str, ...]] = ("asciidoc", "adoc")

    def parse(self, inputstring: str, document: Any) -> None:
        source_path = getattr(document, "attributes", {}).get("source", None)
        try:
            doc = asciidocstring.parse(inputstring)
            render_docstring_to_docutils(doc, document)
        except Exception as exc:
            logger.warning(
                "AsciiDoc Docstring Error: %s",
                exc,
                location=source_path,
            )
            error = nodes.error(
                "", nodes.paragraph("", f"AsciiDoc Docstring Error: {exc}")
            )
            document += error
            if inputstring.strip():
                document += nodes.literal_block(inputstring, inputstring)
