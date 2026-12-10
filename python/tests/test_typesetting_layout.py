from app.typesetting import PaginationEngine, ParagraphStyleSpec, TypesettingDocument


def test_pagination_flows_real_text_into_configured_columns():
    document = TypesettingDocument(
        title="Composition test",
        body=("A long scientific paragraph with measurable line wrapping. " * 140) + "\n\n" +
             ("A second paragraph that continues naturally through the frames. " * 100),
        columns=2,
        gutter_mm=6,
        header="Journal title",
        footer="Page {page}",
    )
    result = PaginationEngine().paginate(document)

    assert result.page_count > 1
    assert result.overflow is False
    assert result.text_frames
    assert all(item["frame"]["width_mm"] > 0 for item in result.text_frames)
    assert {item["page"] for item in result.text_frames} == set(range(1, result.page_count + 1))


def test_pagination_uses_actual_dimensions_and_accepts_style():
    document = TypesettingDocument(
        title="Short article",
        body="Some content.",
        page_width_mm=148,
        page_height_mm=210,
        margin_mm=12,
        body_style=ParagraphStyleSpec(font_size_pt=11, leading_pt=14, alignment="left"),
    )
    result = PaginationEngine().paginate(document)
    assert result.page_count == 1
    assert result.text_frames[0]["frame"]["width_mm"] == 124


def test_pagination_rejects_impossible_layout():
    document = TypesettingDocument("Bad", "Text", margin_mm=110)
    try:
        PaginationEngine().paginate(document)
    except ValueError as exc:
        assert "usable text area" in str(exc)
    else:
        raise AssertionError("Expected impossible page geometry to be rejected")
