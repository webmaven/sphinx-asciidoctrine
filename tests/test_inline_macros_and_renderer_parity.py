"""Tests for custom inline macros, rich-inline docstring fields, ReST parity, and Sphinx isolation."""

from __future__ import annotations

from types import SimpleNamespace

import asciidocstring
from asciidoctrine import parse_ast
from asciidoctrine.nodes import Text
from docutils import nodes
from docutils.frontend import get_default_settings
from docutils.utils import new_document
from sphinx import addnodes

from sphinx_asciidoctrine import AsciiDocParser, asciidoc_to_docutils
from sphinx_asciidoctrine.docutils_backend import DocutilsRenderer
from sphinx_asciidoctrine.parser import render_docstring_to_docutils
from sphinx_asciidoctrine.rest_serializer import (
    ReSTSerializerVisitor,
    docstring_to_rest,
)
from sphinx_asciidoctrine.rest_serializer import (
    __all__ as rest_all,
)
from sphinx_asciidoctrine.sphinx_ext import SphinxDocutilsRenderer


def test_asciidoc_parser_wires_extra_inline_macros_end_to_end() -> None:
    """AsciiDocParser forwards asciidoc_macro_handlers keys into Pass-2 extra_inline_macros."""

    def _badge_handler(node: object, resolver: object) -> Text:
        return Text(f"[BADGE:{getattr(node, 'target', '')}]")

    settings = get_default_settings()
    settings.env = SimpleNamespace(
        app=SimpleNamespace(
            srcdir=".",
            config=SimpleNamespace(
                asciidoc_macro_handlers={"badge": _badge_handler},
                asciidoc_allow_unconfined_includes=False,
            ),
        ),
        docname="index",
    )
    doc = new_document("<string>", settings=settings)
    AsciiDocParser().parse("See badge:beta[] now.\n", doc)
    assert "[BADGE:beta]" in doc.astext()

    # asciidoc_to_docutils() shares the same pipeline
    doc2 = asciidoc_to_docutils(
        "See badge:v1[] here.\n",
        macro_handlers={"badge": _badge_handler},
    )
    assert "[BADGE:v1]" in doc2.astext()


def test_docstring_fields_preserve_rich_description_inlines() -> None:
    """render_docstring_to_docutils() and docstring_to_rest() preserve inline code/emphasis in fields."""
    docstring = (
        "Summary paragraph.\n\n"
        "[parameters]\n"
        "`path` (str):: Path to a *valid* `config.toml` file.\n\n"
        "[returns]\n"
        "`dict`:: Parsed *configuration* mapping.\n"
    )
    doc = asciidocstring.parse(docstring)

    # Docutils path preserves literal & emphasis inline nodes inside field_body
    settings = get_default_settings()
    du_doc = new_document("<docstring>", settings=settings)
    render_docstring_to_docutils(doc, du_doc)
    literals = list(du_doc.findall(nodes.literal))
    strongs = list(du_doc.findall(nodes.strong))
    assert any(n.astext() == "config.toml" for n in literals)
    assert any(n.astext() == "valid" for n in strongs)
    assert any(n.astext() == "configuration" for n in strongs)

    # reST path preserves ``config.toml`` and **valid**
    rest = docstring_to_rest(doc)
    assert "``config.toml``" in rest
    assert "**valid**" in rest
    assert "**configuration**" in rest


def test_rest_serializer_parity_blocks_and_clean_all() -> None:
    """ReSTSerializerVisitor supports stem, quote, verse, sidebar, collapsible, and clean __all__."""
    assert rest_all == ["ReSTSerializerVisitor", "docstring_to_rest"]

    src = (
        "[stem]\n"
        "++++\n"
        "x^2 + y^2 = z^2\n"
        "++++\n\n"
        "[quote, Ada Lovelace]\n"
        "____\n"
        "Imagination is the discovering faculty.\n"
        "____\n\n"
        "[verse]\n"
        "____\n"
        "Line one\n"
        "Line two\n"
        "____\n\n"
        ".Note Title\n"
        "****\n"
        "Sidebar body.\n"
        "****\n\n"
        ".Details\n"
        "[%collapsible]\n"
        "====\n"
        "Hidden body.\n"
        "====\n"
    )
    ast = parse_ast(src)
    rest = ReSTSerializerVisitor().serialize(ast)
    assert ".. math::" in rest
    assert "x^2 + y^2 = z^2" in rest
    assert "-- Ada Lovelace" in rest
    assert "| Line one" in rest
    assert "| Line two" in rest
    assert ".. sidebar:: Note Title" in rest
    assert ".. container:: collapsible" in rest
    assert ".. rubric:: Details" in rest


def test_docutils_renderer_isolated_from_sphinx_addnodes() -> None:
    """Pure DocutilsRenderer emits standard Docutils nodes; SphinxDocutilsRenderer emits addnodes."""
    ast = parse_ast("See ((IndexEntry)) and xref:other.adoc[Other].\n")

    settings_pure = get_default_settings()
    settings_pure.env = SimpleNamespace(docname="index")
    du_pure = new_document("<pure>", settings=settings_pure)
    DocutilsRenderer(du_pure).visit(ast)
    assert list(du_pure.findall(addnodes.index)) == []
    assert list(du_pure.findall(addnodes.pending_xref)) == []

    settings_sphinx = get_default_settings()
    settings_sphinx.env = SimpleNamespace(docname="index")
    du_sphinx = new_document("<sphinx>", settings=settings_sphinx)
    SphinxDocutilsRenderer(du_sphinx).visit(ast)
    assert len(list(du_sphinx.findall(addnodes.index))) == 1
    assert len(list(du_sphinx.findall(addnodes.pending_xref))) == 1
