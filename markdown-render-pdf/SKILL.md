---
name: markdown-render-pdf
description: >-
  将中英文 Markdown 渲染为带页眉、页脚与版权的 A4 PDF（HQIT 海军蓝或华师大红）。
  Use when the user asks to markdown渲染pdf、转 PDF、渲染 PDF、Markdown 转 PDF、
  HQIT 文档、ECNU、华东师范大学、华师大、红色主题、页眉页脚、版权声明、中英混排,
  or when Latin letters show as 方框/缺字 in a PDF.
---

# Markdown 渲染 PDF

两套模板，版式相同（A4、双字体、全宽表、h1–h5）：

| 主题 | MCP | CLI | 页眉 |
|---|---|---|---|
| HQIT 海军蓝 | `render_hqit_pdf` | `--theme hqit` | logo + HQIT |
| 华师大红 | `render_ecnu_pdf` | `--theme ecnu` | 校徽 + 华东师范大学 |

页脚：版权 | 内部评审文件 | 第 x/y 页。

主题会同时改 **页眉页脚** 和正文品牌槽位（封面表「编制单位 / 版权声明」、文末「版权声明」），**hqit / ecnu 相同**：已有则改写成当前主题，缺失则按主题补上。不改磁盘上的 `.md`。其它单位名保持原文。若只要换页眉页脚，传 `brand_body=false` 或 CLI `--no-brand-body`。

本 skill 目录即引擎根目录。MCP 不可用时，用本目录下的 `scripts/render_hqit_pdf.py`。

## Workflow

1. **优先调用 MCP**
   - `render_hqit_pdf`：默认 HQIT 蓝；也可传 `theme=ecnu`
   - `render_ecnu_pdf`：固定华师大红
   - `inspect_hqit_pdf`：抽查页数、字体、首页/末页文本
2. MCP 不可用时（把 `SKILL_ROOT` 换成本 skill 的绝对路径）：

```bash
python3 SKILL_ROOT/scripts/render_hqit_pdf.py \
  --theme hqit \
  --markdown /abs/path/to/doc.md \
  --title "文档标题" \
  --version "V1.0"

python3 SKILL_ROOT/scripts/render_hqit_pdf.py \
  --theme ecnu \
  --markdown /abs/path/to/doc.md \
  --title "文档标题" \
  --version "V1.0"
```

3. **不要**用 WeasyPrint、Firefox `--print-to-pdf`、或只嵌一套 CJK 字体硬渲。
4. 出稿后抽查：页眉公司名、页脚版权、封面编制单位、文末版权声明、列表圆点 `•`、`####` 小节标题。正文品牌槽位须与主题一致（hqit 为 HQIT，ecnu 为华东师范大学）。
5. 相对图片按 `.md` 所在目录解析。

实现约束见 [reference.md](reference.md)。
