# -*- coding: utf-8 -*-
"""校验：生成的 PDF 文本与源 docx 文本逐词一致（忽略标点、连字符、页脚）。

用法: python script/check_text.py <源.docx> <生成的.pdf>
"""
import difflib
import re
import subprocess
import sys
import zipfile
from collections import Counter
from xml.etree import ElementTree as ET

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def docx_tokens(path):
    doc = ET.fromstring(zipfile.ZipFile(path).read('word/document.xml'))
    body = doc.find(W + 'body')
    toks = []
    for el in body:
        if el.tag == W + 'tbl':
            parts = [''.join(t.text or '' for t in tc.iter(W + 't')) for tc in el.iter(W + 'tc')]
        else:
            parts = [''.join(t.text or '' for t in el.iter(W + 't'))]
        for s in parts:
            toks += re.findall(r'[A-Za-z0-9]+', s)
    return toks


def pdf_tokens(path):
    txt = subprocess.run(['pdftotext', '-q', path, '-'], capture_output=True).stdout.decode('utf-8')
    txt = re.sub(r'\d{4}英语六级真题\s*第\s*\d+\s*页\s*共\s*\d+\s*页', ' ', txt)
    return re.findall(r'[A-Za-z0-9]+', txt)


def main(src, pdf):
    a, b = docx_tokens(src), pdf_tokens(pdf)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    bad = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != 'equal':
            bad += 1
            if bad <= 10:
                print('  %-8s docx=%s | pdf=%s' % (tag, a[i1:i2][:6], b[j1:j2][:6]))
    ca, cb = Counter(a), Counter(b)
    missing, extra = ca - cb, cb - ca
    print('  词元 docx=%d pdf=%d | 相同度 %.6f | 缺失 %d 多余 %d'
          % (len(a), len(b), sm.ratio(), sum(missing.values()), sum(extra.values())))
    if missing:
        print('  缺失样本:', list(missing.items())[:8])
    return bad


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
