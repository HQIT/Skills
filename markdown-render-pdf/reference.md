# Markdown 渲染 PDF — 实现约束

引擎：`scripts/render_hqit_pdf.py`。依赖：`markdown`、`reportlab`；字体用系统 TTF，不引入 WeasyPrint。

## 双字体

Droid Sans Fallback（`CN`）有中文、**没有** ASCII。Liberation Sans（`Latin` / `LatinBold`）补英文、数字、`©`、`•`。

- 正文 Paragraph：`wrap_latin()` 把非 CJK 片段包进 `<font name="Latin">`
- 页眉页脚 canvas：`draw_mixed()` 按 run 切换字体

单用 Droid 会出现 HQIT、V1.4、日期方框。

## 列表

不要 `ListFlowable` + `bulletFontName=Latin`（仍按 ZapfDingbats 码点取字形，圆点变方框）。

无序：段落前缀 `• ` 走 Latin。有序：`1. ` `2. ` 同样走 Latin。

## 标题

HTML 解析必须覆盖 **h1–h5**。`#### 农产品` 这类场景卡标题是 h4；只处理到 h3 会丢标题。

## 表格

每张表 `colWidths` 之和必须等于版心宽度。按单元格内容算权重再 clamp，**禁止**五列写成 `0.14 * 5`（只有 70% 宽）。

## 默认文案

页脚中间均为「内部评审文件」。未传 `company` / `copyright` / `logo` 时用主题默认。

| 项 | hqit | ecnu |
|---|---|---|
| 主色（标题、表头、页眉线） | `#1e3a5f` | `#B70031`（校徽红） |
| 强调线 | `#b91c1c` | `#8B0024` |
| company | HQIT | 华东师范大学 |
| logo | `assets/logo.png` | `assets/ecnu_logo.png` |
| copyright | © 2026 HQIT 保留所有权利 | © 2026 华东师范大学 保留所有权利 |
| 页眉 logo 边长 | 16pt | 20pt（圆形校徽） |

CLI：`--theme hqit` 或 `--theme ecnu`。MCP：`render_hqit_pdf` / `render_ecnu_pdf`。

## 正文品牌槽位

`brand_body` 默认开启，hqit / ecnu 同一套规则（仅渲染，不写回源文件）：

- 封面元数据表若缺「编制单位」「版权声明」行，按当前主题补上；已有则改写
- 若无「版权声明」章节，在文末补上；已有则改写成当前主题文案

其它正文中的单位名不替换。`--no-brand-body` / `brand_body=false` 可关闭。
