from __future__ import annotations

from typing import Any, ClassVar

import asciidocstring
from docutils import nodes
from docutils.parsers import Parser as DocutilsParser
from sphinx.util import logging as sphinx_logging

from sphinx_asciidoctrine.docutils_backend import DocutilsRenderer
from sphinx_asciidoctrine.rest_serializer import docstring_to_rest

logger = sphinx_logging.getLogger(__name__)


def translate_docstring_to_rest(
    inputstring: str, *, location: Any = None
) -> tuple[str, Exception | None]:
    """Translate an AsciiDoc docstring to reStructuredText, logging warnings on failure."""
    try:
        return docstring_to_rest(asciidocstring.parse(inputstring)), None
    except Exception as exc:
        logger.warning(
            "AsciiDoc Docstring Error: %s",
            exc,
            location=location,
        )
        return "", exc


def render_docstring_to_docutils(
    doc: asciidocstring.AsciiDocStringDocument, document: nodes.document
) -> None:
    """Render a parsed `AsciiDocStringDocument` directly into a Docutils document tree.

    Uses `DocutilsRenderer` for the AST body, avoiding a reST round-trip.
    """
    renderer = DocutilsRenderer(document)
    renderer.visit(doc.ast)


class Parser(DocutilsParser):
    """
    Docutils/Sphinx-compliant AsciiDoc parser class for docstrings (`sphinx-autodoc2`).
    Parses AsciiDoc docstrings via `asciidocstring` and renders directly to Docutils nodes.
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
