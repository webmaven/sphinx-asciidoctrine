from __future__ import annotations

import os
from typing import Any, ClassVar

from asciidoctrine import FsLoader
from docutils import nodes
from sphinx.errors import ExtensionError
from sphinx.parsers import Parser as SphinxParser
from sphinx.util import logging as sphinx_logging

from sphinx_asciidoctrine.docutils_backend import (
    DocutilsRenderer,
    asciidoc_to_docutils,
    parse_and_resolve,
)
from sphinx_asciidoctrine.parser import (
    Parser,
    render_docstring_to_docutils,
    translate_docstring_to_rest,
)
from sphinx_asciidoctrine.rest_serializer import (
    ReSTSerializerVisitor,
    docstring_to_rest,
)
from sphinx_asciidoctrine.sphinx_ext import SphinxDocutilsRenderer

__version__ = "0.2.0a1"
__all__ = [
    "AsciiDocParser",
    "DocutilsRenderer",
    "Parser",
    "ReSTSerializerVisitor",
    "asciidoc_to_docutils",
    "docstring_to_rest",
    "process_docstring",
    "render_docstring_to_docutils",
    "setup",
    "__version__",
]

logger = sphinx_logging.getLogger(__name__)


class AsciiDocParser(SphinxParser):
    """
    Sphinx source parser for AsciiDoc (.adoc and .asciidoc) files.
    Constructs an AST using asciidoctrine, resolves it via SemanticResolver,
    emits Sphinx lifecycle events, and transforms it into Docutils nodes.
    """

    supported: ClassVar[tuple[str, ...]] = ("asciidoc", "adoc")

    def parse(self, inputstring: str, document: nodes.document) -> None:
        base_dir = None
        source_path = getattr(document, "attributes", {}).get("source", None)
        if source_path:
            base_dir = os.path.dirname(os.path.abspath(source_path))

        env = getattr(getattr(document, "settings", None), "env", None)
        app = getattr(env, "app", None)
        docname = getattr(env, "docname", None)
        config = getattr(env, "config", None) or getattr(app, "config", None)
        macro_handlers = getattr(config, "asciidoc_macro_handlers", None) or None
        allow_unconfined = bool(
            getattr(config, "asciidoc_allow_unconfined_includes", False)
        )
        confinement_root = (
            getattr(app, "srcdir", None) or getattr(env, "srcdir", None) or base_dir
        )

        try:
            loader = FsLoader(base_dir=confinement_root, confined=not allow_unconfined)
            asg = parse_and_resolve(
                inputstring,
                base_dir=base_dir,
                loader=loader,
                macro_handlers=macro_handlers,
                on_ast_parsed=(
                    (lambda ast: app.emit("asciidoc-ast-parsed", ast, docname))
                    if app is not None and hasattr(app, "emit")
                    else None
                ),
                on_asg_resolved=(
                    (
                        lambda resolved: app.emit(
                            "asciidoc-asg-resolved", resolved, docname
                        )
                    )
                    if app is not None and hasattr(app, "emit")
                    else None
                ),
            )

            renderer = SphinxDocutilsRenderer(document)
            renderer.visit(asg)
        except Exception as e:
            logger.warning("AsciiDoc Parse Error: %s", e, location=source_path)
            error = nodes.error("", nodes.paragraph("", f"AsciiDoc Parse Error: {e}"))
            document += error


def process_docstring(
    app: Any,
    what: str,
    name: str,
    obj: Any,
    options: Any,
    lines: list[str],
) -> None:
    """
    Hook connected to Sphinx's 'autodoc-process-docstring' event.
    Detects if lines are present, parses them as an AsciiDoc docstring,
    and translates them to reStructuredText in-place.
    """
    if not lines:
        return

    docstring_text = "\n".join(lines)
    rest_text, err = translate_docstring_to_rest(docstring_text, location=name)
    if err is not None:
        lines.append("")
        lines.append(f".. error:: AsciiDoc Docstring Error: {err}")
        return

    lines[:] = rest_text.splitlines()


def setup(app: Any) -> dict[str, Any]:
    """
    Standard Sphinx extension setup function.
    Registers source suffixes, events, config values, and the custom AsciiDoc parser.
    """
    if app is not None:
        # Register configuration values
        app.add_config_value("asciidoc_process_docstrings", True, "env")
        app.add_config_value("asciidoc_macro_handlers", {}, "env")
        app.add_config_value("asciidoc_allow_unconfined_includes", False, "env")

        # Register Sphinx lifecycle events for AsciiDoc AST hooks
        app.add_event("asciidoc-ast-parsed")
        app.add_event("asciidoc-asg-resolved")

        app.add_source_suffix(".adoc", "asciidoc")
        app.add_source_suffix(".asciidoc", "asciidoc")
        app.add_source_parser(AsciiDocParser)

        # Connect to the autodoc process-docstring event during config-inited when all extensions are loaded
        def on_config_inited(app: Any, config: Any) -> None:
            if not getattr(config, "asciidoc_process_docstrings", True):
                return
            try:
                app.connect("autodoc-process-docstring", process_docstring)
            except ExtensionError:
                # If sphinx.ext.autodoc is not used, skip
                pass

        app.connect("config-inited", on_config_inited)

    return {
        "version": __version__,
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
