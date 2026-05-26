# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

重庆邮电大学硕士学位论文，LaTeX 项目，接近终版，仅需根据专家意见进行小修改。

## 编译

使用 XeLaTeX + bibtex，完整编译链：

```
xelatex main
bibtex main
xelatex main
xelatex main
```

VS Code 使用 LaTeX Workshop 插件，配置见 `.vscode/settings.json`，默认 recipe 为 `xelatex ➞ bibtex ➞ xelatex ➞ xelatex`。

## 核心架构

- `main.tex` — 主文件，定义文档结构、引入配置、编排各章节的 include 顺序
- `latex_settings/custom-chinese.tex` — 所有格式设置：字体、字号、页边距、页眉页脚、图表公式编号格式、目录格式、代码排版、参考文献引用样式
- `chapters/` — 各章节 tex 文件。正文为 `1.tex` ~ `5.tex`（对应第1~5章），通过 `\include` 引入
  - 其他为中英文摘要、封面、原创性声明、附录、致谢、作者简介等
- `ref.bib` — 全部参考文献，使用 gbt7714 格式（国标）

## 格式约定

- 文档类：`ctexbook`（UTF8, twoside, openany）
- 编译引擎：XeLaTeX（使用 `fontspec` 设置字体）
- 图表公式按章编号：`章节号-序号`（如 `图 1-1`、`表 2-3`、`公式 3-5`）
- 引用：`\cite{}` 或 `\supercite{}`（上标引用）
- 正文五号字（10.5pt），1.5倍行距（20pt）

## 修改论文的要求

- 内容逻辑严谨、前后一致
- 表达清晰、准确、精炼
- 图、表、公式的引用和编号需保持一致
- 参考文献引用需在 `ref.bib` 中有对应条目
- 修改正文后需重新编译验证无编译错误

## 实用脚本

```bash
# 统计正文章节字数（中文字符 + 英文单词 + 标点）
python tools/count_body_words.py

# 检查 ref.bib 中未使用的条目和缺失引用
python tools/check_unused_bib.py
```
