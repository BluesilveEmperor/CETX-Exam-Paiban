# -*- coding: utf-8 -*-
"""MinerU content_list.json（解析册） -> cet6analysis 正文。

用法: python analysis/json2ana.py <解析.json> <输出.tex> [年月]

结构规则（源自 2024.06 解析册的实际 OCR 形态）：
  text_level=1 含“解析”      -> \\analysistitle
  "Part X ➤ Name"            -> \\apart
  "Section A|B" / "Section"  -> \\asection（裸 Section 视作 C）
  Conversation/Passage/Recording -> \\aconv（并重置区块编号）
  短标题（• 听力原文 •、· 答案详解 · …） -> \\ablock{自动编号}{标题}
  "26. A) alleviate (vt. 减轻)" -> \\aword
  "37. 题干译文 …"            -> \\aqtrans
  "N. 英文题干 中文题干" + A)~D) -> \\aqitem + \\aopt（正确项由后文“X项/选项 X”反推加框）
  "解析 …"                    -> \\aparse
  "M: / W: …"                -> \\alisten
  其他                        -> \\zhpara（含中文）/ \\enpara（纯英文）
"""
import io
import json
import re
import sys

CJK = re.compile(r'[\u4e00-\u9fff]')
OPT = re.compile(r'([A-D])[)）]\s*(.*?)(?=\s+[A-D][)）]|$)')
PART = re.compile(r'^Part\s*([IVX]+)\s*[➤►▸▶»]*\s*(.+)$')
SUB = re.compile(r'^(?:[•·∙⋅\-–—*]\s*)?(.+?)(?:\s*[•·∙⋅\-–—*])?$')
DECOR = '•·∙⋅-–—*&★ '
CN_NUM = '①②③④⑤⑥⑦⑧⑨⑩'
HEADS = {'审题', '审题思路', '参考范文&点评', '范文&译文', '范文译文', '范文点评',
         '亮点词汇', '写作句型', '核心词汇', '话题词汇', '写作模板', '答案详解',
         '听力原文', '全文翻译', '概览', '重难点单词及短语', '难词译注', '难词解析',
         '参考译文', '译点精析', '答案速查', '定位解析', '结构框图', '干扰项注释',
         '选项归类'}


def clean_title(t):
    t = t.strip(' ：:、．.')
    t = re.sub(r'(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])', '', t)   # 中文之间的空格
    for ch in '•·∙⋅–—*':
        t = t.replace(ch, '')
    t = t.replace('由题', '审题').replace('，', '').strip()
    return t.strip(' -')


def is_en(s):
    return not CJK.search(s)


def split_stem(s):
    """把 'N. English stem 中文题干' 拆成 (英, 中)。"""
    m = re.match(r'^(\d{1,2})\.\s*(.*)$', s, re.S)
    if not m:
        return None
    num, rest = m.group(1), m.group(2).strip()
    k = CJK.search(rest)
    if k:
        i = k.start()
        # 向前吃掉空白
        while i > 0 and rest[i - 1] in ' \t\u3000':
            i -= 1
        return num, rest[:i].strip(), rest[i:].strip()
    return num, rest, ''


