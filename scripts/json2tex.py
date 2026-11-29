# -*- coding: utf-8 -*-
"""MinerU content_list.json -> cet6exam .tex 正文。

用法: python script/json2tex.py <content_list.json> <输出.tex 正文>

结构映射（六级真题固定体例）：
  text_level=1            -> \\cettitle
  text_level=2 Part       -> \\cetpart（名称/时长可能在后一块）
  text_level=2 Section    -> \\cetsection
  text_level=2 Questions  -> \\cetqshead
  text_level=2 Passage N  -> \\cetpassagelabel
  其他 level=2 标题        -> \\cetpassagehead
  table                   -> wordbank
  正文块                   -> directions / options / cethang / cetpassage / cettrans
"""
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_tex import norm, esc  # noqa: E402

CJK = re.compile(r'[\u4e00-\u9fff]')
OPTMARK = re.compile(r'(?:^|\s)([A-D])\)\s')
PART_RE = re.compile(r'^Part\s+([IVX]+)\s*(.*)$')
SEC_RE = re.compile(r'^Section\s+([A-C])$')
QS_RE = re.compile(r'^(Questions\s+\d+\s+to\s+\d+.*)$')
PASS_RE = re.compile(r'^(Passage\s+(?:One|Two|Three))$')
MIN_RE = re.compile(r'^\(?\s*(\d+)\s*min(?:ute)?s?\s*\)?$')
COL2_MAXLEN = 42          # 单行合并块里判 2 列的字数阈值
# MinerU 偶尔漏掉 Part 名称，按六级固定体例兜底
PART_DEFAULT = {'I': 'Writing', 'II': 'Listening Comprehension',
                'III': 'Reading Comprehension', 'IV': 'Translation'}


def esc1(s):
    return esc(s, [0])


def texify(s):
    """MinerU 行内标记 -> LaTeX：去 md 转义，**粗** / *斜* 转换，其余转义。"""
    s = re.sub(r'\\([_*#\[\]()`])', r'\1', s)
    segs = re.split(r'(\*\*.+?\*\*|\*[^*]+\*)', s)
    out = []
    for seg in segs:
        if seg.startswith('**') and seg.endswith('**') and len(seg) > 4:
            out.append('\\textbf{%s}' % esc(seg[2:-2], [0]))
        elif seg.startswith('*') and seg.endswith('*') and len(seg) > 2:
            out.append('\\textit{%s}' % esc(seg[1:-1], [0]))
        else:
            out.append(esc(seg, [0]))
    return ''.join(out)


def split_options(s):
    """切出 (前导正文, [(字母, 正文)...])。"""
    marks = []
    for m in OPTMARK.finditer(s):
        marks.append((m.start(1), m.group(1)))
    if not marks:
        return s.strip(), []
    head = s[:marks[0][0]].strip()
    items = []
    for k, (pos, letter) in enumerate(marks):
        end = marks[k + 1][0] if k + 1 < len(marks) else len(s)
        items.append((letter, s[pos + 2:end].strip()))
    return head, items


SENT = '\x02'


def mark_blanks(text):
    """把选词填空的空格标记统一替换为无编号哨兵（编号留给全局顺序分配）。

    兼容三种形态：\\_27\\_ / \\_\\_27 / 裸数字 27（仅 26-35）。
    """
    text = re.sub(r'[\\_＿]{1,}\s*(\d{2})\s*[\\_＿]{0,}', SENT, text)

    def bare(m):
        return SENT if 26 <= int(m.group(1)) <= 35 else m.group(1)
    return re.sub(r'(?<=\s)(\d{2})(?=[\s.,;:!?)\u201d"])', bare, text)


def number_blanks(texts, start_no=26):
    """按出现顺序把哨兵编号为 ___26___ …（此处输出已转义的 \\_\\_\\_nn\\_\\_\\_）。"""
    n = start_no
    out = []
    for t in texts:
        while SENT in t:
            t = t.replace(SENT, '\\_\\_\\_%d\\_\\_\\_' % n, 1)
            n += 1
        out.append(t)
    return out, n - start_no


def split_question_lines(blocks):
    """块内若出现以 "12. " 开头的新行（MinerU 会把下一题粘到上一块），拆成独立块。"""
    out = []
    for b in blocks:
        t = b.get('text') or ''
        if b.get('type') != 'text' or '\n' not in t:
            out.append(b)
            continue
        parts = re.split(r'\n(?=\d{1,2}\.\s)', t)
        if len(parts) == 1:
            out.append(b)
            continue
        for part in parts:
            nb = dict(b)
            nb['text'] = part
            out.append(nb)
    return out


