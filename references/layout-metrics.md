# cet6exam 版式参数与命令表

所有数值来自真题 docx 的 WordprocessingML（1cm = 567 twips），不是估出来的。

## 页面与字号

| 项 | 值 | 来源 |
|---|---|---|
| 纸张 | A4 210×297mm | `pgSz w=11906 h=16838` |
| 页边距 | 上下 1cm、左右 2cm | `pgMar top/bottom=567, left/right=1134` |
| 页脚距 | 页底 0.5cm，9pt 居中 | `footer=283`、footer 样式 `sz=18` |
| 正文 | 11pt Times New Roman + 宋体 | `sz=22` 半磅 |
| 行距 | 15.6pt（= docGrid `linePitch=312`） | `spacing line=288 lineRule=auto` |
| 大标题 | 18pt 粗体居中，段后 15.6pt | `sz=36`, `spacing after=312` |
| Part | 14pt 粗体 | `sz=28` |
| Section / Questions 标题 | 12pt 粗体 | `sz=24` |
| 选项行首行缩进 | 1 字 = 1em | `ind firstLine=220` |
| 文章段首行缩进 | 2 字 | `ind firstLine=440` |
| 匹配题悬挂 | 1.5 字（首行顶格） | `ind left=330 hanging=330` |
| 双列选项制表位 | 8.75cm（= 4962 twips） | `w:tabs pos=4962` |
| 词库表 | 仅外框、左缩进 0.94cm、宽 15.5cm、11.5pt | `tblInd=534`、`sz=23` |

页脚格式：`<年份后两位><两位月份>` + `英语六级真题` + `第 n 页 共 N 页`，其中年份月份由
`\cetexamdate{2024}{6}` 生成（月份 <10 补零），见 `cet6exam.sty`。

## 命令（写正文时用）

```latex
\cettitle{2024年6月英语六级真题第1套}
\cetpart{II}{Listening Comprehension}{30 minutes}   % 名称版心居中，时长右对齐
\cetsection{A}
\cetqshead{Questions 1 to 4 are based on the conversation you have just heard.}
\cetdirections{For this part, ... \kw{Answer Sheet 2} ...}   % 自动加粗体 Directions:
\cetstem{46}{What do we learn from the passage ...?}          % 题干独立成段

% 选项：tasks 宏包，字母写在正文里（保持真题 A|C / B|D 的列优先顺序）
\begin{options}          % 单列：A) B) C) D) 各占一行
  \task A) ...           % 听力题题号与 A) 同行时写 \task \qn{12}A) ...
\end{options}
\begin{options}[2]       % 双列：A)|C) 一行、B)|D) 一行，按阅读顺序书写
  \task \qn{2}A) ...
  \task C) ...
  \task B) ...
  \task D) ...
\end{options}
\cetoption{A) ...}       % 兜底：单个选项单独成段

\cetpassage{正文段}      % 首行缩进 2 字
\cethang{A) ...}         % 顶格起、回行缩进 1.5 字（Section B 段落与 36-45 匹配题句）
\cetpassagehead{为什么图书馆最重要}   \cetpassagelabel{Passage One}
\cettrans{中国盛产竹子……}  \cetplain{顶格段落}  \cetblank{空行}

\begin{wordbank}\wbrow{A}{adore}{I}{illegally} ... \end{wordbank}
```

## 三处非显然实现

1. **双列选项用 tasks，但 `column-sep` 取负值 −0.28cm。**
   tasks 从列起点算，第二列字母要落在 8.75cm，而选项还要再缩进 1em，
   故 `colstart₂ = 8.75cm − 1em = 8.36cm`，`sep = 2×(8.36−8.5) = −0.28cm`。
   字母写在正文里而不是用 tasks 的自动 label：tasks 按行填充，自动 label 会得 A|B / C|D。
2. **`\cetpart` 用三个零宽盒子叠行**：`\makebox[0pt][l]{Part X}` +
   `\makebox[\linewidth][c]{名称}` + `\makebox[0pt][r]{(时长)}`，
   名称中线与版心中线重合（实测偏差 ≤0.01pt）。
3. **`\cetexamdate` 用 `\divide` 而不是 `\numexpr`**：e-TeX 的 `\numexpr` 除法会四舍五入
   （1999/100 = 20），取年份后两位会算成 −1。

## 编译

必须 XeLaTeX（ctex + fontspec + xeCJK），跑两遍（页脚"共 N 页"用 lastpage）。
产物目录里放 `cet6exam.cls` / `cet6exam.sty` 即可独立编译；`build.py` 会自动复制。