class Ana(object):
    def __init__(self):
        self.out = []
        self.badge = 0
        self.qbuf = None      # (num, en, zh, opts)
        self.ann = False      # 当前是否处于「范文&点评」双栏区块
        self.date = (2024, 6)
        self.pend_en = []
        self.pend_notes = []
        self.vocab_rows = []      # 「核心词汇/亮点词汇/重难点单词」三线表缓冲
        self.wb_rows = []         # 词库框（A)–O) 选项盒）缓冲
        self.vocab = False        # 当前是否处于词汇区块

    # ---------------------------------------------------------- 基础
    def emit(self, s):
        self.out.append(s)

    def flush_q(self):
        if not self.qbuf:
            return
        num, en, zh, opts, ans = self.qbuf
        self.qbuf = None
        self.emit('\\aqitem{%s}{%s}{%s}' % (num, tex(en), tex(zh)))
        if opts:
            cells = []
            for letter, t in opts:
                body = '%s)~%s' % (letter, tex(t))
                if ans and letter == ans:
                    body = '\\acorrect{%s}' % body
                cells.append(body)
            while len(cells) < 4:
                cells.append('')
            self.emit('\\aopt{%s}{%s}{%s}{%s}' % tuple(cells[:4]))

    def flush_ann(self):
        """把缓冲的英文段落 + 编号批注排成 anablock（右栏批注）。"""
        if not (self.pend_en or self.pend_notes):
            self.ann = False
            return
        if self.pend_en and self.pend_notes:
            self.emit('\\begin{anablock}')
            for p in self.pend_en:
                self.emit('\\enpara{%s}' % p)
            self.emit('\\switchcolumn')
            for n, t in self.pend_notes:
                self.emit('\\anote{%s}{%s}' % (n, t))
            self.emit('\\end{anablock}')
        else:
            for p in self.pend_en:
                self.emit('\\enpara{%s}' % p)
            for n, t in self.pend_notes:
                self.emit('\\zhpara{%s}' % t)
        self.pend_en, self.pend_notes = [], []
        self.ann = False

    def flush_wordbank(self):
        """词库框：有词类→分组三线表；无词类→3 列密集网格。"""
        if not self.wb_rows:
            return
        rows = self.wb_rows
        self.wb_rows = []
        if any(cat for cat, _ in rows):
            self.emit_opttable([[cat or '', e] for cat, e in rows])
            return
        entries = [e for _, e in rows]
        cols = 3
        out = ['\\par\\vspace{1mm}\\noindent',
               '\\setlength{\\tabcolsep}{3pt}\\renewcommand{\\arraystretch}{1.3}',
               '\\begin{tabular}{@{}' + 'p{48mm}' * cols + '@{}}',
               '\\toprule']
        for k in range(0, len(entries), cols):
            chunk = entries[k:k + cols] + [''] * (cols - len(entries[k:k + cols]))
            out.append(' & '.join(tex(c) for c in chunk) + ' \\\\')
        out += ['\\bottomrule', '\\end{tabular}\\par\\vspace{1.8mm}']
        for l in out:
            self.emit(l)

    def flush_vocab(self):
        """把缓冲的词条输出成三线表。"""
        self.flush_wordbank()
        if not self.vocab_rows:
            return
        self.emit('\\begin{wordtable}')
        for w, ipa, pos, mean in self.vocab_rows:
            ipa_s = '[%s]' % ipa if ipa else ''
            pos = re.sub(r'\ba\.', 'adj.', pos)
            self.emit('\\wrow{%s}{%s}{%s}{%s}' % (tex(w), tex(ipa_s), tex(pos), tex(mean)))
        self.emit('\\end{wordtable}')
        self.vocab_rows = []

    def emit_opttable(self, rows):
        """选项归类表：组列只在每组首行显示，词条列 = X) 单词 释义。"""
        g = max(1, min(max(len(r) for r in rows) - 1, 3))
        gw = {1: 30, 2: 28, 3: 20}.get(g, 24)
        entry_w = '%dmm' % (149 - gw * g - 4)
        widths = ['%dmm' % gw] * g + [entry_w]
        spec = ''.join('>{\\raggedright\\arraybackslash}p{%s}' % w for w in widths)
        heads = (['词类', '词形', '细分'][:g] + ['选项与释义'])
        out = ['\\par\\vspace{1mm}\\noindent',
               '\\setlength{\\tabcolsep}{3pt}\\renewcommand{\\arraystretch}{1.25}',
               '\\begin{tabular}{@{}%s@{}}' % spec,
               '\\toprule',
               ' & '.join('\\textbf{%s}' % tex(h) for h in heads) + '\\\\',
               '\\midrule']
        prev = None
        for r in rows:
            groups = ([''] * (g - (len(r) - 1)) + r[:-1])[:g]
            entry_text = r[-1] if r else ''
            cells = []
            for gi, txt in enumerate(groups):
                txt = txt.strip()
                blank = prev is not None and gi < len(prev) and prev[gi] == txt
                cells.append('' if blank else tex(txt))
            prev = [t.strip() for t in groups]
            cells.append(tex(entry_text))
            out.append(' & '.join(cells) + ' \\\\')
        out += ['\\bottomrule', '\\end{tabular}\\par\\vspace{1.8mm}']
        for l in out:
            self.emit(l)


    def block(self, title):
        self.flush_ann(); self.flush_vocab()
        self.ann = bool(re.search(r'范文|点评', title))
        self.vocab = bool(re.search(r'词汇|难词', title))
        # 通栏斜线标题：答案详解 / 听力原文 / 全文翻译 这类分节标题
        if re.search(r'答案详解|听力原文|全文翻译|选项归类', title):
            self.emit('\\asechead{%s}' % tex(title))
            return
        self.badge += 1
        self.emit('\\ablock{%d}{%s}' % (self.badge, tex(title)))

    # ---------------------------------------------------------- 主流程
    def run(self, blocks):
        blocks = [b for b in blocks
                  if b.get('type') not in ('footer', 'page_number', 'image')
                  and (b.get('text') or b.get('table_body') or '').strip()]
        for idx, b in enumerate(blocks):
            if b.get('type') == 'table':
                html = b.get('table_body') or ''
                trows = parse_html_table(html)
                kind, data = classify_table(trows)
                if kind == 'question':
                    self.flush_q(); self.flush_ann(); self.flush_vocab()
                    num, en, zh, opts = data
                    self.qbuf = [num, en, zh, opts, None]
                    continue
                if kind == 'opttable':
                    self.flush_q(); self.flush_ann(); self.flush_vocab()
                    self.emit_opttable(data)
                    continue
                for cells in trows:                      # 其余表格：拍平成段落
                    cells = [c for c in cells if c]
                    if cells:
                        self.emit('\\zhpara{%s}' % tex('\u3000'.join(cells)))
                continue
            s = (b.get('text') or '').strip()
            # 水印/广告短行（刺猬云印等）
            if re.fullmatch(r'[一-鿿]{1,6}(云印|云打印)|云印|刺猬', s):
                continue
            # 孤立装饰符/图形字符（OCR 常把 •、● 等单列成块）
            if (len(s) <= 2 and all(c in '•·-*．.、 ' for c in s)) \
                    or (len(s) <= 3 and not CJK.search(s)
                        and not re.search(r'[A-Za-z0-9]', s)):
                continue
            # 纯数字垃圾：无字母无汉字、数字 token ≥6（MinerU 常把刻度/装饰识别成数字串）
            if (not CJK.search(s) and not re.search(r'[A-Za-z]', s)
                    and len(re.findall(r'\d+', s)) >= 6):
                continue
            lvl = b.get('text_level')

            # 大标题
            if lvl == 1 and '解析' in s:
                self.flush_vocab()
                md = re.search(r'(\d{4})\s*年\s*(\d{1,2})\s*月', s)
                if md:
                    self.date = (int(md.group(1)), int(md.group(2)))
                m = re.search(r'(.*?)解析', s)
                head = s[:m.end()] if m else s
                tag = ''
                mt = re.search(r'[\[【](.+?)[\]】]', s)
                if mt:
                    tag = mt.group(1)
                    head = s[:mt.start()].strip()
                self.flush_vocab(); self.emit('\\analysistitle{%s}{%s}' % (tex(head), tex(tag)))
                continue

            # Part
            m = PART.match(s)
            if m:
                self.flush_q(); self.flush_ann()
                self.flush_vocab(); self.emit('\\apart{%s}{%s}' % (m.group(1), tex(m.group(2))))
                self.badge = 0
                continue

            # Section
            if lvl == 2 and s in ('Section A', 'Section B', 'Section C', 'Section'):
                self.flush_q(); self.flush_ann(); self.flush_vocab()
                self.vocab = False
                self.flush_vocab(); self.emit('\\asection{%s}' % (s.split()[-1] if s != 'Section' else 'C'))
                continue

            # 听力篇章/文章标题
            if re.match(r'^(Conversation|Passage|Recording)\s+\w+$', s):
                self.flush_q(); self.flush_ann(); self.flush_vocab()
                self.vocab = False
                self.flush_vocab(); self.emit('\\aconv{%s}' % tex(s))
                self.badge = 0
                continue

            # 选词填空答案行：26. A) alleviate (vt. 减轻)
            m = re.match(r'^(\d{1,2})\.\s*(?:答案为\s*)?([A-O])[)）]\s*([^(（]+)[（(](.+?)[)）]\s*$', s)
            if m:
                self.flush_q()
                self.emit('\\aword{%s}{%s}{%s}{%s}' % (m.group(1), m.group(2),
                                                     tex(m.group(3).strip()),
                                                     tex(m.group(4).strip())))
                continue

            # 匹配题题干译文
            m = re.match(r'^(\d{1,2})\.\s*题干译文\s*(.*)$', s, re.S)
            if m:
                self.flush_q()
                self.emit('\\aqtrans{%s}{%s}' % (m.group(1), tex(m.group(2).strip())))
                continue

            # 解析正文：常以“解析”开头（OCR 把竖排标签识别成文字）
            if re.match(r'^解\s*析\s*', s):
                self.flush_vocab()
                body = re.sub(r'^解\s*析\s*', '', s)
                if self.qbuf:                       # 先从解析正文反推正确选项，再落盘
                    for pat in (r'([A-D])\s*项', r'选项\s*([A-D])',
                                r'答案\s*[为是]?\s*([A-D])'):
                        mm = re.search(pat, body)
                        if mm:
                            self.qbuf[4] = mm.group(1)
                            break
                self.flush_q()
                self.emit('\\aparse{%s}' % tex(body))
                continue

            # 语法判断 / 语义判断 / 定位 / 干扰项分析
            m = re.match(r'^(语法判断|语义判断|定位|定位解析|干扰项分析|干扰项注释|答案)[\s:：]+(.*)$', s, re.S)
            if m and len(m.group(1)) <= 6:
                self.emit('\\apoint{%s}{%s}' % (m.group(1), tex(m.group(2).strip())))
                continue

            # 听力原文对白
            m = re.match(r'^([MW]):\s*(.*)$', s, re.S)
            if m:
                self.emit('\\alisten{%s}{%s}' % (m.group(1), tex(m.group(2))))
                continue

            # 词汇行：仅在「××词汇 / 重难点单词及短语 / 难词译注」区块内
            if self.vocab:
                rows = vocab_rows(s)
                if rows:
                    self.vocab_rows += rows
                    continue
                self.flush_vocab()

            # 题目块（可能一整块含题干+选项）
            st = split_stem(s)
            if st and (lvl is None) and self._looks_question(s, st):
                self.flush_q(); self.flush_vocab()
                opts, rest = self._opts(s)
                st2 = split_stem(rest) or st
                self.qbuf = [st2[0], st2[1], st2[2], opts, None]
                continue

            # 只有选项、没有题干的块：并到上一题
            if self.qbuf and re.match(r'^\s*[A-D][)）]', s):
                extra, _ = self._opts(s)
                if len(extra) >= 2:
                    self.qbuf[3] = (self.qbuf[3] or []) + extra
                    continue

            # 反推正确选项：...可知，B项与对话内容相符 / 选项 C 正确
            if self.qbuf:
                for pat in (r'([A-D])\s*项', r'选项\s*([A-D])',
                            r'答案\s*[为是]?\s*([A-D])'):
                    mm = re.search(pat, s)
                    if mm:
                        self.qbuf[4] = mm.group(1)
                        break

            # 已知小节标题（OCR 常丢 text_level）
            bare = clean_title(s)
            if bare in HEADS:
                self.flush_q(); self.flush_ann()
                self.block(bare)
                continue

            # 短标题（非题号）
            if lvl == 2 and len(s) <= 20 and not re.match(r'^\d', s):
                self.flush_q()
                self.block(clean_title(s))
                continue


            # 词库框：A) appeal B) extravagantly … 或 名词：A) … 副词：B) …
            wb = parse_wordbank(s)
            if wb:
                self.wb_rows += wb
                continue

            # 普通段落（先清空词条缓冲，保证表格出现在词汇段末尾）
            self.flush_vocab()
            if CJK.search(s):
                self.emit('\\zhpara{%s}' % tex(s))
            else:
                self.emit('\\enpara{%s}' % tex(s))
        self.flush_q()
        self.flush_ann()
        self.flush_vocab()
        return self.out

    # ---------------------------------------------------------- 判定/解析
    def _looks_question(self, s, st):
        if re.search(r'\b[A-D]\)', s):
            return True
        return bool(st[2])

    def _opts(self, s):
        """返回 ([(letter,text)...], 剩余题干文本)。"""
        opts = []
        for line in s.split('\n'):
            for m in OPT.finditer(line):
                t = m.group(2).strip()
                if t:
                    opts.append((m.group(1), t))
        stem_part = s
        if opts:
            first = OPT.search(s)
            if first:
                stem_part = s[:first.start(1)].strip()
        return opts, stem_part


