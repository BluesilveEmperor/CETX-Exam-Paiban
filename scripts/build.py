#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""build.py — 编译与体检：.tex → .pdf（多遍 XeLaTeX）→ 查错误/Overfull/页数 → 清理。

移植自「试题加题库」母本 build.py，保留其工程细节：自动探测 xelatex、中间产物
统一写到 `_build/`（不污染源目录）、rich/tqdm 彩色进度条、退出码判成败。

用法:
    python scripts/build.py                        # 编译 CETX_ROOT 下全部成品（等同 --all）
    python scripts/build.py --all
    python scripts/build.py <a.tex> [b.tex ...]    # 只编指定文件
    python scripts/build.py <目录>                 # 编目录下所有 .tex
    python scripts/build.py --times 3              # 连编次数（默认 2，页脚"共N页"需 2 遍）
    python scripts/build.py --no-bar               # 关进度条
    python scripts/build.py --keep-build           # 保留 _build/ 与 .log 便于排查

行为:
    * xelatex 探测顺序：PATH → 各盘 TeX Live → MiKTeX → Linux/macOS 常见路径
    * 每个 .tex 连编 N 次；PDF 回拷到 .tex 同级目录
    * 体检项：log 中以 "!" 开头的错误、`Overfull \\hbox` 条数（带首个越界行上下文）、页数
    * 成功才清理 `_build/` 与散落的 .aux/.log/.out/.toc；失败自动保留 log
    * 全部成功退出码 0，有失败 1
