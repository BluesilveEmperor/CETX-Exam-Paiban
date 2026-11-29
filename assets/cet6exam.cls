%% cet6exam.cls -- 大学英语六级（CET-6）真题试卷文档类
%% 用法：\documentclass{cet6exam}
%%       底层基于 article(a4paper,11pt) + ctex(scheme=plain)，
%%       版式参数全部由 cet6exam.sty 提供，本类只做类文件层的装配。
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{cet6exam}[2026/11/29 v1.0 CET-6 examination paper]

%-------------------------------------------------- 选项透传
\DeclareOption*{\PassOptionsToClass{\CurrentOption}{article}}
\ProcessOptions\relax

%-------------------------------------------------- 基类
\LoadClass[a4paper,11pt]{article}

%-------------------------------------------------- 版式（单列，无标题层级）
\RequirePackage{cet6exam}

%-------------------------------------------------- 关闭自动编号，避免与试卷题号冲突
\setcounter{secnumdepth}{-2}
\setcounter{tocdepth}{-2}

%-------------------------------------------------- 浮动体参数（试卷内基本不用浮动）
\renewcommand{\topfraction}{0.9}
\renewcommand{\bottomfraction}{0.9}
\renewcommand{\textfraction}{0.05}

\endinput
