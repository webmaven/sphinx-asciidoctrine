from __future__ import annotations

from typing import Any, ClassVar

import asciidocstring
from docutils.parsers import Parser as DocutilsParser
from docutils.parsers.rst import Parser as RstParser
from sphinx.util import logging as sphinx_logging

logger = sphinx_logging.getLogger(__name__)


def translate_docstring_to_rest(
    inputstring: str, *, location: Any = None
) -> tuple[str, Exception | None]:
    """Translate an AsciiDoc docstring to reStructuredText, logging warnings on failure."""
    try:
        return asciidocstring.parse(inputstring).to_rest(), None
    except Exception as exc:
        logger.warning(
            "AsciiDoc Docstring Error: %s",
            exc,
            location=location,
        )
        return "", exc


class Parser(DocutilsParser):
    """
    Docutils/Sphinx-compliant AsciiDoc parser class for docstrings.
    Translates raw AsciiDoc text to reStructuredText (reST) and delegates parsing
    to Docutils' built-in reStructuredText parser.
    """

    supported: ClassVar[tuple[str, ...]] = ("asciidoc", "adoc")

    def parse(self, inputstring: str, document: Any) -> None:
        source_path = getattr(document, "attributes", {}).get("source", None)
        rst_text, err = translate_docstring_to_rest(inputstring, location=source_path)
        if err is not None:
            rst_text = f".. error:: AsciiDoc Docstring Error: {err}\n\n" + inputstring

        rst_parser = RstParser()
        rst_parser.parse(rst_text, document)
