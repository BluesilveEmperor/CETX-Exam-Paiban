# -*- coding: utf-8 -*-
"""批量排版入口：把真题 PDF/docx 所在目录里的每套卷排成 LaTeX 并写回同目录。

用法:
    python scripts/publish.py                      # 扫描 --root 下所有 CET4-*/CET6-* 目录
    python scripts/publish.py 2506 2512            # 只处理指定期号（YYMM）
    python scripts/publish.py --root "D:/Pictures" 2506

规则:
    * 目录名 CET6-2506 → 级别 CET6、年月 2025.06
    * 有 docx 走 docx 直转；只有 PDF 走 MinerU 缓存（ocr/*.json），缺缓存时自动 OCR
    * 输出 CET6-2506第一套.tex/.pdf，与源 PDF 并列；cls/sty 一并复制，目录可独立编译
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import compose    # noqa: E402
import ocr        # noqa: E402

CN = ('一', '二', '三', '四', '五', '六')   # 输出文件名用中文数字
AR = ('1', '2', '3', '4', '5', '6')        # 源文件名里的套号是阿拉伯数字
DIR_RE = re.compile(r'^(CET[46])-(\d{2})(\d{2})$')


def default_root():
    return os.environ.get('CETX_ROOT') or r'D:\Pictures'


def find_dirs(root, only=None):
    out = []
    for d in sorted(glob.glob(os.path.join(root, 'CET[46]-*'))):
        if not os.path.isdir(d):
            continue
        m = DIR_RE.match(os.path.basename(d))
        if not m:
            continue
        if only and ('%s%s' % (m.group(2), m.group(3))) not in only:
            continue
        out.append((m.group(1), 2000 + int(m.group(2)), int(m.group(3)), d))
    return out


def one_set(d, n, level, yy, mm):
    """处理某一套：优先 docx，其次 MinerU JSON。"""
    stem = '%s-%02d%02d第%s套' % (level, yy % 100, mm, CN[n - 1])
    print('===', os.path.basename(d), n, '->', stem)
    docx = [f for f in os.listdir(d)
            if f.endswith('.docx') and ('第%s套' % AR[n - 1]) in f and '解析' not in f]
    if docx:
        compose.build(os.path.join(d, docx[0]), stem, outdir=d)
        return
    js = [f for f in os.listdir(ocr.cache_dir())
          if f.endswith('.json') and f.startswith('%d.%02d' % (yy, mm))
          and ('第%d套' % n) in f] if os.path.isdir(ocr.cache_dir()) else []
    if not js:
        pdf = [f for f in os.listdir(d)
               if f.lower().endswith('.pdf') and ('第%s套' % AR[n - 1]) in f
               and '解析' not in f]
        if not pdf:
            print('  缺源文件，跳过')
            return
        try:
            _md, js_path = ocr.run(os.path.join(d, pdf[0]))
        except Exception as e:                                # noqa: BLE001
            print('  OCR FAILED:', e)
            return
        js = [os.path.basename(js_path)]
    compose.build_json(os.path.join(ocr.cache_dir(), js[0]), stem, yy, mm, outdir=d)


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    root = default_root()
    if '--root' in argv:
        root = argv[argv.index('--root') + 1]
        args = [a for a in args if a != root]
    only = set(args) or None
    dirs = find_dirs(root, only)
    if not dirs:
        print('未找到 CET4-*/CET6-* 目录，root =', root)
        return
    for level, yy, mm, d in dirs:
        for n in (1, 2, 3):
            one_set(d, n, level, yy, mm)


if __name__ == '__main__':
    main(sys.argv[1:])
