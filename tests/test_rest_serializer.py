import asciidocstring

from sphinx_asciidoctrine.rest_serializer import docstring_to_rest


def test_basic_blocks_serialization() -> None:
    docstring = """
        = Document Title
        
        This is a plain paragraph.
        
        == Section Subtitle
        
        Another paragraph.
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)

    # Assert titles are translated to proper reST underlines
    assert "Document Title\n==============" in rest
    assert "Section Subtitle\n----------------" in rest
    assert "This is a plain paragraph." in rest


def test_source_listing_serialization() -> None:
    docstring = """
        Here is some code:
        
        [source,python]
        ----
        x = 42

        print(x)
        ----
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)

    expected_block = ".. code-block:: python\n\n   x = 42\n\n   print(x)"
    assert expected_block in rest


def test_source_listing_with_callouts_serialization() -> None:
    docstring = """
        [source,python]
        ----
        import click<1>

        @click.command()<2>
        def hello(): pass
        ----
        <1> click import
        <2> command decorator
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)

    assert "import click<1>" in rest
    assert "@click.command()<2>" in rest


def test_thematic_break_serialization() -> None:
    docstring = """
        Paragraph before.
        
        '''
        
        Paragraph after.
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)

    assert "Paragraph before.\n\n----\n\nParagraph after." in rest


def test_inline_formatting_serialization() -> None:
    docstring = """
        This text contains *bold word*, _italic word_, and `monospace code`.
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)

    # Bold *x* in AsciiDoc -> **x** in reST
    # Italic _x* in AsciiDoc -> *x* in reST
    # Monospace `x` in AsciiDoc -> ``x`` in reST
    assert "contains **bold word**," in rest
    assert "*italic word*," in rest
    assert "``monospace code``." in rest


def test_lists_serialization() -> None:
    docstring = """
        * First bullet
        * Second bullet
        ** Nested bullet
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)

    # Assert standard bullet formatting and indentation
    assert "* First bullet" in rest
    assert "  * Nested bullet" in rest


def test_ordered_lists_serialization() -> None:
    docstring = """
        . First step
        . Second step
        .. Nested sub-step
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)
    assert "#. First step" in rest
    assert "  #. Nested sub-step" in rest
    assert "* First step" not in rest


def test_list_serialization_trailing_blank_line() -> None:
    docstring = """
        * item 1
        * item 2

        Paragraph following list.
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)

    expected = "* item 1\n* item 2\n\nParagraph following list."
    assert expected in rest

    import docutils.core

    settings = {"warning_stream": None, "halt_level": 2}
    # docutils should parse without WARNING/2 (Bullet list ends without a blank line)
    docutils.core.publish_parts(rest, writer_name="html", settings_overrides=settings)


def test_table_serialization() -> None:
    docstring = """
        .Sample Table
        |===
        | Header 1 | Header 2
        | Val 1    | Val 2
        |===
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)
    assert ".. list-table::" in rest
    assert "* - Header 1" in rest
    assert "  - Header 2" in rest
    assert "* - Val 1" in rest
    assert "  - Val 2" in rest


def test_table_serialization_no_title() -> None:
    docstring = """
        |===
        | Col A | Col B
        | Foo   | Bar
        |===
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)
    assert ".. list-table::\n" in rest  # no title suffix
    assert "* - Col A" in rest
    assert "  - Col B" in rest
    assert "* - Foo" in rest
    assert "  - Bar" in rest


def test_table_serialization_docutils_valid() -> None:
    """Verify the emitted list-table compiles cleanly through Docutils."""
    import docutils.core

    docstring = """
        .Sample Table
        |===
        | Header 1 | Header 2
        | Val 1    | Val 2
        |===
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)
    settings = {"warning_stream": None, "halt_level": 2}
    docutils.core.publish_parts(rest, writer_name="html", settings_overrides=settings)


def test_table_serialization_multiline_cells() -> None:
    """Verify multiline table cells are properly indented and compile in Docutils."""
    import docutils.core

    docstring = """
        |===
        | Header 1 | Header 2
        | Line 1 +
        Line 2 | Val 2
        | | Val 4
        |===
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)
    assert "* - Line 1\n       Line 2" in rest
    assert "  - Val 2" in rest
    assert "* - \n" in rest
    assert "  - Val 4" in rest
    settings = {"warning_stream": None, "halt_level": 2}
    docutils.core.publish_parts(rest, writer_name="html", settings_overrides=settings)


def test_description_lists_serialization() -> None:
    docstring = """
        param1 (int):: The first parameter
        param2 (str):: The second parameter
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)

    expected_param1 = "param1 (int)\n   The first parameter"
    expected_param2 = "param2 (str)\n   The second parameter"
    assert expected_param1 in rest
    assert expected_param2 in rest


def test_consecutive_multiline_description_lists_serialization() -> None:
    docstring = """
        base_dir::
          The base directory for resolving include paths.
          Defaults to the current working directory.
        safe_mode::
          If True, prevents including files outside base_dir.
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)

    expected = (
        "base_dir\n"
        "   The base directory for resolving include paths.\n"
        "   Defaults to the current working directory.\n"
        "\n"
        "safe_mode\n"
        "   If True, prevents including files outside base_dir."
    )
    assert expected in rest

    # Verify that docutils parses it with no unexpected warnings or errors
    import docutils.core

    settings = {"warning_stream": None, "halt_level": 2}  # halt_level=2 is WARNING
    docutils.core.publish_parts(rest, writer_name="html", settings_overrides=settings)


def test_admonitions_serialization() -> None:
    docstring = """
        WARNING: This is a warning message.
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)

    expected_admonition = ".. warning::\n\n   This is a warning message."
    assert expected_admonition in rest


def test_version_admonitions_serialization() -> None:
    """Verify versionadded, versionchanged, and deprecated emit Sphinx directives."""
    # Shorthand versionadded with title
    doc1 = asciidocstring.parse(
        """
        [.versionadded]
        .1.0
        NOTE: Added in version 1.0
        """
    )
    rest1 = docstring_to_rest(doc1)
    assert ".. versionadded:: 1.0\n\n   Added in version 1.0" in rest1

    # Shorthand versionchanged with title
    doc2 = asciidocstring.parse(
        """
        [.versionchanged]
        .2.0
        NOTE: Changed default timeout
        """
    )
    rest2 = docstring_to_rest(doc2)
    assert ".. versionchanged:: 2.0\n\n   Changed default timeout" in rest2

    # Shorthand deprecated with title
    doc3 = asciidocstring.parse(
        """
        [.deprecated]
        .3.0
        WARNING: Use new_api instead
        """
    )
    rest3 = docstring_to_rest(doc3)
    assert ".. deprecated:: 3.0\n\n   Use new_api instead" in rest3

    # Example block versionadded without title
    doc4 = asciidocstring.parse(
        """
        [.versionadded]
        [NOTE]
        ====
        Added in version 1.0
        ====
        """
    )
    rest4 = docstring_to_rest(doc4)
    assert ".. versionadded:: 1.0\n\n   Added in version 1.0" in rest4


def test_links_serialization() -> None:
    docstring = """
        Check out http://example.com[Example Site] for more details.
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)

    expected_link = "Check out `Example Site <http://example.com>`_ for more details."
    assert expected_link in rest


def test_footnotes_serialization() -> None:
    docstring = """
        This is an anonymous footnote footnote:[Anonymous info.].
        This is a named footnote footnoteref:[fn-id, Named info.].
        Referencing the named footnote again footnoteref:[fn-id].
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)

    assert "an anonymous footnote [#]_." in rest
    assert "a named footnote [fn-id]_." in rest
    assert "the named footnote again [fn-id]_." in rest

    # Assert definitions are appended at the bottom
    assert ".. [#] Anonymous info." in rest
    assert ".. [fn-id] Named info." in rest


def test_description_lists_edge_cases_and_coverage() -> None:
    from asciidoctrine.nodes import Paragraph, Span, Text

    from sphinx_asciidoctrine.rest_serializer import ReSTSerializerVisitor

    visitor = ReSTSerializerVisitor()

    # Cover line 184: empty line in paragraph
    p_node = Paragraph(inlines=[Text(value="Line 1\n\nLine 2")])
    visitor.output = []
    visitor.visit_paragraph(p_node)
    assert "Line 1\n\nLine 2" in "".join(visitor.output)

    # Cover line 253: _ensure_blank_line when last_str is empty
    visitor.output = [""]
    visitor._ensure_blank_line()

    # Cover line 257: _ensure_blank_line when trailing_newlines == 0
    visitor.output = ["term"]
    visitor._ensure_blank_line()
    assert visitor.output[-1] == "\n\n"

    # Cover line 259: _ensure_blank_line when trailing_newlines == 1
    visitor.output = ["term\n"]
    visitor._ensure_blank_line()
    assert visitor.output[-1] == "\n"

    # Cover line 124: span variant not recognized
    span_node = Span(variant="unknown", inlines=[Text(value="hello")])
    res = visitor.render_inline(span_node)
    assert res == "hello"

    # Cover line 142: unrecognized node name (not text, span, or ref)
    class UnknownNode:
        name = "unknown"

    res = visitor.render_inline(UnknownNode())
    assert res == ""


def test_visit_list_trailing_blank_line_regression_issue_9() -> None:
    from asciidoctrine.nodes import List, ListItem, Paragraph, Text

    from sphinx_asciidoctrine.rest_serializer import ReSTSerializerVisitor

    visitor = ReSTSerializerVisitor()
    lst = List(
        variant="unordered",
        marker="*",
        items=[
            ListItem(marker="*", principal=[Text(value="item 1")]),
            ListItem(marker="*", principal=[Text(value="item 2")]),
        ],
    )
    para = Paragraph(inlines=[Text(value="Next paragraph")])
    visitor.output = []
    visitor.visit_list(lst)
    visitor.visit_paragraph(para)
    out = "".join(visitor.output)
    # A blank line must separate the last bullet from the following block
    assert out.startswith("* item 1\n* item 2\n\nNext paragraph"), repr(out)


def test_semantic_models_emit_native_sphinx_fields_without_duplication() -> None:
    """Semantic blocks emit Sphinx info-fields and are not double-emitted."""
    docstring = """Compute ratio.

    [parameters]
    `a` (int):: Numerator value.
    `b` (int):: Denominator value.

    [attributes]
    `precision` (int):: Decimal digits.

    [returns]
    `float`:: Computed quotient.

    [raises]
    `ZeroDivisionError`:: When `b` is zero.

    [.versionadded]
    .1.0
    NOTE: Initial release.
    """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)

    assert "Compute ratio." in rest
    assert ":param a: Numerator value." in rest
    assert ":type a: int" in rest
    assert ":param b: Denominator value." in rest
    assert ":type b: int" in rest
    assert ":ivar precision: Decimal digits." in rest
    assert ":vartype precision: int" in rest
    assert ":returns: Computed quotient." in rest
    assert ":rtype: float" in rest
    assert ":raises ZeroDivisionError: When ``b`` is zero." in rest
    assert ".. versionadded:: 1.0\n\n   Initial release." in rest
    # Ensure semantic description lists were not double-emitted
    assert rest.count("Numerator value.") == 1
    assert rest.count("Initial release.") == 1


def test_google_docstring_renders_native_sphinx_fields_without_materializing_ast() -> (
    None
):
    """Griffe-parsed docstrings render via semantic models with doc.has_ast False."""
    from docutils import nodes as du_nodes
    from docutils.frontend import get_default_settings
    from docutils.utils import new_document
    from sphinx import addnodes

    from sphinx_asciidoctrine.parser import render_docstring_to_docutils

    google_doc = """Multiply two numbers.

Args:
    x (int): Left factor.
    y (int): Right factor.

Returns:
    int: Product of x and y.

Raises:
    ValueError: If inputs are negative.

Examples:
    ```python
    assert 2 * 3 == 6
    ```
"""
    doc = asciidocstring.parse(google_doc, style="auto")
    assert not doc.has_ast

    rest = docstring_to_rest(doc)
    assert not doc.has_ast
    assert "Multiply two numbers." in rest
    assert ":param x: Left factor." in rest
    assert ":type x: int" in rest
    assert ":returns: Product of x and y." in rest
    assert ":rtype: int" in rest
    assert ":raises ValueError: If inputs are negative." in rest
    assert ".. code-block:: python\n\n   assert 2 * 3 == 6" in rest

    du_doc = new_document("<test>", settings=get_default_settings())
    render_docstring_to_docutils(doc, du_doc)
    assert not doc.has_ast
    field_names = [fn.astext() for fn in du_doc.findall(du_nodes.field_name)]
    assert field_names == [
        "param x",
        "type x",
        "param y",
        "type y",
        "returns",
        "rtype",
        "raises ValueError",
    ]
    assert list(du_doc.findall(du_nodes.literal_block))

    # Also verify version directives render as sphinx.addnodes.versionmodified
    ver_doc = asciidocstring.parse(
        "Summary.\n\n[.deprecated]\n.2.0\nWARNING: Use new_fn.\n"
    )
    du_doc2 = new_document("<test2>", settings=get_default_settings())
    render_docstring_to_docutils(ver_doc, du_doc2)
    vms = list(du_doc2.findall(addnodes.versionmodified))
    assert len(vms) == 1
    assert vms[0]["type"] == "deprecated"
    assert vms[0]["version"] == "2.0"
    assert "Use new_fn." in vms[0].astext()


def test_google_docstring_preserves_unmodeled_notes_section() -> None:
    """Google docstrings with Args + Notes render both native fields and Notes."""
    from docutils import nodes as du_nodes
    from docutils.frontend import get_default_settings
    from docutils.utils import new_document

    from sphinx_asciidoctrine.parser import render_docstring_to_docutils

    google_doc = """Compute weighted score.

Args:
    x (float): Raw score value.

Notes:
    Scores are clamped to the unit interval before weighting.
"""
    doc = asciidocstring.parse(google_doc, style="auto")
    assert doc.has_ast

    rest = docstring_to_rest(doc)
    assert "Compute weighted score." in rest
    assert ":param x: Raw score value." in rest
    assert ":type x: float" in rest
    assert ".. note::" in rest
    assert "Scores are clamped to the unit interval before weighting." in rest
    assert rest.count("Raw score value.") == 1

    du_doc = new_document("<test-notes>", settings=get_default_settings())
    render_docstring_to_docutils(doc, du_doc)
    field_names = [fn.astext() for fn in du_doc.findall(du_nodes.field_name)]
    assert field_names == ["param x", "type x"]
    assert list(du_doc.findall(du_nodes.note))
    du_text = du_doc.astext()
    assert "Compute weighted score." in du_text
    assert "Scores are clamped to the unit interval before weighting." in du_text
    assert du_text.count("Raw score value.") == 1


def test_experimental_notice_emitted_in_autodoc_and_autodoc2() -> None:
    """[experimental] / :experimental: emits warnings in both reST and Docutils pipelines."""
    import docutils.core
    from docutils import nodes as du_nodes
    from docutils.frontend import get_default_settings
    from docutils.utils import new_document

    from sphinx_asciidoctrine.parser import render_docstring_to_docutils

    docstring = """
        Beta helper function.

        :experimental:
        """
    doc = asciidocstring.parse(docstring)
    assert doc.is_experimental is True

    # 1. autodoc (reST)
    rest = docstring_to_rest(doc)
    assert ".. warning::" in rest
    assert "Experimental" in rest
    settings = {"warning_stream": None, "halt_level": 2}
    docutils.core.publish_parts(rest, writer_name="html", settings_overrides=settings)

    # 2. autodoc2 (Docutils)
    du_doc = new_document("<docstring>", settings=get_default_settings())
    render_docstring_to_docutils(doc, du_doc)
    warnings = list(du_doc.findall(du_nodes.warning))
    assert len(warnings) == 1
    assert "Experimental" in warnings[0].astext()


def test_rest_serializer_all_inline_node_types() -> None:
    """ReSTSerializerVisitor renders every InlineNode subtype without silent drops."""
    from asciidoctrine.nodes import (
        Break,
        Button,
        Callout,
        Document,
        Icon,
        IndexTerm,
        InlineImage,
        InlinePassthrough,
        InlineStem,
        Kbd,
        Menu,
        Paragraph,
        Span,
        Text,
    )

    from sphinx_asciidoctrine.rest_serializer import ReSTSerializerVisitor

    para = Paragraph(
        inlines=[
            Text("Math "),
            InlineStem(variant="latexmath", value="x^2 + 1"),
            Text(" and "),
            InlineStem(variant="asciimath", value="sum_(i=1)^n i"),
            Text(" pass "),
            InlinePassthrough(value="RAW_TOKEN"),
            Text(" img "),
            InlineImage(target="badge.svg", alt="Build Badge"),
            Text(" icon "),
            Icon(target="heart", alt="Favorite"),
            Text(" key "),
            Kbd(keys=["Ctrl", "C"]),
            Text(" btn "),
            Button(label="Save"),
            Text(" menu "),
            Menu(menu="File", items=["Export", "PDF"]),
            Text(" co "),
            Callout(number=1),
            Break(),
            Text("next "),
            Span(variant="superscript", inlines=[Text("2")]),
            Span(variant="subscript", inlines=[Text("i")]),
            Text(" "),
            IndexTerm(
                terms=["indexing"], variant="flow_double", inlines=[Text("indexing")]
            ),
            IndexTerm(terms=["AsciiDoc", "syntax"], variant="macro"),
        ]
    )
    rest = ReSTSerializerVisitor().serialize(Document(blocks=[para]))
    assert ":math:`x^2 + 1`" in rest
    assert "``sum_(i=1)^n i``" in rest
    assert "RAW_TOKEN" in rest
    assert "|img_1|" in rest
    assert ".. |img_1| image:: badge.svg" in rest
    assert ":alt: Build Badge" in rest
    assert "Favorite" in rest
    assert ":kbd:`Ctrl+C`" in rest
    assert ":guilabel:`Save`" in rest
    assert ":menuselection:`File --> Export --> PDF`" in rest
    assert "(1)" in rest
    assert "\nnext " in rest
    assert ":sup:`2`" in rest
    assert ":sub:`i`" in rest
    assert "indexing" in rest
    assert ":index:`AsciiDoc; syntax`" in rest


def test_rest_serializer_table_header_footer_and_rich_cells() -> None:
    """visit_table emits :header-rows:, footer rows, and nested non-paragraph cell blocks."""
    import docutils.core

    docstring = """
        Lead image:outer.png[Outer] text.

        [%header,%footer]
        |===
        | Col A | Col B

        | Plain cell
        a|
        * Item 1 image:inner.png[Inner]
        * Item 2

        | Total | 2
        |===
        """
    doc = asciidocstring.parse(docstring)
    rest = docstring_to_rest(doc)
    assert ":header-rows: 1" in rest
    assert "* - Col A" in rest
    assert "* Item 1 |img_2|" in rest
    assert "* Item 2" in rest
    assert "* - Total" in rest
    assert ".. |img_1| image:: outer.png" in rest
    assert ".. |img_2| image:: inner.png" in rest
    settings = {"warning_stream": None, "halt_level": 2}
    docutils.core.publish_parts(rest, writer_name="html", settings_overrides=settings)
