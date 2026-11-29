# -*- coding: utf-8 -*-
"""校验：MinerU content_list.json 文本 vs 生成 PDF 文本（词频比对）。

用法: python scripts/check_ocr.py <content_list.json> <生成的.pdf>

判读：成对出现的「缺失 a / 多余 ab」= 行尾连字符被 pdftotext 吞掉（如 of-school →
ofschool），不是内容问题；只有单向缺失才是真的丢字。
"""
import json
import re
import subprocess
import sys
from collections import Counter


def jtok(js):
    toks = []
    for b in json.load(open(js, encoding='utf-8')):
        if b.get('type') in ('footer', 'page_number', 'header'):
            continue
        for s in (b.get('text') or '', re.sub(r'<[^>]+>', ' ', b.get('table_body') or '')):
            toks += re.findall(r'[A-Za-z0-9]+', s)
    return toks


def ptok(pdf):
    txt = subprocess.run(['pdftotext', '-q', pdf, '-'],
                         capture_output=True).stdout.decode('utf-8', 'replace')
    txt = re.sub(r'\d{4}英语六级真题\s*第\s*\d+\s*页\s*共\s*\d+\s*页', ' ', txt)
    return re.findall(r'[A-Za-z0-9]+', txt)


def main(js, pdf):
    a, b = Counter(jtok(js)), Counter(ptok(pdf))
    miss, extra = a - b, b - a
    print('%s  词元 json=%d pdf=%d 缺失=%d 多余=%d'
          % (pdf, sum(a.values()), sum(b.values()), sum(miss.values()), sum(extra.values())))
    if miss:
        print('   缺失:', list(miss.items())[:8])
    if extra:
        print('   多余:', list(extra.items())[:8])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
