#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""从 docx 生成 cet6exam 文档类的 .tex 内容（仅标准库）。

选项统一由 tasks 宏包排布：
    单列  -> \\begin{options}       A) B) C) D) 各占一行
    双列  -> \\begin{options}[2]    A)|C) 一行、B)|D) 一行（按阅读顺序书写）

用法: python gen_tex.py <input.docx> <output.tex>
"""
import os
import re
import sys
import zipfile
from xml.etree import ElementTree as ET

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
TAB = '\x01'          # 段落内制表符占位
CJK = re.compile(r'[\u4e00-\u9fff]')
OPT_START = re.compile(r'^(?:\d+\.\s*)?[A-D]\)')


HOMOGLYPH = {
    # 西里尔字母同形字（docx/OCR 常见）：А В С Е Н К М О Р Т Х У
    0x0410: 'A', 0x0412: 'B', 0x0421: 'C', 0x0415: 'E', 0x041D: 'H',
    0x041A: 'K', 0x041C: 'M', 0x041E: 'O', 0x0420: 'P', 0x0422: 'T',
    0x0425: 'X', 0x0423: 'Y',
}


def norm(s):
    """字符归一：全角 ASCII -> 半角；西里尔同形字 -> 拉丁；清理不可见字符。"""
    out = []
    for ch in s:
        o = ord(ch)
        if 0xFF01 <= o <= 0xFF5E:
            out.append(chr(o - 0xFEE0))
        elif o == 0x3000:
            out.append(' ')
        elif o in HOMOGLYPH:
            out.append(HOMOGLYPH[o])
        elif o in (0x00A0, 0x2007):
            out.append(' ')
        elif o in (0x200B, 0x200C, 0x200D, 0xFEFF, 0x00AD):
            pass
        elif o == 0x2013:
            out.append('--')
        elif o in (0x201C, 0x201D):
            out.append('"')
        else:
            out.append(ch)
    return ''.join(out)


def esc(s, state):
    """LaTeX 转义；行内引号按出现顺序配对成 `` ''。"""
    out = []
    for ch in s:
        if ch == '"':
            out.append('``' if state[0] == 0 else "''")
            state[0] ^= 1
        elif ch == '\u2014':          # em dash
            out.append('---')
        elif ch == '\u2018':
            out.append('`')
        elif ch == '\u2019':
            out.append("'")
        elif ch in '\\%#&$_^{}~':
            out.append('\\' + ch)
        else:
            out.append(ch)
    return ''.join(out)


def runs_of(p):
    res = []
    for r in p.findall(W + 'r'):
        pr = r.find(W + 'rPr')
        b = i = u = False
        if pr is not None:
            b = pr.find(W + 'b') is not None and pr.find(W + 'b').get(W + 'val') not in ('0', 'false')
            i = pr.find(W + 'i') is not None and pr.find(W + 'i').get(W + 'val') not in ('0', 'false')
            u = pr.find(W + 'u') is not None and pr.find(W + 'u').get(W + 'val') not in ('none', '0')
        txt = norm(''.join(t.text or '' for t in r.iter(W + 't')))
        if r.find(W + 'tab') is not None:
            txt += TAB
        if txt:
            res.append([txt, b, i, u])
    merged = []
    for it in res:
        if merged and merged[-1][1:] == it[1:]:
            merged[-1][0] += it[0]
        else:
            merged.append(it)
    return merged


def tex_runs(runs, mode='normal', quotes=None):
    """把 run 列表转成 LaTeX 片段。mode='dir' 时正文默认斜体。"""
    q = quotes if quotes is not None else [0]
    out = []
    for txt, b, i, u in runs:
        s = esc(txt, q)
        if mode == 'plain':
            s = esc(txt, q)
        elif mode == 'dir':
            if b and i:
                s = '\\kw{%s}' % s
            elif b:
                s = '\\textbf{%s}' % s
        else:
            if b and i:
                s = '\\kw{%s}' % s
            elif b:
                s = '\\textbf{%s}' % s
            elif i:
                s = '\\textit{%s}' % s
        if u:
            s = '\\underline{%s}' % s
        out.append(s)
    return ''.join(out)


def ppr(p):
    pr = p.find(W + 'pPr')
    d = {'sz': None, 'jc': None, 'ind': {}}
    if pr is None:
        return d
    rpr = pr.find(W + 'rPr')
    sz = rpr.find(W + 'sz') if rpr is not None else None
    if sz is not None:
        d['sz'] = sz.get(W + 'val')
    jc = pr.find(W + 'jc')
    if jc is not None:
        d['jc'] = jc.get(W + 'val')
    ind = pr.find(W + 'ind')
    if ind is not None:
        d['ind'] = {k.split('}')[1]: v for k, v in ind.attrib.items()}
    return d


def is_option_para(raw, ind):
    """是否为选项段（A)–D)），排除 Section B 的悬挂缩进段。"""
    if 'hanging' in ind:
        return False
    first = raw.split(TAB)[0].strip()
    return bool(OPT_START.match(first))


def option_block(paras):
    """把连续的选项段合成一个 options 环境。"""
    cells = []
    for raw, _ind in paras:
        for c in raw.split(TAB):
            if c.strip():
                cells.append(c.strip())
    cols = 2 if any(TAB in raw for raw, _ in paras) else 1
    q = [0]
    lines = ['\\begin{options}' if cols == 1 else '\\begin{options}[%d]' % cols]
    for c in cells:
        num = ''
        m = re.match(r'^(\d+)\.\s*(.*)$', c)
        if m:
            num = '\\qn{%s}' % m.group(1)
            c = m.group(2)
        lines.append('  \\task %s%s' % (num, esc(c, q)))
    lines.append('\\end{options}')
    return lines


def exam_date(src):
    """从文件名 2024.06xxx.docx / 2024.12xxx.docx 解析 (年, 月)。"""
    m = re.search(r'(\d{4})[.\-年](\d{1,2})', os.path.basename(src))
    if m:
        return int(m.group(1)), int(m.group(2))
    return 0, 0


def main(src, dst):
    doc = ET.fromstring(zipfile.ZipFile(src).read('word/document.xml'))
    body = doc.find(W + 'body')
    items = []
    for el in body:
        if el.tag == W + 'tbl':
            items.append(('tbl', el))
        elif el.tag == W + 'p':
            items.append(('p', el))

    lines = []
    i = 0
    while i < len(items):
        kind, el = items[i]

        # ---------------------------------------------------- 选词词库表
        if kind == 'tbl':
            rows = []
            for tr in el.findall(W + 'tr'):
                rows.append([''.join(x.text or '' for x in tc.iter(W + 't')).strip()
                             for tc in tr.findall(W + 'tc')])
            lines.append('% ---- 选词填空词库 ----')
            lines.append('\\begin{wordbank}')
            ents = {}
            for cells in rows:
                for c in cells:
                    m = re.match(r'^([A-O])\)\s*(.+)$', c)
                    if m:
                        ents[m.group(1)] = m.group(2)
            for k in range(0, 15, 3):
                ch = sorted(ents)[k:k+3] + ['', '', ''][:3-len(sorted(ents)[k:k+3])]
                args = []
                for L in ch:
                    args += [L, ents.get(L, '')]
                lines.append('  \\wbrow{%s}{%s}{%s}{%s}{%s}{%s}' % tuple(args))
            lines.append('\\end{wordbank}')
            i += 1
            continue

        runs = runs_of(el)
        raw = ''.join(r[0] for r in runs)
        d = ppr(el)
        ind = d['ind']

        # ---------------------------------------------------- 连续选项段 -> options
        if is_option_para(raw, ind):
            block = []
            while i < len(items) and items[i][0] == 'p':
                r2 = runs_of(items[i][1])
                raw2 = ''.join(x[0] for x in r2)
                ind2 = ppr(items[i][1])['ind']
                if not is_option_para(raw2, ind2):
                    break
                if block and re.match(r'^\d+\.\s', raw2.split(TAB)[0]):
                    break          # 下一题开始，另起一个 options 环境
                block.append((raw2, ind2))
                i += 1
            lines += option_block(block)
            continue

        i += 1

        # ---------------------------------------------------- 空段
        if raw.strip() == '' and TAB not in raw:
            lines.append('\\cetblank')
            continue

        # ---------------------------------------------------- 标题
        if d['sz'] == '36' and d['jc'] == 'center':
            lines.append('\\cettitle{%s}' % tex_runs(runs, mode='plain').strip())
            continue

        # ---------------------------------------------------- Part
        m = re.match(r'^Part\s+([IVX]+)(\s+)(.+?)(\s+)\((\d+ minutes)\)\s*$', raw)
        if m:
            lines.append('\\cetpart{%s}{%s}{%s}'
                         % (m.group(1), m.group(3), m.group(5)))
            continue

        # ---------------------------------------------------- Section
        m = re.match(r'^\s*Section\s+([A-C])\s*$', raw)
        if m:
            lines.append('\\cetsection{%s}' % m.group(1))
            continue

        # ---------------------------------------------------- Directions
        if raw.lstrip().startswith('Directions'):
            body_runs = [list(r) for r in runs]
            body_runs[0][0] = re.sub(r'^\s*Directions\s*[:：]\s*', '', body_runs[0][0])
            if not body_runs[0][0]:
                body_runs = body_runs[1:]
            txt = tex_runs(body_runs, mode='dir')
            lines.append('\\cetdirections{%s}' % txt.strip())
            continue

        # ---------------------------------------------------- Questions x to y
        if re.match(r'^Questions\s+\d+\s+to\s+\d+', raw):
            lines.append('\\cetqshead{%s}' % tex_runs(runs, mode='plain').strip())
            continue

        # ---------------------------------------------------- Passage One/Two
        if re.match(r'^Passage\s+(One|Two)$', raw.strip()):
            lines.append('\\cetpassagelabel{%s}' % raw.strip())
            continue

        # ---------------------------------------------------- 居中文章小标题
        if d['jc'] == 'center':
            lines.append('\\cetpassagehead{%s}' % tex_runs(runs, mode='plain').strip())
            continue

        # ---------------------------------------------------- 题干（编号但无选项，优先于悬挂判断）
        m = re.match(r'^(\d{1,2})\.\s+(.*)$', raw.strip())
        if m and not (36 <= int(m.group(1)) <= 45):
            rest = m.group(2)
            lines.append('\\cetstem{%s}{%s}' % (m.group(1),
                                                 tex_runs(runs, mode='plain').strip()
                                                 .split('.', 1)[-1].strip()
                                                 if rest else ''))
            continue

        # ---------------------------------------------------- 悬挂缩进段（Section B / 匹配题）
        if 'hanging' in ind:
            lines.append('\\cethang{%s}' % tex_runs(runs).strip())
            continue

        # ---------------------------------------------------- 首行缩进 2 字（文章段）
        if ind.get('firstLineChars') in ('200', '440') or ind.get('firstLine') == '440':
            lines.append('\\cetpassage{%s}' % tex_runs(runs).strip())
            continue

        # ---------------------------------------------------- 中文段落
        if CJK.search(raw) and not re.match(r'^\d', raw.strip()):
            lines.append('\\cettrans{%s}' % tex_runs(runs).strip())
            continue

        # ---------------------------------------------------- 其他顶格段
        lines.append('\\cetplain{%s}' % tex_runs(runs).strip())

    with open(dst, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('wrote', dst, len(lines), 'lines')
    return exam_date(src)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
