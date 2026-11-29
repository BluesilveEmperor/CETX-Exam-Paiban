#!/usr/bin/env python
# -*- coding: utf-8 -*-
r"""build.py — 一键编译本文件夹内的 .tex（母本副本，可整份复制到任一含 .tex 的文件夹）

用法：
    python build.py                 # 编译本文件夹全部 *.tex，每个连编两次
    python build.py a.tex b.tex     # 只编指定文件
    python build.py --times 3       # 自定义连编次数（有目录/交叉引用时用 3）
    python build.py --no-bar        # 关闭进度条
    python build.py --keep-build    # 保留 _build/ 与 .log（默认成功后清理）

行为：
    * 以脚本所在目录为工作目录，可从任意位置运行（python path/to/build.py）
    * 自动探测 xelatex：shutil.which → 各盘 texlive → MiKTeX → Linux/macOS
    * 中间产物（.aux/.log/.out/.toc/pdf）统一写到 _build/，不污染源目录；PDF 回拷本目录
    * 每个 .tex 连编 N 次（lastpage 页码、目录、交叉引用才准）
    * 体检：log 中 "!" 开头错误、`Overfull \hbox` 条数（带首个越界行上下文）、页数
    * 成功才清理 _build/ 与本文件对应的 .aux/.log/.out/.toc；失败自动保留 log
    * rich / tqdm 彩色进度条，未安装则纯文本；输出重定向时自动关闭
    * 全部成功退出码 0，有失败 1
"""
import glob
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "_build")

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


class _RichBar:
    """pip 同款彩色进度条（rich 默认主题：进行中粉、完成转绿）。"""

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


def find_xelatex():
    for name in ("xelatex", "xelatex.exe"):
        p = shutil.which(name)
        if p:
            return p
    for pat in (r"?:\texlive\*\bin\windows\xelatex.exe",
                r"?:\texlive\*\bin\xelatex.exe",
                r"?:\Program Files\MiKTeX\miktex\bin\x64\xelatex.exe",
                r"?:\Program Files*\MiKTeX*\miktex\bin*\xelatex.exe",
                r"/usr/local/texlive/*/bin/*/xelatex",
                r"/usr/bin/xelatex",
                r"/Library/TeX/texbin/xelatex"):
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[-1]
    return None


def analyze_log(log_path):
    """返回 (错误行, Overfull 明细)。"""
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


def compile_one(xelatex, tex, times, keep_build):
    base = os.path.splitext(os.path.basename(tex))[0]
    os.makedirs(BUILD, exist_ok=True)
    rc = 1
    for _ in range(times):
        proc = subprocess.run(
            [xelatex, "-interaction=nonstopmode", "-halt-on-error",
             "-output-directory=" + os.path.basename(BUILD), os.path.basename(tex)],
            cwd=HERE, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        rc = proc.returncode
        if rc != 0:
            break

    errors, overfull = analyze_log(os.path.join(BUILD, base + ".log"))
    src_pdf = os.path.join(BUILD, base + ".pdf")
    ok = rc == 0 and os.path.exists(src_pdf)
    pages = 0
    if ok:
        shutil.copyfile(src_pdf, os.path.join(HERE, base + ".pdf"))
        pages = pdf_pages(os.path.join(HERE, base + ".pdf"))

    res = {'ok': ok and not errors, 'pages': pages, 'errors': errors, 'overfull': overfull}
    if not keep_build and res['ok']:
        shutil.rmtree(BUILD, ignore_errors=True)
        for ext in (".aux", ".log", ".out", ".toc"):
            f = os.path.join(HERE, base + ext)
            if os.path.exists(f):
                try:
                    os.remove(f)
                except OSError:
                    pass
    return res


def main():
    argv = sys.argv[1:]
    times, no_bar, keep_build = 2, False, False
    args = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--times" and i + 1 < len(argv):
            times = int(argv[i + 1])
            i += 1
        elif a == "--no-bar":
            no_bar = True
        elif a in ("--keep-build", "--keep-log"):
            keep_build = True
        elif a.startswith("--"):
            print("[WARN] 忽略未知参数 %s" % a)
        else:
            args.append(a)
        i += 1

    xelatex = find_xelatex()
    if not xelatex:
        print("[ERROR] 未找到 xelatex，请安装 TeX Live 或 MiKTeX 并加入 PATH")
        return 1
    print("[OK] xelatex: %s" % xelatex)

    if args:
        texs = [os.path.join(HERE, a) for a in args]
        texs = [t for t in texs if os.path.exists(t)]
    else:
        texs = sorted(glob.glob(os.path.join(HERE, "*.tex")))
    if not texs:
        print("[WARN] 当前目录没有 .tex 文件")
        return 0

    bad, failed = 0, []
    bar = make_bar(len(texs), no_bar=no_bar) or _PlainBar(total=len(texs))
    for tex in texs:
        name = os.path.basename(tex)
        bar.set_description_str("编译 " + (name if len(name) <= 30 else name[:27] + "…"))
        r = compile_one(xelatex, tex, times, keep_build)
        if r["ok"]:
            bar.write("  [OK]   %-34s %3d 页" % (name, r["pages"]))
        else:
            bad += 1
            failed.append(name)
            bar.write("  [FAIL] %s" % name)
            for e in r["errors"][:4]:
                bar.write("         %s" % e)
            for line, ctx in r["overfull"][:2]:
                bar.write("         %s" % (ctx or line))
        bar.update(1)
    bar.close()

    print("\n完成：%d/%d 成功%s" % (len(texs) - bad, len(texs),
                                  "，%d 个失败" % bad if bad else ""))
    if failed:
        print("失败清单：")
        for n in failed:
            print("  -", n)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
