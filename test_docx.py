"""
Self-check for the DOCX -> Markdown path and file routing.
Run: python test_docx.py   (needs mammoth + markdownify installed)

Crafts a minimal .docx in a temp dir (a .docx is just a zip of XML), so no
sample file or Word install is required.
"""

import tempfile
import zipfile
from pathlib import Path

from files_to_md.converter import convert_docx, convert_file, find_documents

CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="xml" ContentType="application/xml"/>
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""

RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

DOCUMENT = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:body>
    <w:p>
      <w:r><w:t xml:space="preserve">Hello </w:t></w:r>
      <w:r><w:rPr><w:b/></w:rPr><w:t>world</w:t></w:r>
    </w:p>
    <w:tbl>
      <w:tr>
        <w:tc><w:p><w:r><w:t>A</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t>B</w:t></w:r></w:p></w:tc>
      </w:tr>
      <w:tr>
        <w:tc><w:p><w:r><w:t>1</w:t></w:r></w:p></w:tc>
        <w:tc><w:p><w:r><w:t>2</w:t></w:r></w:p></w:tc>
      </w:tr>
    </w:tbl>
  </w:body>
</w:document>"""


def _make_docx(path: Path):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CONTENT_TYPES)
        z.writestr("_rels/.rels", RELS)
        z.writestr("word/document.xml", DOCUMENT)


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        docx = tmp / "sample.docx"
        _make_docx(docx)

        # find_documents: picks up docx, ignores unrelated files, case-insensitive
        (tmp / "note.txt").write_text("ignore me")
        (tmp / "UPPER.PDF").write_bytes(b"%PDF-1.4 fake")
        found = {p.name for p in find_documents(tmp)}
        assert "sample.docx" in found, found
        assert "UPPER.PDF" in found, found
        assert "note.txt" not in found, found

        # convert_file routes .docx -> convert_docx
        result = convert_file(str(docx), str(tmp / "out"))
        assert result["success"], result["error"]

        md = Path(result["markdown_path"]).read_text(encoding="utf-8")
        assert "Hello" in md, md
        assert "**world**" in md, md          # bold run preserved
        assert "|" in md and "A" in md and "B" in md, md  # table rendered as pipes
        assert md.endswith("\n"), repr(md[-5:])           # post-process trailing newline

        # rejects legacy .doc (create it so we hit the extension check, not "not found")
        legacy = tmp / "x.doc"
        legacy.write_bytes(b"junk")
        bad = convert_docx(str(legacy), str(tmp))
        assert not bad["success"] and ".doc is not supported" in bad["error"], bad

    print("OK")
    print(md)


if __name__ == "__main__":
    main()
