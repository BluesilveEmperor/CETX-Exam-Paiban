---
name: cetx-exam-paiban
description: 把 CET4/CET6 大学英语四六级真题与答案解析册（docx 或 PDF+MinerU OCR）排成与官方一致的 LaTeX，产出 CET6-YYMM第X套(.tex/.pdf) 与 CET6-YYMM第X套解析(.tex/.pdf) 并写回源文件所在目录。当用户要求"排版四六级真题/解析册/答案详解，把真题或解析做成 LaTeX，批量排版 CET 试卷/解析，更新某套的排版"，或提到 cet6exam、cet6analysis 模板、MinerU 真题 OCR、cetx-exam-paiban 时使用。
agent_created: true
---

# CETX-Exam-Paiban（四六级真题 LaTeX 排版）

## 用途

把大学英语四/六级真题排成统一体例的 LaTeX 试卷：11pt Times+宋体、A4 上下 1cm 左右 2cm、
双列选项对齐 8.75cm、页脚 `<YYMM>英语六级真题 第n页 共N页`。版式全部封装在
`assets/cet6exam.cls` + `assets/cet6exam.sty` 里，正文只用语义命令，不写裸格式。

两种输入通道，脚本已就绪：

- **docx**（"可复制可检索"的转排版）→ `scripts/gen_tex.py` 直接解析 WordprocessingML，保真度最高
- **PDF**（官方原版/扫描版）→ `scripts/ocr.py` 调 MinerU 云 API 得 `content_list.json` →
  `scripts/json2tex.py` 按结构规则转换

## 快速开始

```bash
# 1) 批量：扫描 D:\Pictures 下所有 CET4-*/CET6-* 目录，逐套排版并写回同目录
python scripts/publish.py
python scripts/publish.py 2506 2512              # 只处理指定期号
python scripts/publish.py --root "E:/papers"     # 换根目录

# 2) 只处理单个目录（docx 通道）
python scripts/compose.py --batch "D:/Pictures/CET6-2406" CET6

# 3) 单个文件（手工调试用）
python scripts/ocr.py "…/2025.06六级真题第1套.pdf"
python scripts/compose.py --ocr <content_list.json> "CET6-2506第一套" 2025 6
python scripts/compose.py "…/xxx.docx" "CET6-2506第一套"

# 4) 只编译/复检（改完 .tex，或想体检已有成品）
python scripts/build.py                        # 默认--all：重编译 CETX_ROOT 下全部成品
python scripts/build.py "D:/Pictures/CET6-2606/CET6-2606第三套.tex"
python scripts/build.py --times 3 --no-bar     # 连编次数 / 关进度条
python scripts/build.py <a.tex> --keep-build   # 保留 _build/ 与 .log 排查

# 5) 结构自检
python scripts/qa.py                             # 题数/每题4选项/词库5行/填空10个
python scripts/check_ocr.py <content_list.json> <成品.pdf>
python scripts/check_text.py <源.docx> <成品.pdf>
```

环境变量：`CETX_ROOT`（默认 `D:\Pictures`，publish/qa 扫描的根目录）、
`CETX_OCR_DIR`（默认 `<cwd>/ocr`，MinerU 结果缓存目录，复用可免二次 OCR）。

## 命名与落位（用户明确要求，不要改）

```
<产出目录 = 源 PDF 所在目录>/
    CET6-2406第一套.tex / .pdf
    CET6-2406第二套.tex / .pdf
    ...
```

- 前缀 `CET4-` / `CET6-` 表示四级/六级；随后是**年份后两位 + 两位月份**，然后 `第X套`，
  **X 用中文数字**（一/二/三），年月之间不加点
- 成品必须写回源文件所在目录，不得另建输出目录；`cet6exam.cls/.sty` 一并复制过去，
  保证该目录可独立 `xelatex` 编译
- **每个试卷目录再放一份 `build.py`**（母本副本 = `assets/build.py`）：`cd` 进去 `python build.py`
  即可重编该目录全部 .tex，中间产物进 `_build/`，不污染目录。新增期目录时先把这份复制过去
- 编译两遍（页脚"共 N 页"依赖 lastpage），编译完清理 `.aux/.log/.out`

## 工作流

1. **确认输入通道**：目录里有 `*.docx` 走 docx；只有 PDF 走 MinerU（缓存缺了会自动 OCR，
   需要 `MINERU_OFFICIAL_API_TOKEN`；`MINERU_TOKEN` 常 401）
2. **跑 publish.py**，逐套生成 `.tex` 并编译
3. **跑 qa.py**，逐套核对：题数（整套 35 / 缺听力那套 10）、每题 4 个 `\task`、
   词库 5 行（新版 3 列网格）、填空 10 个 `___nn___`、无重号
