"""Tests for Phase 5 Task 5.1 relocation, AsciiMath MathML, events, and macro_handlers."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import asciidocstring
from asciidoctrine.nodes import Paragraph, Text
from docutils import nodes
from docutils.frontend import get_default_settings
from docutils.utils import new_document

from sphinx_asciidoctrine import (
    AsciiDocParser,
    asciidoc_to_docutils,
    render_docstring_to_docutils,
    setup,
)
from sphinx_asciidoctrine.parser import Parser


def _make_doc() -> nodes.document:
    return new_document("<test>", settings=get_default_settings())


def test_asciimath_block_and_inline_render_to_mathml() -> None:
    doc = asciidoc_to_docutils(
        "[stem]\n++++\nx^2 + y^2 = z^2\n++++\n\nInline stem:[a/b] here.\n"
    )
    raw_nodes = list(doc.findall(nodes.raw))
    assert len(raw_nodes) == 2
    block_math = raw_nodes[0]
    inline_math = raw_nodes[1]
    assert block_math["format"] == "html"
    assert 'displaystyle="true"' in block_math.astext()
    assert "<math" in block_math.astext()
    assert inline_math["format"] == "html"
    assert "<math" in inline_math.astext()


def test_render_docstring_to_docutils_and_parser() -> None:
    doc = asciidocstring.parse("Summary line.\n\n*Bold* body.\n")
    du_doc = _make_doc()
    render_docstring_to_docutils(doc, du_doc)
    assert "Summary line." in du_doc.astext()
    assert list(du_doc.findall(nodes.strong))

    du_doc2 = _make_doc()
    Parser().parse("Another *bold* docstring.\n", du_doc2)
    assert "Another bold docstring." in du_doc2.astext()
    assert list(du_doc2.findall(nodes.strong))


def test_setup_registers_events_and_macro_handlers_config() -> None:
    app = MagicMock()
    setup(app)
    app.add_event.assert_any_call("asciidoc-ast-parsed")
    app.add_event.assert_any_call("asciidoc-ast-resolved")
    app.add_event.assert_any_call("asciidoc-asg-resolved")
    app.add_config_value.assert_any_call("asciidoc_macro_handlers", {}, "env")


def test_asciidoc_parser_emits_events_and_runs_macro_handlers() -> None:
    emitted: list[tuple[str, Any, Any]] = []

    class DummyApp:
        def emit(self, event: str, *args: Any) -> None:
            emitted.append((event, args[0], args[1]))

    class DummyConfig:
        def __init__(self, handlers: dict[str, Any]) -> None:
            self.asciidoc_macro_handlers = handlers

    class DummyEnv:
        def __init__(self, app: Any, config: Any) -> None:
            self.app = app
            self.config = config
            self.docname = "guide/intro"

    def shout_macro(macro: Any, _resolver: Any) -> Paragraph:
        target = getattr(macro, "target", None) or macro.attributes.get("target", "")
        return Paragraph(inlines=[Text(value=f"SHOUT:{target}")])

    parser = AsciiDocParser()
    du_doc = _make_doc()
    du_doc.settings.env = DummyEnv(DummyApp(), DummyConfig({"shout": shout_macro}))
    parser.parse("shout::hello[]\n", du_doc)

    event_names = [e[0] for e in emitted]
    assert event_names == [
        "asciidoc-ast-parsed",
        "asciidoc-ast-resolved",
        "asciidoc-asg-resolved",
    ]
    assert emitted[0][2] == "guide/intro"
    assert "SHOUT:hello" in du_doc.astext()


def test_asciidoc_parser_resolves_in_place_and_records_diagnostics(
    tmp_path: Any,
) -> None:
    emitted: list[tuple[str, Any, Any]] = []

    class DummyApp:
        def emit(self, event: str, *args: Any) -> None:
            emitted.append((event, args[0], args[1]))

    class DummyEnv:
        def __init__(self, app: Any) -> None:
            self.app = app
            self.config = None
            self.docname = "index"

    (tmp_path / "inc.adoc").write_text("Included line.\n", encoding="utf-8")
    src = tmp_path / "index.adoc"
    src.write_text(
        "include::inc.adoc[]\n\nSee xref:missing-anchor[Missing].\n", encoding="utf-8"
    )

    parser = AsciiDocParser()
    du_doc = _make_doc()
    du_doc.attributes["source"] = str(src)
    du_doc.settings.env = DummyEnv(DummyApp())
    parser.parse(src.read_text(encoding="utf-8"), du_doc)

    assert "Included line." in du_doc.astext()
    assert [e[0] for e in emitted] == [
        "asciidoc-ast-parsed",
        "asciidoc-ast-resolved",
        "asciidoc-asg-resolved",
    ]
    ast_node = emitted[0][1]
    asg_node = emitted[1][1]
    assert ast_node is asg_node
    assert any(d.code == "unresolved_xref" for d in asg_node.diagnostics)
