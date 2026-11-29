# MinerU 输出的坑与既有处理

`scripts/json2tex.py` 已内置下列规则；遇到新卷报错或结构异常时，先对照这里。

## 输入形态

`client.extract(pdf, model='vlm', ocr=True, table=True)` 返回的 `content_list`：
每块含 `type`（text / table / image / footer / page_number / header）、`text`、
`text_level`（1=标题、2=各级小标题、None=正文）、`bbox`、`page_idx`。
**只吃 content_list，不吃 md**：md 会把一题的四个选项合并成一行，分行信息丢失。

## 六类问题

| # | 现象 | 处理规则 |
|---|---|---|
| 1 | 图片版 PDF（如 2024.12）没有 `text_level`，Part/Section/Questions 变成普通段落 | 按文本正则提升：`^Part [IVX]`、`^Section [A-C]$`、`^Questions \d+ to \d+`、`^Passage (One\|Two)$` |
| 2 | Part 的名称/时长单独成块，甚至整块丢失（2506 第二套丢了 Listening Comprehension） | 向后看 1–3 块拼名称与时长；仍为空则用 `PART_DEFAULT` 按六级体例兜底 |
| 3 | Part III 的 `Section A` 标题常丢 | Directions 里含 `ten blanks` 且当前 section≠A 时自动补 `\cetsection{A}` |
| 4 | 同一题被拆成多块；或上一题末项被重复成独立块 | 题目先"暂存"（pending），后续独立 A)–D) 块并进来；同字母去重；块内出现 `12. ` 开头的行则拆块 |
| 5 | 选词填空空格被识别成 `\_27\_`、裸数字 27、甚至图片 | 先统一成哨兵，再按出现顺序全局编号 26–35；数量≠10 时告警 |
| 6 | 整块被识别成 image（2506 第二套第 1 题） | 该区域若源 PDF 有文字层，用 `pdftotext` 补成 text 块写回 JSON，块里加 `_note` 便于追溯 |

## 结构判定用的常量（六级固定体例）

- 36–45 一定是 Section B 匹配题句 → `\cethang`，绝不当成选择题
- 46–55 是 Section C 阅读题；1–25 是听力
- 第 3 套常整套缺听力（卷内注明"听力与前两套相同"），这类卷只有 10 题 → `qa.py` 会按此放宽缺题检查
- 一个 `\begin{options}` 里必须 4 个 `\task`，否则 `qa.py` 报"选项数 n"
- 双列判定：多行块看"每行选项数≥2"；单行合并块看最长选项字数（>42 字符判单列，否则双列）

## 全角括号（真题与解析都适用）

选项字母的右括号有半/全角两种（`A)` / `A）`，docx 与 OCR 都会出现）。所有解析选项字母的
正则一律写 `[)）]`：选项拆分 OPT、选词填空 `\aword`、逐题表分类、词库框、正确项反推。
只匹配半角会在 2412 等卷上整块失配。

## 校验口径

- `qa.py`：题数/每题 4 选项/词库 8 行/填空 10 个
- `check_text.py <docx> <pdf>`：docx 与成品 PDF 的词频比对（docx 路径用）
- `check_ocr.py <json> <pdf>`：MinerU 与成品 PDF 的词频比对（OCR 路径用）
- **判读**：成对出现"缺失 of / 多余 ofschool"＝行尾连字符被 pdftotext 吞掉，不是丢字；
  只有单向缺失才需要查
