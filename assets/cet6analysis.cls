%% cet6analysis.cls — 六级真题「答案解析」版式（复刻自官方解析 PDF）
%% 编译：xelatex（两遍）
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{cet6analysis}[2026/11/29 CET6 analysis booklet]

\LoadClass[10pt,a4paper]{ctexart}

\RequirePackage{geometry}
\RequirePackage{fontspec}
\RequirePackage{xeCJK}
\RequirePackage{xcolor}
\RequirePackage{tikz}
\RequirePackage{graphicx}
\RequirePackage{array}
\RequirePackage{tabularx}
\RequirePackage{paracol}
\RequirePackage{enumitem}
\RequirePackage{fancyhdr}
\RequirePackage{lastpage}
\RequirePackage{setspace}
\RequirePackage{booktabs}

%% ---------------- 页面：实测左 26mm / 右 22mm / 上 24mm / 下 22mm
\geometry{paperwidth=210mm,paperheight=297mm,
  left=26mm,right=26mm,top=30mm,bottom=25mm,
  headheight=0pt,headsep=0pt,footskip=14mm}

%% ---------------- 字体：正文 Times + 宋体，标题黑体
\setmainfont{Times New Roman}
\setsansfont{Arial}
\setCJKmainfont{SimSun}[BoldFont=SimHei,ItalicFont=KaiTi]
\setCJKsansfont{SimHei}

\linespread{1.15}
\setlength{\parindent}{2em}
\setlength{\parskip}{0pt}
\setlength{\emergencystretch}{1.5em}

