# -*- coding: utf-8 -*-
"""结构自检：每题必须 4 个选项；统计题数/词库行数/填空数；报缺题与重号。

用法:
    python scripts/qa.py                      # 默认扫描 --root 下 CET4-*/CET6-* 的成品
    python scripts/qa.py <a.tex> <b.tex> ...  # 指定文件
    python scripts/qa.py --root "E:/papers"
"""
import collections
import glob
import os
import re
import sys

DIR_RE = r'CET[46]-*第[一二三四五六]套.tex'


def default_files(root):
    return sorted(glob.glob(os.path.join(root, 'CET[46]-*', DIR_RE)))


def check(f):
    txt = '\n'.join(l for l in open(f, encoding='utf-8').read().split('\n')
                    if not l.lstrip().startswith('%%'))
    problems = []
    for blk in re.findall(r'\\begin\{options\}(?:\[\d\])?(.*?)\\end\{options\}', txt, re.S):
        n = blk.count('\\task')
        if n != 4:
            head = re.findall(r'\\qn\{(\d+)\}|\\cetstem\{(\d+)\}', blk)
            problems.append('选项数%d @ %s' % (n, head[0] if head else '?'))
    nums = [int(x) for x in re.findall(r'\\qn\{(\d+)\}', txt)]
    nums += [int(x) for x in re.findall(r'\\cetstem\{(\d+)\}', txt)]
    dup = [k for k, v in collections.Counter(nums).items() if v > 1]
    exp = set(range(1, 26)) | set(range(46, 56))
    if not (set(range(1, 11)) & set(nums)):
        exp = set(range(46, 56))          # 第 3 套常缺整套听力
    miss = sorted(exp - set(nums))
    nb = len(re.findall(r'\\_\\_\\_\d\d\\_\\_\\_', txt))
    nw = txt.count('\\wbrow')
    flag = ' ' if not problems else '!'
    extra = ' 缺题%s' % miss if miss else ''
    dup_s = ' 重号%s' % dup if dup else ''
    print('%s %-22s 题数=%-3d 词库=%-3d 填空=%-3d %s%s%s'
          % (flag, os.path.basename(f)[:-4], len(nums), nw, nb,
             '; '.join(problems), extra, dup_s))


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    root = os.environ.get('CETX_ROOT') or r'D:\Pictures'
    if '--root' in argv:
        root = argv[argv.index('--root') + 1]
        args = [a for a in args if a != root]
    files = args or default_files(root)
    if not files:
        print('没有找到成品 .tex，root =', root)
        return
    for f in files:
        check(f)


if __name__ == '__main__':
    main(sys.argv[1:])
