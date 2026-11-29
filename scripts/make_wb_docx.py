# -*- coding: utf-8 -*-
"""生成《CET6 解析册 Word 模板》（纯 OOXML，无第三方依赖）。

用法: python scripts/make_wb_docx.py <输出.docx>
模板结构与 assets/cet6analysis.cls 一致：A4 版心 158mm、双栏批注表、
词汇三线表、词库框 3 列表、选项归类组表、页脚 YYMM英语六级解析 第n页 共N页。
"""
import sys
import zipfile

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'

CT = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>
</Types>'''

RELS = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>'''

DOC_RELS = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rIdF1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>
</Relationships>'''

STYLES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<w:styles xmlns:w="%s">'
          '<w:docDefaults><w:rPrDefault><w:rPr>'
          '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="宋体"/>'
          '<w:sz w:val="20"/><w:szCs w:val="20"/>'
          '</w:rPr></w:rPrDefault></w:docDefaults>'
          '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
          '</w:styles>' % W)


def esc(t):
    return t.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def p(text='', *, sz=20, bold=False, hei=False, center=False, bdr=None,
      before=0, after=120, spacing=None):
    """一个段落。hei=黑体；bdr=(val,sz) 给整段文字加字符边框（标题套号用）。"""
    rpr = ''
    if hei:
        rpr += '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="黑体"/>'
    if bold:
        rpr += '<w:b/>'
    if bdr:
        rpr += '<w:bdr w:val="%s" w:sz="%d" w:space="2" w:color="auto"/>' % bdr
    rpr += '<w:sz w:val="%d"/><w:szCs w:val="%d"/>' % (sz, sz)
    ppr = '<w:spacing w:before="%d" w:after="%d"%s/>' % (
        before, after, ' w:line="%d" w:lineRule="exact"' % spacing if spacing else '')
    if center:
        ppr += '<w:jc w:val="center"/>'
    run = '<w:r><w:rPr>%s</w:rPr><w:t xml:space="preserve">%s</w:t></w:r>' % (rpr, esc(text))
    return '<w:p><w:pPr>%s</w:pPr>%s</w:p>' % (ppr, run)


def tc(text, *, sz=20, bold=False, hei=False, shd=None, w=None, va=None):
    rpr = ''
    if hei:
        rpr += '<w:rFonts w:eastAsia="黑体"/>'
    if bold:
        rpr += '<w:b/>'
    rpr += '<w:sz w:val="%d"/><w:szCs w:val="%d"/>' % (sz, sz)
    tcpr = '<w:tcPr>%s%s%s</w:tcPr>' % (
        '<w:shd w:val="clear" w:fill="%s"/>' % shd if shd else '',
        '<w:tcW w:w="%d" w:type="dxa"/>' % w if w else '',
        '<w:vAlign w:val="%s"/>' % va if va else '')
    para = p(text, sz=sz, bold=bold, hei=hei, after=0)
    return '<w:tc>%s%s</w:tc>' % (tcpr, para)


def table(cols, rows_xml, borders):
    grid = ''.join('<w:gridCol w:w="%d"/>' % c for c in cols)
    return ('<w:tbl><w:tblPr><w:tblW w:w="0" w:type="auto"/>%s'
            '<w:tblCellMar><w:top w:w="28" w:type="dxa"/><w:left w:w="57" w:type="dxa"/>'
            '<w:bottom w:w="28" w:type="dxa"/><w:right w:w="57" w:type="dxa"/></w:tblCellMar>'
            '</w:tblPr><w:tblGrid>%s</w:tblGrid>%s</w:tbl>' % (borders, grid, ''.join(rows_xml)))


THICK = '<w:top w:val="single" w:sz="12" w:color="auto"/><w:bottom w:val="single" w:sz="12" w:color="auto"/>'
MID = '<w:bottom w:val="single" w:sz="6" w:color="auto"/>'
GRID = ('<w:tblBorders>' + ''.join(
    '<w:%s w:val="single" w:sz="4" w:color="auto"/>' % side
    for side in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV')) + '</w:tblBorders>')
GROUPED = ('<w:tblBorders><w:top w:val="single" w:sz="12" w:color="auto"/>'
           '<w:bottom w:val="single" w:sz="12" w:color="auto"/>'
           '<w:insideV w:val="single" w:sz="4" w:color="auto"/></w:tblBorders>')
TWOCOL = ('<w:tblBorders><w:insideV w:val="single" w:sz="4" w:color="auto"/></w:tblBorders>')


def build_doc():
    TW = 5670  # 1cm=567twips；版心 158mm=8962twips
    c2a, c2b = 4670, 1300                       # 双栏 82.3mm/23mm（示例比例）
    c3 = [1200, 1200, 6562]                     # 词类/词形/选项与释义
    c4 = [1500, 1500, 1000, 4962]               # 单词/音标/词性/释义
    cbank = [2987, 2987, 2988]                  # 词库框 3 列

    body = []
    add = body.append
    # ---- 标题
    add(p('2024 年 6 月大学英语六级考试真题答案详解', sz=34, bold=True, hei=True,
          center=True, bdr=('single', 8), before=0, after=160))
    # ---- Part
    add(p('Part I  Writing  (30 minutes)', sz=24, bold=True, hei=True, center=True,
          before=160, after=160))
    add(p('① 审题思路', sz=22, bold=True, hei=True, before=120, after=100))
    add(p('题目要求考生以“……”为开头写一篇作文，通过发表评论、举例或描述个人经历展开论述。'
          '（此处替换为审题内容。）'))
    add(p('② 参考范文&点评', sz=22, bold=True, hei=True, before=120, after=100))
    # ---- 双栏批注表
    add(table([c2a, c2b], [
        '<w:tr>%s%s</w:tr>' % (
            tc('There is a growing awareness of the importance of digital literacy and skills.',
               sz=20),
            tc('1 表明个人立场：完全同意“数字素养与技能对每个人都非常重要”。', sz=18)),
        '<w:tr>%s%s</w:tr>' % (
            tc('For one thing, it is obvious that digital literacy is crucial for students.', sz=20),
            tc('2 论证：数字素养对学生至关重要；数字技能在职场中极其重要。', sz=18)),
    ], TWOCOL))
    add(p('', after=60))
    # ---- 词汇三线表
    add(p('③ 词汇', sz=22, bold=True, hei=True, before=120, after=100))
    hdr = ['单词', '音标', '词性', '释义']
    rows = ['<w:tr>%s</w:tr>' % ''.join(
        tc(h, sz=20, bold=True, hei=True, w=w) for h, w in zip(hdr, c4))]
    for r in [('cultivate', "['kʌltɪveɪt]", 'v.', '培育；逐渐形成'),
              ('identity', "[aɪ'dentəti]", 'n.', '身份'),
              ('sense of belonging', '', '', '归属感')]:
        rows.append('<w:tr>%s</w:tr>' % ''.join(
            tc(t, sz=20, w=w) for t, w in zip(r, c4)))
    add(table(c4, rows, THICK))
    add(p('', after=60))
    # ---- 词库框
    add(p('词库框（选词填空选项盒，3 列无内线）', sz=20, bold=True, hei=True,
          before=120, after=100))
    ents = ['A) appeal', 'B) extravagantly', 'C) intrinsically', 'D) irony',
            'E) layman', 'F) literally', 'G) majestic', 'H) malicious',
            'I) meadow', 'J) mingle', 'K) predator', 'L) rage',
            'M) scrape', 'N) shrewd', 'O) thrifty']
    bank = []
    for k in range(0, 15, 3):
        bank.append('<w:tr>%s</w:tr>' % ''.join(
            tc(e, sz=21, w=w) for e, w in zip(ents[k:k+3], cbank)))
    add(table(cbank, bank, GRID))
    add(p('', after=60))
    # ---- 选项归类组表
    add(p('选项归类（组名只在组首行显示）', sz=20, bold=True, hei=True,
          before=120, after=100))
    gr = ['<w:tr>%s%s%s</w:tr>' % (
        tc('词类', sz=20, bold=True, hei=True, w=c3[0]),
        tc('词形', sz=20, bold=True, hei=True, w=c3[1]),
        tc('选项与释义', sz=20, bold=True, hei=True, w=c3[2]))]
    for g, f, e in [('名词', '单数/不可数', 'C) constituent 选民，选举人'),
                    ('', '', 'I) exemption 免除；豁免'),
                    ('动词', '原形', 'J) impose 强制实行；推行'),
                    ('', '', 'M) presume 假定；假设')]:
        gr.append('<w:tr>%s%s%s</w:tr>' % (
            tc(g, sz=20, w=c3[0]), tc(f, sz=20, w=c3[1]), tc(e, sz=20, w=c3[2])))
    add(table(c3, gr, GROUPED))
    add(p('', after=60))
    # ---- 逐题解析示例
    add(p('③ 答案详解', sz=22, bold=True, hei=True, before=120, after=100))
    add(p('26. What does the passage say about digital literacy? 关于数字素养，文章说了什么？'))
    add(p('A) 它只对学生重要。　　B) 它对每个人都很重要。'))
    add(p('解析 首段指出……由此可知，B 项与文章内容相符。（此处替换为解析。）'))
    # ---- sectPr（页脚引用放最后）
    sect = ('<w:sectPr><w:footerReference w:type="default" r:id="rIdF1"/>'
            '<w:pgSz w:w="11906" w:h="16838"/>'
            '<w:pgMar w:top="1701" w:right="1474" w:bottom="1417" w:left="1474" '
            'w:header="851" w:footer="567" w:gutter="0"/>'
            '<w:cols w:space="442"/></w:sectPr>')
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="%s" xmlns:r="http://schemas.openxmlformats.org/'
           'officeDocument/2006/relationships"><w:body>%s%s</w:body></w:document>'
           % (W, ''.join(body), sect))
    return doc


FOOTER = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<w:ftr xmlns:w="%s"><w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
          '<w:r><w:rPr><w:sz w:val="18"/></w:rPr>'
          '<w:t xml:space="preserve">2406英语六级解析\u3000第</w:t></w:r>'
          '<w:fldSimple w:instr=" PAGE "><w:r><w:rPr><w:sz w:val="18"/></w:rPr>'
          '<w:t>1</w:t></w:r></w:fldSimple>'
          '<w:r><w:rPr><w:sz w:val="18"/></w:rPr>'
          '<w:t xml:space="preserve">\u3000页\u3000共</w:t></w:r>'
          '<w:fldSimple w:instr=" NUMPAGES "><w:r><w:rPr><w:sz w:val="18"/></w:rPr>'
          '<w:t>1</w:t></w:r></w:fldSimple>'
          '<w:r><w:rPr><w:sz w:val="18"/></w:rPr>'
          '<w:t xml:space="preserve">\u3000页</w:t></w:r>'
          '</w:p></w:ftr>' % W)


def main(out):
    doc = build_doc()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', CT)
        z.writestr('_rels/.rels', RELS)
        z.writestr('word/_rels/document.xml.rels', DOC_RELS)
        z.writestr('word/styles.xml', STYLES)
        z.writestr('word/footer1.xml', FOOTER)
        z.writestr('word/document.xml', doc)
    print('wrote', out)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'CET6-解析册-Word模板.docx')