POS = r'(?:n|v|vt|vi|adj|adv|prep|phr|conj|pron|a)'
MEAN = r'[\u4e00-\u9fff（(][\u4e00-\u9fff（()），,、。.；;：:…\u201c\u201d\u2018\u2019\u3000 0-9\s]*'
PAIR = re.compile(
    r'^([A-Za-z\u00C0-\u024F][A-Za-z0-9\u00C0-\u024F\u002D\u2019 ]*?)'          # 单词（可含空格短语、变音符）
    r'(?:\s*\[([^\]]+)\])?'                     # 音标
    r'(?:\s*((' + POS + r')\.))?'                  # 词性
    r'\s*(' + MEAN + r')')                        # 中文释义（不含拉丁字母）
SEG = re.compile(
    r'^(?:\s*[-–—]?)\s*((' + POS + r')\.)\s*(' + MEAN + r')')


def vocab_rows(line):
    """把词汇行拆成若干 (单词, 音标, 词性, 释义)；解析失败返回 []。"""
    t = re.sub(r'^(?:[•·*]|\\?-|[-–—])\s*', '', line).strip()
    if not t or len(t) > 300:
        return []
    if CJK.match(t):                          # 中文在前：「传统美德 traditional virtue」
        last = max((m.start() for m in re.finditer(r'[\u4e00-\u9fff]', t)), default=None)
        if last is None:
            return []
        tail = t[last + 1:].strip(' .；;')
        if not tail or not re.search(r'[A-Za-z]', tail) or CJK.search(tail) or len(tail) > 80:
            return []
        return [(tail, '', '', t[:last + 1].strip())]

    rows = []
    while t:
        m = PAIR.match(t)
        if not m:
            break
        w = m.group(1).strip(' ')
        ipa = (m.group(2) or '').strip()
        pos, mean = (m.group(3) or '').strip(), m.group(5).strip()
        if not w or re.match(r'^\d+$', w) or len(w) > 60:
            break
        rest = t[m.end():]
        while True:                              # 同一词的多个词性：spice n. … vt. …
            ms = SEG.match(rest)
            if not ms:
                break
            pos += (' / ' + ms.group(1)) if pos else ms.group(1)
            mean += '；' + ms.group(3).strip()
            rest = rest[ms.end():]
        rows.append((w, ipa, pos, mean))
        t = rest.strip()
        t = re.sub(r'^[-–—]\s*', '', t)
    return rows


