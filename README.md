# CETX-Exam-Paiban

CET4/CET6 大学英语四六级 **真题 + 答案解析册** LaTeX 排版技能（WorkBuddy skill）。

## 功能

- **真题排版**：docx（gen_tex.py）或 PDF+MinerU OCR（ocr.py + json2tex.py）→ `CET6-YYMM第X套.tex/.pdf`，
  版式对齐官方：11pt Times+宋体、A4 页边距、双列选项 8.75cm、页脚 `YYMM英语六级真题 第n页 共N页`
- **解析册排版**：解析 PDF+MinerU OCR → `CET6-YYMM第X套解析.tex/.pdf`，含词汇三线表、
  通栏斜线分节标题、双栏批注、逐题解析（正确项自动加框）、词库框/选项归类表
- **批量入口**：publish.py（真题）/ build_ans.py（解析册），产物写回源文件所在目录
- **结构自检**：qa.py / check_ocr.py / check_text.py

## 目录结构

```
SKILL.md                 技能说明（用法、工作流、关键约束）
assets/cet6exam.cls|sty  真题模板（版式唯一来源）
assets/cet6analysis.cls  解析册模板
assets/templates/        Word 模板：真题「可复制可检索」示例 + 解析册模板（可填写）
assets/build.py          可整份复制到试卷目录的独立编译脚本
scripts/                 生成、转换、OCR、编译、自检、Word 模板生成脚本
references/              版式度量、MinerU 结构坑、解析册规则
```

## 快速开始

```bash
python scripts/publish.py              # 批量排版真题（扫描 D:/Pictures 下 CET4-*/CET6-*）
python scripts/build_ans.py            # 批量排版解析册
python scripts/build.py --times 2      # 重编译/体检
python scripts/qa.py                   # 结构自检
```

环境变量：`CETX_ROOT`（默认 `D:/Pictures`）、`MINERU_OFFICIAL_API_TOKEN`（MinerU 云 OCR）。
依赖：TeX Live（xelatex）+ ctex、Windows 字体（Times New Roman/SimSun/SimHei）。

详细用法与踩坑记录见 `SKILL.md` 与 `references/`。
