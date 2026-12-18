"""P0 remediation tests for sphinx-asciidoctrine (sphinx-asciidoctrine#16)."""

from __future__ import annotations

import logging
from unittest.mock import MagicMock, patch

import pytest
from docutils import frontend, nodes, utils

import sphinx_asciidoctrine
from sphinx_asciidoctrine import AsciiDocParser, process_docstring
from sphinx_asciidoctrine.parser import Parser as DocstringParser


def _make_document(source: str = "sample.adoc") -> nodes.document:
    settings = frontend.get_default_settings(AsciiDocParser)
    return utils.new_document(source, settings)


def test_public_all_defined() -> None:
    assert hasattr(sphinx_asciidoctrine, "__all__")
    for sym in ("AsciiDocParser", "process_docstring", "setup", "__version__"):
        assert sym in sphinx_asciidoctrine.__all__


def test_malformed_adoc_emits_sphinx_warning(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(logging.getLogger("sphinx"), "propagate", True)
    doc = _make_document("broken.adoc")
    parser = AsciiDocParser()
    with (
        patch(
            "sphinx_asciidoctrine.parse_to_ast", side_effect=ValueError("bad syntax")
        ),
        caplog.at_level(logging.WARNING, logger="sphinx.sphinx_asciidoctrine"),
    ):
        parser.parse("== broken", doc)
    assert any("bad syntax" in rec.getMessage() for rec in caplog.records)


def test_malformed_docstring_emits_sphinx_warning(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(logging.getLogger("sphinx"), "propagate", True)
    lines = ["*unclosed"]
    with (
        patch("asciidocstring.parse", side_effect=ValueError("bad docstring")),
        caplog.at_level(logging.WARNING, logger="sphinx.sphinx_asciidoctrine.parser"),
    ):
        process_docstring(
            MagicMock(), "function", "pkg.fn", object(), MagicMock(), lines
        )
    assert any("bad docstring" in rec.getMessage() for rec in caplog.records)


def test_docstring_parser_emits_sphinx_warning(
    caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    from docutils.parsers.rst import Parser as RstParser

    monkeypatch.setattr(logging.getLogger("sphinx"), "propagate", True)
    settings = frontend.get_default_settings(RstParser)
    doc = utils.new_document("doc.py", settings)
    parser = DocstringParser()
    with (
        patch("asciidocstring.parse", side_effect=ValueError("bad rst")),
        caplog.at_level(logging.WARNING, logger="sphinx.sphinx_asciidoctrine.parser"),
    ):
        parser.parse("*unclosed", doc)
    assert any("bad rst" in rec.getMessage() for rec in caplog.records)
