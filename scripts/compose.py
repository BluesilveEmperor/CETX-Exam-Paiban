# -*- coding: utf-8 -*-
"""内容拼装：docx / MinerU content_list.json -> 可编译 .tex（再交给 build.py 编译）。

对外函数（批量入口见 publish.py）：
    build(src_docx, stem, outdir=...)                      # docx 直接转换
    build_json(json_path, stem, year, month, outdir=...)   # MinerU 转换

输出目录默认取源文件所在目录；.tex 写好后调用 build.compile_tex() 编译并体检。
"""
import io
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import build as buildstep   # noqa: E402  （编译与体检）
import gen_tex    # noqa: E402
import json2tex   # noqa: E402

PREAMBLE = r"""%% !TEX program = xelatex
%% ============================================================
%%  @@TITLE@@
%%  源文件：@@SRC@@
%%  编译：xelatex @@STEM@@.tex   （需两遍，页脚"共 N 页"依赖 lastpage）
%%
%%  ——  版式命令一览  ——
%%  \cettitle{居中大标题}                     18pt 粗体，段后 15.6pt
%%  \cetpart{II}{名称}{30 minutes}            名称按版心居中，时长齐右边界
%%  \cetsection{A}                            12pt 粗体
%%  \cetqshead{Questions 1 to 4 are based on ...}
%%  \cetdirections{斜体正文}                  自动加粗体 "Directions:" 前缀
%%  \kw{...}                                  Directions 内的粗斜体重点词
%%  \cetstem{46}{题干}                        题干独立成段（题号 + 题干）
%%
%%  选项统一由 tasks 宏包排布（字母写在正文里，保持真题"列优先"的 A|C、B|D）：
%%  \begin{options}        单列，A) B) C) D) 各占一行
%%  \begin{options}[2]     双列，A)|C) 一行、B)|D) 一行（按阅读顺序书写）
%%      \task \qn{12}A) 选项内容     <- \qn{12} 让题号顶格，与 A) 同行
%%      \task C) 选项内容  \task B) ...  \task D) ...
%%  \end{options}
%%
%%  \cetpassage{正文段}                       首行缩进 2 字
%%  \cethang{A) ...}                          顶格起、回行缩进 1.5 字（匹配题）
%%  \cetpassagehead{居中粗体文章标题}          \cetpassagelabel{Passage One}
%%  \cettrans{中文段落}                        \cetplain{顶格普通段}  \cetblank{空行}
%%  wordbank 环境 + \wbrow{A}{adore}{I}{illegally}
%% ============================================================
\documentclass{cet6exam}

\cetexamdate{@@YEAR@@}{@@MONTH@@}   % 页脚前缀 = 年份后两位 + 两位月份（月份<10 自动补零）
\cetfootlabel{英语六级真题}          % 页脚文字

\begin{document}

"""

TAIL = "\n\\end{document}\n"


def parse_name(path):
    """由文件名解析 (年, 月, 套号)。"""
    base = os.path.basename(path)
    m = re.search(r'(\d{4})[.\-年](\d{1,2})', base)
    year, month = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    s = re.search(r'第\s*([一二三四五六1-6])\s*套', base)
    num = 0
    if s:
        cn = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6}
        num = cn.get(s.group(1), 0) or int(s.group(1))
    return year, month, num


def doc_title(src):
    """取 docx 第一个非空段（标题）。"""
    import zipfile
    from xml.etree import ElementTree as ET
    W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
    doc = ET.fromstring(zipfile.ZipFile(src).read('word/document.xml'))
    for p in doc.find(W + 'body').findall(W + 'p'):
        t = ''.join(x.text or '' for x in p.iter(W + 't')).strip()
        if t:
            return t
    return os.path.splitext(os.path.basename(src))[0]


def _write_tex(outdir, stem, title, srcname, year, month, body):
    head = (PREAMBLE
            .replace('@@TITLE@@', title)
            .replace('@@SRC@@', os.path.basename(srcname))
            .replace('@@STEM@@', stem)
            .replace('@@YEAR@@', str(year))
            .replace('@@MONTH@@', str(month)))
    tex = os.path.join(outdir, stem + '.tex')
    io.open(tex, 'w', encoding='utf-8', newline='\n').write(head + body + TAIL)
    print('wrote', tex)
    return tex


def build(src, stem=None, compile_it=True, outdir=None):
    """docx -> .tex（-> 编译）。"""
    year, month, num = parse_name(src)
    outdir = outdir or os.path.dirname(os.path.abspath(src))
    if stem is None:
        stem = '%02d%02d-%d' % (year % 100, month, num) if (year and num) else \
            os.path.splitext(os.path.basename(src))[0]

    body_path = os.path.join(tempfile.mkdtemp(prefix='cetx-'), 'body.tex')
    gen_tex.main(src, body_path)
    body = io.open(body_path, encoding='utf-8').read()
    os.remove(body_path)

    tex = _write_tex(outdir, stem, doc_title(src), src, year, month, body)
    if compile_it:
        return tex, buildstep.compile_tex(tex)['pdf']
    return tex, None


def build_json(json_path, stem, year, month, compile_it=True, outdir=None):
    """MinerU content_list.json -> .tex（-> 编译）。"""
    import json as _json
    blocks = _json.load(open(json_path, encoding='utf-8'))
    title = ''
    for b in blocks:
        if b.get('text_level') == 1 and b.get('text'):
            title = b['text'].strip()
            break

    body_path = os.path.join(tempfile.mkdtemp(prefix='cetx-'), 'body.tex')
    json2tex.convert(json_path, body_path)
    body = io.open(body_path, encoding='utf-8').read()
    os.remove(body_path)

    outdir = outdir or ROOT
    tex = _write_tex(outdir, stem, title, json_path, year, month, body)
    if compile_it:
        return tex, buildstep.compile_tex(tex)['pdf']
    return tex, None


def batch(folder, level='CET6'):
    """处理某个目录下的真题 docx（跳过解析），输出写回同目录。"""
    import glob
    files = sorted(glob.glob(os.path.join(folder, '*.docx')))
    files = [f for f in files if '解析' not in os.path.basename(f)]
    print('batch', folder, len(files), 'files')
    for f in files:
        year, month, num = parse_name(f)
        cn = ('一', '二', '三', '四', '五', '六')
        if not (year and num):
            print('  跳过（文件名无法解析年月/套号）:', os.path.basename(f))
            continue
        stem = '%s-%02d%02d第%s套' % (level, year % 100, month, cn[num - 1])
        build(f, stem)


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    if '--ocr' in argv:
        idx = argv.index('--ocr')
        build_json(argv[idx + 1], argv[idx + 2], int(argv[idx + 3]), int(argv[idx + 4]))
        return
    if '--batch' in argv:
        idx = argv.index('--batch')
        batch(argv[idx + 1], argv[idx + 2] if len(argv) > idx + 2 else 'CET6')
        return
    src = args[0]
    stem = args[1] if len(args) > 1 else None
    build(src, stem, compile_it='--nocompile' not in argv)


if __name__ == '__main__':
    main(sys.argv[1:])
