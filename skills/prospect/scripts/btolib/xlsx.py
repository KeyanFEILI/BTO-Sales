"""Small Excel writer for the results table. No dependencies. Carried over from BTO Prospect Finder 1.5.0."""
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED

S = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
P = "http://schemas.openxmlformats.org/package/2006/relationships"
ET.register_namespace("", S)
ET.register_namespace("r", R)


def node(parent, tag, **attrs):
    return ET.SubElement(parent, "{" + S + "}" + tag, {k: str(v) for k, v in attrs.items()})


def write_xlsx(path, headers, rows, link_column=None, widths=None):
    """All cells are inline strings: input cannot become an Excel formula."""
    sheet = ET.Element("{" + S + "}worksheet")
    last_column = chr(64 + len(headers))
    node(sheet, "dimension", ref=f"A1:{last_column}{len(rows)+1}")
    view = node(node(sheet, "sheetViews"), "sheetView", workbookViewId=0, showGridLines=0)
    node(view, "pane", ySplit=1, topLeftCell="A2", activePane="bottomLeft", state="frozen")
    node(sheet, "sheetFormatPr", defaultRowHeight=30)
    cols = node(sheet, "cols")
    for i, width in enumerate((widths or [30] * len(headers))[:len(headers)], 1):
        node(cols, "col", min=i, max=i, width=width, customWidth=1)
    data = node(sheet, "sheetData")
    links = []
    for i, values in enumerate([headers] + rows, 1):
        row = node(data, "row", r=i, ht=30, customHeight=1)
        for j, value in enumerate(values):
            ref = f"{chr(65+j)}{i}"
            cell = node(row, "c", r=ref, t="inlineStr", s=1 if i == 1 else (2 if j == link_column and value else 0))
            text = node(node(cell, "is"), "t")
            text.text = str(value)
            if i > 1 and j == link_column and value:
                links.append((ref, str(value)))
    node(sheet, "autoFilter", ref=f"A1:{last_column}{len(rows)+1}")
    if links:
        hyperlinks = node(sheet, "hyperlinks")
        for i, (ref, _) in enumerate(links, 1):
            node(hyperlinks, "hyperlink", ref=ref, **{"{"+R+"}id": f"rId{i}"})
    node(sheet, "pageMargins", left=.25, right=.25, top=.25, bottom=.25, header=0, footer=0)
    node(sheet, "pageSetup", orientation="landscape", fitToWidth=1, fitToHeight=0)
    workbook = ET.Element("{" + S + "}workbook")
    node(node(workbook, "sheets"), "sheet", name="Prospects", sheetId=1, **{"{"+R+"}id": "rId1"})
    node(workbook, "calcPr", calcMode="autoNoTable", iterate=1, iterateCount=100, iterateDelta=.001)
    rels = ET.Element("Relationships", xmlns=P)
    for i, (_, url) in enumerate(links, 1):
        ET.SubElement(rels, "Relationship", Id=f"rId{i}", Type=R+"/hyperlink", Target=url, TargetMode="External")
    styles = f'''<styleSheet xmlns="{S}"><fonts count="3"><font><sz val="10"/><name val="Helvetica Neue"/></font><font><b/><sz val="10"/><name val="Helvetica Neue"/></font><font><u/><color rgb="FF0563C1"/><sz val="10"/><name val="Helvetica Neue"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFF2F2F2"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyAlignment="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf><xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'''
    content_types = '''<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>'''
    root_rels = f'<Relationships xmlns="{P}"><Relationship Id="rId1" Type="{R}/officeDocument" Target="xl/workbook.xml"/></Relationships>'
    book_rels = f'<Relationships xmlns="{P}"><Relationship Id="rId1" Type="{R}/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="{R}/styles" Target="styles.xml"/></Relationships>'
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        for name, value in {"[Content_Types].xml": content_types, "_rels/.rels": root_rels, "xl/workbook.xml": workbook, "xl/_rels/workbook.xml.rels": book_rels, "xl/styles.xml": styles, "xl/worksheets/sheet1.xml": sheet, "xl/worksheets/_rels/sheet1.xml.rels": rels}.items():
            archive.writestr(name, value if isinstance(value, str) else ET.tostring(value, encoding="utf-8", xml_declaration=True))