"""
import glob
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ASSETS = os.path.join(ROOT, 'assets')
TEMPLATE = ASSETS if os.path.isdir(ASSETS) else HERE

TEX_RE = re.compile(r'CET[46]-.*第[一二三四五六]套\.tex$')

try:
    from rich.table import Column
    from rich.console import Console
    from rich.progress import (
        BarColumn, MofNCompleteColumn, Progress, SpinnerColumn,
        TaskProgressColumn, TextColumn, TimeElapsedColumn, TimeRemainingColumn,
    )
except ImportError:
    Progress = None

try:
    from tqdm import tqdm
except ImportError:
    tqdm = None


# ----------------------------------------------------------------- 进度条
class _RichBar:
    """pip 同款彩色进度条（rich 默认主题）。"""

    def __init__(self, total=0, disable=False):
        self.console = Console(highlight=False)
        self.progress = Progress(
            SpinnerColumn(style="cyan"),
            TextColumn("{task.description}", style="cyan", markup=False,
                       table_column=Column(no_wrap=True, overflow="ellipsis", max_width=34)),
            BarColumn(bar_width=None),
            TaskProgressColumn(),
            MofNCompleteColumn(),
            TimeElapsedColumn(),
            TimeRemainingColumn(),
            console=self.console,
            disable=disable,
        )
        self.task = self.progress.add_task("准备编译", total=total)
        self.progress.start()

    def set_description_str(self, desc):
        self.progress.update(self.task, description=desc)

    def write(self, s, **_k):
        self.console.print(s, markup=False, highlight=False, soft_wrap=True)

    def update(self, n=1):
        self.progress.advance(self.task, n)

    def close(self):
        self.progress.stop()


class _PlainBar:
    def __init__(self, total=0, **_):
        self.total = total

    def set_description_str(self, *_a, **_k):
        pass

    def update(self, n=1):
        pass

    def write(self, s, **_k):
        print(s, flush=True)

    def close(self):
        pass


def make_bar(total, no_bar=False):
    if Progress is not None:
        return _RichBar(total=total, disable=(no_bar or not sys.stdout.isatty()))
    if tqdm is not None:
        return tqdm(total=total, ncols=90, dynamic_ncols=True, file=sys.stdout,
                    disable=(True if no_bar else None), colour="magenta", ascii=" ━",
                    bar_format="{desc}  {percentage:3.0f}%|{bar}| {n_fmt}/{total_fmt} "
                               "[{elapsed}<{remaining}]")
    return None


# ----------------------------------------------------------------- 编译引擎
def find_xelatex():
    """PATH → 各盘 TeX Live → MiKTeX → Linux/macOS，不假设固定盘符/年份。"""
    for name in ("xelatex", "xelatex.exe"):
        p = shutil.which(name)
        if p:
            return p
    patterns = [
        r"?:\texlive\*\bin\windows\xelatex.exe",
        r"?:\texlive\*\bin\xelatex.exe",
        r"?:\Program Files\MiKTeX\miktex\bin\x64\xelatex.exe",
        r"?:\Program Files*\MiKTeX*\miktex\bin*\xelatex.exe",
        r"/usr/local/texlive/*/bin/*/xelatex",
        r"/usr/bin/xelatex",
        r"/Library/TeX/texbin/xelatex",
    ]
    for pat in patterns:
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[-1]
    return None


def ensure_class(outdir):
    """把模板复制到 tex 所在目录，保证可独立编译。"""
    for f in ('cet6exam.cls', 'cet6exam.sty'):
        src = os.path.join(TEMPLATE, f)
        dst = os.path.join(outdir, f)
        if os.path.exists(src) and os.path.abspath(src) != os.path.abspath(dst):
            shutil.copyfile(src, dst)


def analyze_log(log_path):
    """取 `!` 错误行与 Overfull 明细（含首个越界行上下文）。"""
    errors, overfull = [], []
    if not os.path.exists(log_path):
        return errors, overfull
    lines = open(log_path, encoding='utf-8', errors='replace').read().split('\n')
    for i, ln in enumerate(lines):
        if ln.startswith('!'):
            errors.append(ln.rstrip())
        elif ln.startswith('Overfull \\hbox'):
            ctx = ''
            for j in range(i + 1, min(i + 4, len(lines))):
                t = lines[j].strip()
                if t.startswith('|'):
                    ctx = t.lstrip('| ').strip()
                    break
            overfull.append((ln.strip(), ctx))
    return errors, overfull


def pdf_pages(pdf):
    if not os.path.exists(pdf):
        return 0
    try:
        out = subprocess.run(['pdfinfo', '-enc', 'UTF-8', pdf], capture_output=True,
                             text=True, encoding='utf-8', errors='replace').stdout
    except Exception:                                        # noqa: BLE001
        return 0
    m = re.search(r'Pages:\s+(\d+)', out)
    return int(m.group(1)) if m else 0


def compile_tex(tex_path, times=2, keep_build=False, verbose=True):
    """编译单个 .tex，返回 {tex, pdf, pages, ok, errors, overfull}。"""
    tex_path = os.path.abspath(tex_path)
    outdir = os.path.dirname(tex_path)
    stem = os.path.splitext(os.path.basename(tex_path))[0]
    build_dir = os.path.join(outdir, '_build')
    ensure_class(outdir)
    os.makedirs(build_dir, exist_ok=True)

    xelatex = find_xelatex()
    if not xelatex:
        print('[ERROR] 未找到 xelatex，请安装 TeX Live 或 MiKTeX 并加入 PATH')
        return {'tex': tex_path, 'pdf': None, 'pages': 0, 'ok': False,
                'errors': ['no xelatex'], 'overfull': []}

    rc = 1
    for _ in range(times):
        proc = subprocess.run(
            [xelatex, '-interaction=nonstopmode', '-halt-on-error',
             '-output-directory=' + os.path.basename(build_dir),
             os.path.basename(tex_path)],
            cwd=outdir, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        rc = proc.returncode
        if rc != 0:
            break

    log = os.path.join(build_dir, stem + '.log')
    errors, overfull = analyze_log(log)
    src_pdf = os.path.join(build_dir, stem + '.pdf')
    ok = rc == 0 and os.path.exists(src_pdf)
    pdf = os.path.join(outdir, stem + '.pdf')
    pages = 0
    if ok:
        shutil.copyfile(src_pdf, pdf)
        pages = pdf_pages(pdf)

    res = {'tex': tex_path, 'pdf': pdf if ok else None, 'pages': pages,
           'ok': ok and not errors, 'errors': errors, 'overfull': overfull}

    if verbose:
        flag = 'ok ' if res['ok'] else '!! '
        extra = ''
        if errors:
            extra += '  错误: %s' % errors[0][:60]
        if overfull:
            extra += '  Overfull %d 条，首条: %s' % (
                len(overfull), overfull[0][1][:40] or overfull[0][0][:40])
        print('%s%-24s %3d 页%s' % (flag, stem, pages, extra))

    if not keep_build and res['ok']:
        shutil.rmtree(build_dir, ignore_errors=True)
        for ext in ('.aux', '.log', '.out', '.toc'):
            for f in glob.glob(os.path.join(outdir, '*' + ext)):
                try:
                    os.remove(f)
                except OSError:
                    pass
    return res


# ----------------------------------------------------------------- 收集与主流程
def collect(argv):
    """解析参数；无位置参数等价 --all（扫描 CETX_ROOT 下全部成品）。"""
    args = [a for a in argv if not a.startswith('--')]
    if '--times' in argv:                       # 剔除 --times 的数值
        k = argv.index('--times')
        if k + 1 < len(argv) and argv[k + 1] in args:
            args = [a for a in args if a != argv[k + 1]]
    files = []
    if '--all' in argv or not args:
        root = os.environ.get('CETX_ROOT') or r'D:\Pictures'
        if '--root' in argv:
            root = argv[argv.index('--root') + 1]
        for d in sorted(os.listdir(root)):
            sub = os.path.join(root, d)
            if os.path.isdir(sub) and re.match(r'^CET[46]-', d):
                files += [os.path.join(sub, f) for f in sorted(os.listdir(sub))
                          if TEX_RE.match(f)]
        return files
    for a in args:
        if os.path.isdir(a):
            files += [os.path.join(a, f) for f in sorted(os.listdir(a))
                      if f.endswith('.tex')]
        else:
            files.append(a)
    return files


def main(argv):
    times, no_bar, keep_build = 2, False, False
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == '--times' and i + 1 < len(argv):
            times = int(argv[i + 1])
            i += 1
        elif a == '--no-bar':
            no_bar = True
        elif a in ('--keep-build', '--keep-log'):
            keep_build = True
        i += 1

    files = collect(argv)
    if not files:
        print('[WARN] 没有找到可编译的 .tex')
        return 0
    if not find_xelatex():
        print('[ERROR] 未找到 xelatex，请安装 TeX Live 或 MiKTeX 并加入 PATH')
        return 1

    bad, failed = 0, []
    bar = make_bar(len(files), no_bar=no_bar) or _PlainBar(total=len(files))
    for tex in files:
        name = os.path.basename(tex)
        bar.set_description_str('编译 ' + (name if len(name) <= 30 else name[:27] + '…'))
        r = compile_tex(tex, times=times, keep_build=keep_build, verbose=False)
        if r['ok']:
            bar.write('  [OK]   %-26s %3d 页' % (name, r['pages']))
        else:
            bad += 1
            failed.append(name)
            bar.write('  [FAIL] %s' % name)
            for e in r['errors'][:4]:
                bar.write('         %s' % e)
            for line, ctx in r['overfull'][:2]:
                bar.write('         %s' % (ctx or line))
        bar.update(1)
    bar.close()

    print('\n完成：%d/%d 成功%s' % (len(files) - bad, len(files),
                                  '，%d 个失败' % bad if bad else ''))
    if failed:
        print('失败清单：')
        for n in failed:
            print('  -', n)
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
