@app.post("/typesetting/paginate")
def paginate(request: TypesettingRequest):
    style = ParagraphStyleSpec(
        font_family="Times-Roman",
        font_size_pt=10,
        leading_pt=12,
        alignment="justify",
    )
    result = PaginationEngine().paginate(TypesettingDocument(
        request.title,
        request.body,
        request.page_width_mm,
        request.page_height_mm,
        request.margin_mm,
        request.columns,
        request.gutter_mm,
        request.header,
        request.footer,
        style,
    ))
    return {"pageCount": result.page_count, "overflow": result.overflow, "textFrames": result.text_frames}
