"""Optional Sphinx `addnodes` builders for Docutils AST rendering."""

from __future__ import annotations

from asciidoctrine.nodes import IndexTerm, Open, Paragraph, Ref
from docutils import nodes
from sphinx import addnodes

from .docutils_backend import DocutilsRenderer

__all__ = ["SphinxDocutilsRenderer", "build_index_node", "build_toctree_node"]


def build_toctree_node(node: Open) -> nodes.Node:
    """
    Build a Sphinx `addnodes.toctree` node from a `[toctree]` open block.

    *Parameters:*

    `node`:: The `Open` AST node with `style == "toctree"`.

    *Returns:*

    A `sphinx.addnodes.toctree` node.
    """
    toctree = addnodes.toctree()
    try:
        maxdepth = int(node.attributes.get("maxdepth", 1))
    except (ValueError, TypeError):
        maxdepth = 1
    toctree["maxdepth"] = maxdepth
    toctree["caption"] = node.attributes.get("caption")
    toctree["hidden"] = (
        "hidden" in node.attributes
        or "%hidden" in node.attributes
        or node.has_option("hidden")
    )

    entries: list[tuple[str | None, str]] = []
    for block in node.blocks:
        if isinstance(block, Paragraph):
            for inline in block.inlines:
                if isinstance(inline, Ref) and inline.variant == "xref":
                    target = inline.target.removesuffix(".adoc").removesuffix(
                        ".asciidoc"
                    )
                    title = "".join(
                        getattr(n, "value", "") for n in inline.inlines
                    ).strip()
                    entries.append((title or None, target))
                    continue
                val = getattr(inline, "value", "")
                for line in val.splitlines():
                    stripped = line.strip()
                    if stripped:
                        entries.append((None, stripped))

    toctree["entries"] = entries
    toctree["includefiles"] = [entry[1] for entry in entries]
    toctree["glob"] = False
    return toctree


def build_index_node(node: IndexTerm) -> nodes.Node:
    """
    Build a Sphinx `addnodes.index` node from an `IndexTerm` AST node.

    *Parameters:*

    `node`:: The `IndexTerm` AST node.

    *Returns:*

    A `sphinx.addnodes.index` node.
    """
    entry_text = ", ".join(node.terms)
    entry = ("single", entry_text, "", "", None)
    return addnodes.index(entries=[entry])


class SphinxDocutilsRenderer(DocutilsRenderer):
    """Sphinx-aware ``DocutilsRenderer`` emitting ``sphinx.addnodes`` nodes."""

    def visit_ref(self, node: Ref) -> None:
        if node.variant == "xref":
            env = getattr(self.document.settings, "env", None)
            if env is not None:
                target = node.target
                reftype = (
                    "doc"
                    if (".adoc" in target or ".asciidoc" in target or "/" in target)
                    else "ref"
                )
                reftarget = target.removesuffix(".adoc").removesuffix(".asciidoc")
                pending = addnodes.pending_xref(
                    "",
                    refdomain="std",
                    reftype=reftype,
                    reftarget=reftarget,
                    refexplicit=bool(node.inlines),
                    refwarn=True,
                )
                with self._push_parent(pending, append=True):
                    if node.inlines:
                        for inline in node.inlines:
                            self.visit(inline)
                    else:
                        self.current_node += nodes.Text(node.target)
                return
        super().visit_ref(node)

    def visit_open(self, node: Open) -> None:
        if node.attributes.get("style") == "toctree":
            toctree = build_toctree_node(node)
            if toctree is not None:
                self.current_node += toctree
                return
        super().visit_open(node)

    def visit_indexterm(self, node: IndexTerm) -> None:
        idx = build_index_node(node)
        if idx is not None:
            self.current_node += idx
        super().visit_indexterm(node)