# ---------------- HTML 表格解析与分类 ----------------
def parse_html_table(html):
    """解析 MinerU 表格 HTML：rowspan/colspan 物化成等宽行；<img>/广告列丢弃。"""
    rows, pending, width = [], {}, 0
    for tr in re.findall(r'<tr>(.*?)</tr>', html, re.S):
        cells = re.findall(r'<td([^>]*)>(.*?)</td>', tr, re.S)
        row_map, col = {}, 0

        def take(c):
            nonlocal col
            while c in pending:
                row_map[c] = pending[c][1]
                pending[c][0] -= 1
                if pending[c][0] <= 0:
                    del pending[c]
                c += 1
            return c

        for attrs, content in cells:
            cs = int((re.search(r'colspan="(\d+)"', attrs) or type('X', (), {'group': lambda s, k: '1'})()).group(1) or 1)
            rs = int((re.search(r'rowspan="(\d+)"', attrs) or type('X', (), {'group': lambda s, k: '1'})()).group(1) or 1)
            plain = re.sub(r'<[^>]+>', ' ', content)
            col = take(col)
            if '<img' in content or re.search(r'打印|包邮|首单|免费|超高质量|水印|扫码|云印', plain):
                col += cs
                continue
            txt = re.sub(r'\s+', ' ', plain).strip()
            if rs > 1:
                for k in range(cs):
                    pending[col + k] = [rs - 1, txt if k == 0 else '']
            row_map[col] = txt
            col += cs
        col = take(col)
        if not row_map:
            continue
        width = max(width, max(row_map) + 1)
        rows.append([row_map.get(c, '') for c in range(width)])
    for r in rows:
        r += [''] * (width - len(r))
    return rows