%% ---------------- 页脚：与试卷完全同款
% 居中 9pt：「2406英语六级解析  第1页 共21页」
% 2406 = 年份后两位 + 两位月份（月份 <10 补零），由 \analysisdate 生成
\def\ana@footlabel{英语六级解析}
\def\ana@examcode{}
\newcommand\analysisfootlabel[1]{\def\ana@footlabel{#1}}
\newcommand*\ana@two[1]{\ifnum#1<10 0\fi\number#1\relax}
% \analysisdate{2024}{6} -> 2406；注意用 \divide 截断（\numexpr 除法会四舍五入）
\newcommand\analysisdate[2]{%
  \begingroup
    \count@=#1\relax
    \divide\count@ by 100
    \multiply\count@ by -100
    \advance\count@ by #1\relax
    \xdef\ana@examcode{\ana@two{\the\count@}\ana@two{#2}}%
  \endgroup}
% 兼容旧写法（直接给页脚前缀字符串，如 \analysissetdate{2024.6}）
\newcommand\analysissetdate[1]{\def\ana@examcode{#1}}

\fancypagestyle{ana}{%
  \fancyhf{}%
  \renewcommand{\headrulewidth}{0pt}%
  \renewcommand{\footrulewidth}{0pt}%
  \fancyfoot[C]{\fontsize{9pt}{11pt}\selectfont
    \xeCJKsetup{CJKecglue={\hskip 0pt}}%
    \ana@examcode\ana@footlabel\hspace*{0.5em}第\thepage 页\hspace*{0.25em}共\pageref{LastPage}页}}
\pagestyle{ana}

%% ---------------- 大标题：居中粗体 + 套号方框标签
\newcommand\analysistitle[2]{%
  \par\vspace*{-2mm}%
  \noindent\hfill
  {\fontsize{17pt}{20pt}\bfseries\heiti #1}\hspace{2.5mm}%
  \tikz[baseline=-0.55ex]{\node[draw=black,line width=0.5pt,rounded corners=0.6mm,
        inner xsep=1.6mm,inner ysep=0.5mm]{\fontsize{10pt}{12pt}\heiti #2};}%
  \hfill\null\par\vspace{7mm}}

%% ---------------- Part 标题：居中「Part I」+ 方框名称
\newcommand\apart[2]{%
  \par\vspace{3mm}\noindent\hfill
  {\fontsize{12pt}{14.4pt}\bfseries\heiti Part #1}\hspace{2mm}%
  \tikz[baseline=-0.5ex]{\node[draw=black,line width=0.5pt,rounded corners=0.6mm,
        inner xsep=1.4mm,inner ysep=0.35mm]{\fontsize{11pt}{13pt}\bfseries\heiti #2};}%
  \hfill\null\par\vspace{4mm}}

%% ---------------- 区块标题：实心圆数字 + 「·审题·」
\newcommand\ablock[2]{%
  \par\vspace{2.6mm}%
  \noindent
  \tikz[baseline=-0.62ex]{\node[circle,fill=black,inner sep=0pt,
        minimum size=4.2mm]{\color{white}\fontsize{8pt}{8pt}\heiti #1};}%
  \hspace{1.1mm}{\fontsize{11pt}{13pt}\bfseries\heiti ·#2·}%
  \par\vspace{1.6mm}}

%% ---------------- 双栏（正文 + 右侧批注）
% 用法：\begin{anablock} 正文 … \switchcolumn 批注 … \end{anablock}
\newenvironment{anablock}{%
  \par\vspace{1mm}%
  \setlength{\columnsep}{7.8mm}%
  \setlength{\columnseprule}{0.4pt}%
  \columnratio{0.775,0.225}%
  \begin{paracol}{2}%
}{\end{paracol}\par}

%% 批注条目：上标编号 + 正文
\newcommand\anote[2]{%
  \par\noindent
  \raisebox{0.6ex}{\fontsize{7.5pt}{7.5pt}\selectfont #1}\hspace{0.6mm}%
  {\fontsize{8.6pt}{11pt}\selectfont #2}\par\vspace{1.2mm}}

%% 正文里的上标编号（与批注对应）
\newcommand\mk[1]{\textsuperscript{\fontsize{7pt}{7pt}\selectfont #1}}

%% ---------------- 逐题解析
% 题干：英文粗体 + 中文（同一段）
\newcommand\aqitem[3]{%
  \par\vspace{2.2mm}\noindent
  {\bfseries #1.~#2}\quad {\heiti #3}\par\vspace{1.2mm}}

% 两列选项，正确项加细框
\newcommand\aopt[4]{%
  \par\noindent
  \begin{minipage}[t]{0.47\linewidth}\raggedright\aoptcell{#1}\end{minipage}%
  \hfill
  \begin{minipage}[t]{0.47\linewidth}\raggedright\aoptcell{#2}\end{minipage}\par
  \vspace{0.6mm}\noindent
  \begin{minipage}[t]{0.47\linewidth}\raggedright\aoptcell{#3}\end{minipage}%
  \hfill
  \begin{minipage}[t]{0.47\linewidth}\raggedright\aoptcell{#4}\end{minipage}\par
  \vspace{1mm}}
% 选项单元格：回行对齐到字母之后（悬挂缩进 3.6mm）
\newlength\aopthang \setlength\aopthang{3.6mm}
\newcommand\aoptcell[1]{%
  {\setlength{\hangindent}{\aopthang}\setlength{\hangafter}{1}%
   \raggedright #1\par}}
% 正确项加框：用可断行的 parbox 包住，长选项不会顶破右边界
\newcommand\acorrect[1]{%
  {\setlength{\fboxsep}{0.7mm}\setlength{\fboxrule}{0.35pt}%
   \fbox{\parbox[t]{\dimexpr\linewidth-2\fboxsep-2\fboxrule\relax}{%
     \setlength{\hangindent}{\aopthang}\setlength{\hangafter}{1}%
     \raggedright #1}}}}


% 竖排「解析」标签 + 解析正文
\newlength\analyindent \setlength\analyindent{0pt}
\newcommand\aparse[1]{%
  \par\vspace{0.8mm}\noindent
  \begin{minipage}[t]{\linewidth}%
    \hspace*{0pt}%
    \tikz[baseline=-0.5ex]{\node[fill=black,minimum width=3.4mm,minimum height=9mm,
        inner sep=0pt]{\rotatebox{90}{\color{white}\fontsize{6.5pt}{6.5pt}\heiti 解析}};}%
    \hspace{1.2mm}%
    \begin{minipage}[t]{\dimexpr\linewidth-8mm\relax}%
      \setlength{\parindent}{0pt}{\fontsize{9.6pt}{13.6pt}\selectfont #1}%
    \end{minipage}%
  \end{minipage}\par}

% 题与题之间的细横线
\newcommand\asep{\par\vspace{1.6mm}\noindent
  \tikz{\draw[line width=0.3pt] (0,0) -- (\linewidth,0);}\par\vspace{1.4mm}}



%% ---------------- 通栏分隔标题：/////// • 答案详解 • ///////
% 斜线是逐个小盒子 leader 平铺出来的（浅灰 45° 细线），可随行宽自适应
\newcommand\ahatch{%
  \tikz[baseline=-0.55ex]{\draw[line width=0.45pt,black!50]
    (-0.05mm,-0.25mm) -- (0.60mm,1.95mm);}\kern0.58mm}
\newcommand\asechead[1]{%
  \par\vspace{2.4mm}\noindent
  \hbox to \linewidth{%
    \leaders\hbox{\ahatch}\hfill
    \hspace{2.2mm}%
    {\fontsize{11pt}{13pt}\heiti\raisebox{0.18ex}{•}\hspace{1.4mm}#1\hspace{1.4mm}\raisebox{0.18ex}{•}}%
    \hspace{2.2mm}\leaders\hbox{\ahatch}\hfill}%
  \par\vspace{2.2mm}}


%% ---------------- 词汇三线表（booktabs）
% \begin{wordtable} \wrow{单词}{音标}{词性}{释义} ... \end{wordtable}
% 版心 158mm：单词 40 / 音标 30 / 词性 14 / 释义 65.5，列间距 3pt
\newenvironment{wordtable}{%
  \par\vspace{1.2mm}\noindent
  \renewcommand{\arraystretch}{1.25}%
  \setlength{\tabcolsep}{3pt}%
  \begin{tabular}{@{}>{\raggedright\arraybackslash}p{40mm}
                    >{\raggedright\arraybackslash}p{30mm}
                    >{\raggedright\arraybackslash}p{14mm}
                    >{\raggedright\arraybackslash}p{65.5mm}@{}}
  \toprule
  \textbf{单词} & \textbf{音标} & \textbf{词性} & \textbf{释义}\\
  \midrule
}{%
  \bottomrule
  \end{tabular}\par\vspace{1.8mm}}
\newcommand\wrow[4]{#1 & #2 & #3 & #4\\}

%% ---------------- Section / 选词填空 / 判断条目 / 词汇条目
\newcommand\asection[1]{\par\vspace{2.6mm}\noindent
  {\fontsize{12pt}{14.4pt}\bfseries\heiti Section #1}\par\vspace{1.6mm}}

% 26. A) alleviate (vt. 减轻)
\newcommand\aword[4]{%
  \par\vspace{1.8mm}\noindent
  {\bfseries #1.~#2)~#3}\hspace{0.8mm}{\small #4}\par\vspace{0.8mm}}

% 语法判断 / 语义判断 / 定位 …
\newcommand\apoint[2]{%
  \par\noindent\hangindent=5.2em\hangafter=1
  {\heiti #1}\hspace{0.6mm}#2\par\vspace{0.6mm}}

% 「重难点单词及短语」条目
\newcommand\awordline[2]{%
  \par\noindent\hspace*{1em}\textbullet\hspace{0.8mm}#1\hspace{0.8mm}#2\par\vspace{0.3mm}}

% 匹配题：36. 题干译文 ……
\newcommand\aqtrans[2]{%
  \par\vspace{1.4mm}\noindent{\bfseries #1.}\hspace{0.8mm}{\heiti 题干译文}\hspace{0.8mm}#2\par\vspace{0.6mm}}

%% ---------------- 听力原文
\newcommand\aconv[1]{\par\vspace{2.4mm}\noindent{\fontsize{11pt}{13pt}\bfseries\heiti #1}\par\vspace{1.6mm}}
\newcommand\alisten[2]{%
  \par\noindent\hangindent=6mm\hangafter=1
  {\bfseries #1:}\hspace{1mm}{\fontsize{9.5pt}{13pt}\selectfont #2}\par\vspace{0.6mm}}
% 听力原文里标注题号：[5]
\newcommand\qm[1]{\textbf{[#1]}}

%% ---------------- 中文段落（译文/说明）
\newcommand\zhpara[1]{\par\noindent\hspace*{2em}#1\par\vspace{0.8mm}}

%% ---------------- 英文正文段（作文范文等）
\newcommand\enpara[1]{\par\noindent\hspace*{2em}#1\par\vspace{1.2mm}}

