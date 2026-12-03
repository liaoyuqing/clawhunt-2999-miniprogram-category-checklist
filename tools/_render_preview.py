import pymupdf
doc = pymupdf.open(r"C:\tmp\v2999\checklist.pdf")
print("pages=", doc.page_count)
for i, page in enumerate(doc):
    pix = page.get_pixmap(dpi=110)
    out = rf"C:\tmp\v2999\docs\checks\pdf-page-{i+1}.png"
    pix.save(out)
    print("saved", out, pix.width, "x", pix.height)