def classify_table(rows):
    """表格分类：question=逐题题干+选项表；opttable=选项归类表；其他=plain。"""
    if not rows:
        return 'plain', None
    # 逐题表：首行是 "N. 题干"（colspan 物化后可能带空尾列），其余行是 A)–D) 选项
    if re.match(r'^\s*\d{1,2}\.\s*', rows[0][0]):
        opts = []
        for r in rows[1:]:
            for c in r:
                mo = re.match(r'^([A-D])[)）]\s*(.+)$', c)
                if mo:
                    opts.append((mo.group(1), mo.group(2).strip()))
        if opts:
            st = split_stem(rows[0][0])
            if st:
                return 'question', (st[0], st[1], st[2], opts)
    # 选项归类：≥3 个 "X) 英文词…" 形态的格（段落表 A) 中文长句不算）
    opt_cells = [c for c in (c for r in rows for c in r)
                 if re.match(r'^[A-O][)）]\s*[A-Za-z\u00C0-\u024F]', c)]
    if len(opt_cells) >= 3:
        return 'opttable', rows
    return 'plain', None


WORDCAT = r'(?:名词|动词|形容词|副词|代词|介词|连词|数词|其他)'


def parse_wordbank(s):
    """词库框：≥3 个 "X) 拉丁词 [词性/释义]" 且字母基本不重复；返回 [(词类或'', 条目)]。"""
    t = s.strip()
    if not t or len(t) > 800 or '。' in t:
        return []
    segs = re.split(r'((?:' + WORDCAT + r')\s*[:：])', t)
    def entries_of(body):
        out = []
        for pt in re.split(r'(?=[A-O][)）])', body):
            m = re.match(r'^([A-O])[)）]\s*(.+)$', pt.strip())
            if not m:
                continue
            e = m.group(2).strip(' ；;，,、')
            if not re.match(r'^[A-Za-z\u00C0-\u024F]', e) or '。' in e or len(e) > 60:
                continue
            out.append((m.group(1), e))
        return out
    rows = []
    if len(segs) >= 3:                                   # 有词类头：名词：A) …；动词：B) …
        for k in range(1, len(segs) - 1, 2):
            cat = segs[k].strip(' ：:、')
            for letter, e in entries_of(segs[k + 1]):
                rows.append((cat, letter + ') ' + e))
    else:
        for letter, e in entries_of(t):
            rows.append(('', letter + ') ' + e))
    letters = [r[1][:1] for r in rows]
    if len(rows) < 3 or len(set(letters)) < min(3, len(rows)):
        return []
    return rows


