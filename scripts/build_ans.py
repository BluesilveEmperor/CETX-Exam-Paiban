# -*- coding: utf-8 -*-
"""全量：解析册 PDF -> MinerU -> cet6analysis 排版 -> 编译，产物写回源目录。

用法:
    python analysis/build_ans.py                 # 处理 D:\\Pictures\\CET6-* 下全部解析 PDF
    python analysis/build_ans.py 2406 2506       # 只处理指定期号
    python analysis/build_ans.py --no-ocr        # 只用已有 OCR 缓存

产物：<源目录>/CET6-<YYMM>第<X>套解析.tex/.pdf（cls 一并复制，目录可独立编译）
"""
import glob
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, 'script'))
import json2ana      # noqa: E402
import ocr           # noqa: E402

CN = ('一', '二', '三')
OCR_DIR = os.path.join(ROOT, 'ocr')
CLS = ('cet6analysis.cls',)


def find(root=r'D:\Pictures', only=None):
    out = []
    for d in sorted(glob.glob(os.path.join(root, 'CET6-*'))):
        m = re.match(r'CET6-(\d{2})(\d{2})$', os.path.basename(d))
        if not m:
            continue
        if only and ('%s%s' % (m.group(1), m.group(2))) not in only:
            continue
        for f in sorted(os.listdir(d)):
            if f.startswith('CET6-'):          # 跳过本脚本自己的产物，避免自我吞噬
                continue
            if '解析' in f and f.lower().endswith('.pdf'):
                s = re.search(r'第\s*([一二三123])\s*套', f)
                if not s:
                    continue
                n = '一二三'.index(s.group(1)) + 1 if s.group(1) in '一二三' else int(s.group(1))
                out.append((m.group(1) + m.group(2), n, os.path.join(d, f), d))
    return out


def ensure_files(d):
    for f in CLS:
        src = os.path.join(HERE, f)
        dst = os.path.join(d, f)
        if os.path.abspath(src) != os.path.abspath(dst):
            shutil.copyfile(src, dst)


def compile_tex(path):
    d, stem = os.path.dirname(path), os.path.splitext(os.path.basename(path))[0]
    build = os.path.join(d, '_build')
    os.makedirs(build, exist_ok=True)
    rc = 1
    for _ in range(2):
        r = subprocess.run(['xelatex', '-interaction=nonstopmode', '-halt-on-error',
                            '-output-directory=_build', stem + '.tex'],
                           cwd=d, stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        rc = r.returncode
        if rc:
            break
    log = os.path.join(build, stem + '.log')
    txt = open(log, encoding='utf-8', errors='replace').read() if os.path.exists(log) else ''
    errs = [l for l in txt.split('\n') if l.startswith('!')]
    over = txt.count('Overfull \\hbox')
    pages = 0
    pdf = os.path.join(build, stem + '.pdf')
    if rc == 0 and os.path.exists(pdf):
        shutil.copyfile(pdf, os.path.join(d, stem + '.pdf'))
        info = subprocess.run(['pdfinfo', os.path.join(d, stem + '.pdf')],
                              capture_output=True).stdout.decode('utf-8', 'replace')
        m = re.search(r'Pages:\s+(\d+)', info)
        pages = int(m.group(1)) if m else 0
    if rc == 0 and not errs:
        shutil.rmtree(build, ignore_errors=True)
    return rc, pages, errs, over


def main(argv):
    only = set(a for a in argv if not a.startswith('--'))
    no_ocr = '--no-ocr' in argv
    items = find(only=only or None)
    print('待处理解析册：%d 份' % len(items), flush=True)
    rows = []
    for i, (period, n, pdf, d) in enumerate(items, 1):
        stem = 'CET6-%s第%s套解析' % (period, CN[n - 1])
        print('[%d/%d] %s  <- %s' % (i, len(items), stem, os.path.basename(pdf)), flush=True)
        js = os.path.join(OCR_DIR, os.path.splitext(os.path.basename(pdf))[0] + '.json')
        if not os.path.exists(js):
            if no_ocr:
                print('   跳过（无 OCR 缓存）', flush=True)
                continue
            try:
                _md, js = ocr.run(pdf, OCR_DIR)
            except Exception as e:                      # noqa: BLE001
                print('   OCR 失败:', e, flush=True)
                rows.append((stem, '-', '-', 'OCR失败'))
                continue
        tex = os.path.join(d, stem + '.tex')
        try:
            yy, mm = 2000 + int(period[:2]), int(period[2:])
            json2ana.main(js, tex, yy, mm)
        except Exception as e:                          # noqa: BLE001
            print('   转换失败:', e, flush=True)
            rows.append((stem, '-', '-', '转换失败'))
            continue
        ensure_files(d)
        rc, pages, errs, over = compile_tex(tex)
        flag = 'ok' if rc == 0 and not errs else 'FAIL'
        print('   %s  %d 页  Overfull %d  %s' % (flag, pages, over, errs[:1]), flush=True)
        rows.append((stem, pages, over, flag))

    print('\n=== 汇总')
    for stem, pages, over, flag in rows:
        print('%-24s %4s 页  Overfull %-3s %s' % (stem, pages, over, flag))
    bad = sum(1 for r in rows if r[3] != 'ok')
    print('共 %d 份，失败 %d' % (len(rows), bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