class Builder(object):
    def __init__(self):
        self.out = []
        self.warn = []
        self.part = ''
        self.section = ''
        self.in_cloze = False
        self.cloze_idx = []
        self.pending = None

    # ---------------------------------------------------- 组件
    def emit_part(self, num, name, mins):
        self.out.append('\\cetpart{%s}{%s}{%s minutes}' % (num, name, mins or '30'))

    def flush(self):
        """落盘暂存的题目（等待后续独立选项块合并完毕）。"""
        if not self.pending:
            return
        num, stem, items, cols = self.pending
        self.pending = None
        self._emit_question(num, stem, items, cols)

    def add_options(self, more):
        """把独立选项块的选项并入上一题；重复字母丢弃。"""
        if not self.pending:
            return False
        num, stem, items, cols = self.pending
        seen = {l for l, _ in items}
        add = [(l, t) for l, t in more if l not in seen]
        if not add:
            return False
        if len(more) >= 2:
            cols = 2
        self.pending = (num, stem, items + add, cols)
        return True

    def question(self, num, stem, items, cols):
        self.flush()
        self.pending = (num, stem, items, cols)

    def _emit_question(self, num, stem, items, cols):
        if stem:
            self.out.append('\\cetstem{%s}{%s}' % (num, texify(stem)))
            pre0 = ''
        else:
            pre0 = '\\qn{%s}' % num
        self.out.append('\\begin{options}' if cols == 1 else '\\begin{options}[%d]' % cols)
        for k, (letter, txt) in enumerate(items):
            self.out.append('  \\task %s%s) %s' % (pre0 if k == 0 else '', letter, texify(txt)))
        self.out.append('\\end{options}')

    def wordbank(self, html):
        rows = []
        for tr in re.findall(r'<tr>(.*?)</tr>', html, re.S):
            rows.append([re.sub(r'<[^>]+>', '', td).strip()
                         for td in re.findall(r'<td>(.*?)</td>', tr, re.S)])
        self.out.append('\\begin{wordbank}')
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
            self.out.append('  \\wbrow{%s}{%s}{%s}{%s}{%s}{%s}' % tuple(args))
        self.out.append('\\end{wordbank}')

    # ---------------------------------------------------- 主流程
    def build(self, blocks):
        blocks = [b for b in blocks
                  if b.get('type') not in ('footer', 'page_number', 'header')
                  and (b.get('text') or b.get('table_body'))]
        blocks = split_question_lines(blocks)
        i, n = 0, len(blocks)
        while i < n:
            b = blocks[i]
            i += 1
            typ = b['type']
            text = norm(b.get('text') or '')
            s = text.strip()

            if typ == 'table':
                self.wordbank(b.get('table_body') or '')
                continue
            if not s or s == '音频':
                continue
            standalone_opt = (bool(re.match(r'^[A-D]\)\s', s)) and len(text) < 120
                              and not (self.part == 'III' and self.section == 'B'))
            if not standalone_opt:
                self.flush()      # 上一题确认结束后再落盘，保证顺序

            lvl = b.get('text_level')

            if lvl is None:
                if (re.match(r'^Part\s+[IVX]+\b', s) and len(s) < 80) \
                        or SEC_RE.match(s) \
                        or (re.match(r'^Questions\s+\d+\s+to\s+\d+', s) and len(s) < 120) \
                        or PASS_RE.match(s):
                    lvl = 2

            if lvl == 1:
                self.out.append('\\cettitle{%s}' % texify(s))
                continue

            if lvl == 2:
                m = PART_RE.match(s)
                if m:
                    num, rest = m.group(1), m.group(2).strip()
                    name, mins = '', ''
                    mm = re.match(r'^(.*?)\s*\(\s*(\d+)\s*min', rest)
                    if mm:
                        name, mins = mm.group(1).strip(), mm.group(2)
                    else:
                        name = rest
                        if not name:
                            j = i
                            while j < n and j <= i + 3:
                                t2 = norm(blocks[j].get('text') or '').strip()
                                if not t2:
                                    j += 1
                                    continue
                                mt = MIN_RE.match(t2)
                                if mt:
                                    mins = mt.group(1)
                                    j += 1
                                    break
                                mn = re.match(r'^(.*?)\s*\(\s*(\d+)\s*min.*?\)\s*$', t2)
                                if mn:
                                    name = name or mn.group(1).strip()
                                    mins = mn.group(2)
                                    j += 1
                                    break
                                if not name and re.match(r'^[A-Za-z][A-Za-z ]{2,30}$', t2):
                                    name = t2
                                    j += 1
                                    continue
                                break
                            i = j
                    self.emit_part(num, name or PART_DEFAULT.get(num, ''), mins or '30')
                    self.part, self.section = num, ''
                    continue
                m = SEC_RE.match(s)
                if m:
                    self.out.append('\\cetsection{%s}' % m.group(1))
                    self.section = m.group(1)
                    self.in_cloze = False
                    continue
                m = QS_RE.match(s)
                if m:
                    self.out.append('\\cetqshead{%s}' % texify(m.group(1)))
                    continue
                m = PASS_RE.match(s)
                if m:
                    if self.part == 'III' and self.section != 'C':
                        self.out.append('\\cetsection{C}')
                        self.section = 'C'
                    self.out.append('\\cetpassagelabel{%s}' % m.group(1))
                    continue
                self.out.append('\\cetpassagehead{%s}' % texify(s))
                continue

            # ---------------- 正文块
            if s.startswith('Directions'):
                # MinerU 偶尔漏掉 Part III 的 "Section A" 标题，靠 Directions 内容补齐
                if 'ten blanks' in s.lower() and self.part == 'III' and self.section != 'A':
                    self.out.append('\\cetsection{A}')
                    self.section, self.in_cloze = 'A', True
                else:
                    self.in_cloze = 'ten blanks' in s.lower()
                body = re.sub(r'^Directions\s*[:：]\s*', '', text, flags=re.S)
                dl = [x.strip() for x in body.split('\n') if x.strip()]
                self.out.append('\\cetdirections{%s}' % texify(dl[0]))
                for extra in dl[1:]:
                    self.out.append('\\cetplain{%s}' % texify(extra))
                continue

            lines = [x for x in text.split('\n') if x.strip()]
            m = re.match(r'^(\d{1,2})\.\s*(.*)$', lines[0]) if lines else None
            if m and any(OPTMARK.search(x) for x in lines):
                num = m.group(1)
                stem, items = split_options(m.group(2))
                per_line = len(items)
                for ln in lines[1:]:
                    h, more = split_options(ln)
                    if more:
                        if not stem and not items:
                            stem = h
                        items += more
                        per_line = max(per_line, len(more))
                # 续块：MinerU 有时把同一题拆成多个块
                j, extra = i, 0
                while j < n and len(items) < 4 and extra < 3:
                    nb = blocks[j]
                    nt = norm(nb.get('text') or '')
                    if nb.get('text_level') or not nt.strip():
                        break
                    nl = [x for x in nt.split('\n') if x.strip()]
                    if not nl or not re.match(r'^[A-D]\)\s', nl[0]):
                        break
                    for ln in nl:
                        _h, more = split_options(ln)
                        seen = {l for l, _ in items}
                        items += [(l, t) for l, t in more if l not in seen]
                        per_line = max(per_line, len(more))
                    j += 1
                    extra += 1
                i = j

                # 列数：单行合并块按选项长度判断，多行块按行内选项数
                if len(lines) == 1:
                    longest = max((len(t) for _, t in items), default=0)
                    cols = 2 if longest <= COL2_MAXLEN and len(items) >= 3 else 1
                else:
                    cols = 2 if per_line >= 2 else 1
                if len(items) != 4:
                    self.warn.append('Q%s 选项数 %d' % (num, len(items)))
                self.question(num, stem, items, cols)
                continue

            # 独立成块的选项（MinerU 把 A)/B)/C)/D) 各自切块，或重复上一题末项）
            if (re.match(r'^[A-D]\)\s', s) and len(text) < 120
                    and not (self.part == 'III' and self.section == 'B')):
                merged = False
                for ln in lines:
                    _h, more = split_options(ln)
                    if more and self.add_options(more):
                        merged = True
                if not merged:
                    self.warn.append('未归属的选项段: %s' % s[:30])
                continue

            if re.match(r'^\d{1,2}\.\s', lines[0]) or re.match(r'^[A-N]\)\s', lines[0]):
                # Section B 的匹配题句用悬挂缩进；其余"只有题干没有选项"的题先暂存，
                # 等后面独立成块的 A)~D) 并进来
                if (re.match(r'^A\)', s) and len(text) > 150
                        and self.part == 'III' and self.section != 'B'):
                    self.out.append('\\cetsection{B}')
                    self.section, self.in_cloze = 'B', False
                mn0 = re.match(r'^(\d{1,2})\.', lines[0])
                is_statement = mn0 and 36 <= int(mn0.group(1)) <= 45   # 匹配题固定 36-45
                if mn0 and not is_statement and not (self.part == 'III' and self.section == 'B'):
                    mq = re.match(r'^(\d{1,2})\.\s*(.*)$', lines[0])
                    self.question(mq.group(1), mq.group(2), [], 1)
                    continue
                self.in_cloze = False
                self.out.append('\\cethang{%s}' % texify(text))
                continue

            # 选词填空正文（优先于 CJK 判断：文中可能有中文注释）
            if self.in_cloze:
                self.cloze_idx.append(len(self.out))
                self.out.append('\\cetpassage{%s}' % texify(mark_blanks(text)))
                continue

            if CJK.search(s):
                self.out.append('\\cettrans{%s}' % texify(text))
                continue

            self.out.append('\\cetpassage{%s}' % texify(text))
        return self.out


def convert(json_path, out_path):
    blocks = json.load(open(json_path, encoding='utf-8'))
    b = Builder()
    build_blocks = blocks
    # Section A 选词填空：标记区间
    out = b.build(build_blocks)
    # 选词填空：全局按顺序编号
    if b.cloze_idx:
        bodies = []
        for idx in b.cloze_idx:
            m = re.match(r'^\\cetpassage\{(.*)\}$', out[idx], re.S)
            bodies.append(m.group(1) if m else '')
        bodies, n = number_blanks(bodies)
        for idx, t in zip(b.cloze_idx, bodies):
            out[idx] = '\\cetpassage{%s}' % t
        if n != 10:
            print('  ! 选词填空空格数 %d（应为 10）' % n)
    io.open(out_path, 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
    print('wrote', out_path, len(out), 'lines')
    for w in b.warn[:20]:
        print('  ! ', w)
    return out_path


if __name__ == '__main__':
    convert(sys.argv[1], sys.argv[2])