SUP = re.compile(r'\$?\^\{?(\d{1,2})\}?\$?')

def tex(s):
    """轻量转义：& % # $ ^ ~ 和引号；^n 转成 \\mk{n}。"""
    s = s.replace('\\', '')
    s = SUP.sub(lambda m: '\x01%s\x01' % m.group(1), s)      # 先占位，避免大括号被转义
    for a, b in (('&', '\\&'), ('%', '\\%'), ('#', '\\#'), ('_', '\\_'),
                 ('{', '\\{'), ('}', '\\}'), ('$', '\\$'),
                 ('^', '\\^{}'), ('~', '\\textasciitilde{}')):
        s = s.replace(a, b)
    out, open_q = [], False
    for ch in s:
        if ch in '“"':
            out.append('``' if not open_q else "''")
            open_q = not open_q
        elif ch == '”':
            out.append("''")
            open_q = False
        elif ch == '‘':
            out.append('`')
        elif ch == '’':
            out.append("'")
        else:
            out.append(ch)
    res = ''.join(out)
    return re.sub('\x01(\\d+)\x01', lambda m: '\\mk{%s}' % m.group(1), res)


def main(js, out_path, year=None, month=None):
    blocks = json.load(open(js, encoding='utf-8'))
    a = Ana()
    if year and month:                       # 由调用方（目录名 CET6-YYMM）确定，优先级高于标题探测
        a.date = (int(year), int(month))
    lines = a.run(blocks)
    head = ('%% !TEX program = xelatex\n'
            '%% 由 %s 自动转排（cet6analysis 模板）\n'
            '\\documentclass{cet6analysis}\n'
            '\\analysisdate{%d}{%d}\n\\begin{document}\n\n'
            % (js.replace('\\', '/').split('/')[-1], a.date[0], a.date[1]))
    io.open(out_path, 'w', encoding='utf-8', newline='\n').write(
        head + '\n'.join(lines) + '\n\n\\end{document}\n')
    print('wrote', out_path, len(lines), 'lines')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