4. **抽查版式**：首页看标题/Part 三栏排布/选项列对齐；词库页看表格外框；末页看中文翻译段
5. **报缺**：MinerU 偶发整块丢失或识别成图片，按 `references/mineru-quirks.md` 的第 2/6 条补；
   补完重跑该套

## 解析册排版（cet6analysis，答案详解）

真题之外，本技能也排「答案解析册」：模板 `assets/cet6analysis.cls`，
转换 `scripts/json2ana.py`（MinerU content_list → 模板正文），批量入口 `scripts/build_ans.py`。

```bash
python scripts/build_ans.py                 # 扫 CETX_ROOT 下全部「解析」PDF：OCR→转换→编译
python scripts/build_ans.py 2506            # 只某期
python scripts/build_ans.py --no-ocr        # 复用 ocr/ 缓存
```

- 产物写回源目录：`CET6-YYMM第X套解析.tex/.pdf`，`cet6analysis.cls` 一并复制
- 版式：左右边距 26mm（版心 158mm）、正文栏 116.4 + 竖线 + 批注栏 33.8、正文 10pt/13.8pt、
  大标题 17pt 黑体加粗 + 方框套号、通栏斜线分节标题 `\asechead`、页脚与试卷同款
  （9pt 居中 `YYMM英语六级解析 第n页 共N页`，日期由目录名 CET6-YYMM 传入，标题探测只兜底）
- 词汇 → `wordtable` 三线表；词库框（选项盒 A)–O)）→ 分组表/3 列网格；
  逐题 HTML 表格 → `\aqitem`+`\aopt`（正确项由解析文本反推加框）；选项归类 rowspan 组表 → 组表

## 关键约束（踩过的坑，别重犯）

- 选项一律用 `tasks` + 字母写在正文里；不要用 tasks 的自动 label（它按行填充会得 A|B / C|D，
  真题是 A|C、B|D）。`column-sep` 保持 −0.28cm，第二列才会落在 8.75cm
- `\cetpart{II}{名称}{30 minutes}` 三参数，名称版心居中、时长右对齐；不要再加"间距"参数
- 页脚年月用 `\cetexamdate{2024}{6}` 生成，内部必须用 `\divide`（`\numexpr` 除法会四舍五入）
- 一个 `\begin{options}` 恰好 4 个 `\task`；36–45 是匹配题句用 `\cethang`，不是选项
- 生成/改写 `.tex` 时不要动 `assets/` 里的模板：版式改动只改 `.sty`，然后整套重排
- 改 `cet6exam.sty/.cls` 后必须复制到**每个试卷目录**再重编——目录里各有一份副本，忘拷就会用旧版式
- 选项字母的右括号有半/全角两种（`A)` / `A）`），所有解析选项的正则一律写 `[)）]`
- 词库从 2 列列序改 3 列行序时，尾空对行（`\wbrow{H}{x}{}{}`）会让定长参数正则整行失配、
  整词丢失——用「整行抓全部 `{...}` 组再两两配对」的写法，丢了词从原 PDF `pdftotext` 回捞
- build.py 清理 `_build/`（>50 文件）会触发宿主 safe-delete 钩子被拦，属正常，重跑即可

## 资源

- `assets/cet6exam.cls`、`assets/cet6exam.sty` — 模板本体（版式唯一来源）
- `assets/build.py` — 可整份复制到任一试卷目录的独立编译脚本（母本副本，不依赖本技能其余文件）
- `scripts/gen_tex.py` — docx → 正文片段；`scripts/json2tex.py` — MinerU JSON → 正文片段
- `scripts/compose.py` — 拼装完整 .tex（PREAMBLE + 正文 + 页脚年月），写完交给 build.py
- `scripts/build.py` — **编译与体检**（移植自「试题加题库」母本）：自动探测 xelatex
  （PATH→各盘 TeX Live→MiKTeX→unix），中间产物统一写入 `_build/` 不污染源目录，
  连编 N 次后把 PDF 回拷，体检 `!` 错误 / `Overfull \hbox` / 页数，成功才清 `_build`，
  rich/tqdm 彩色进度条（无库自动降级），退出码 0/1
- `scripts/publish.py` — 批量入口（扫描目录 → compose → build）
- `scripts/ocr.py` — MinerU 云 OCR；`scripts/qa.py`、`check_ocr.py`、`check_text.py` — 结构自检
- `references/layout-metrics.md` — 全部度量值、命令表、三处非显然实现（含 tasks 负列距推导）
- `references/mineru-quirks.md` — MinerU 六类结构问题与既定规则、校验口径
