# PDF 版式与质检规范

## 1. 页面

- A4 纵向，正文左右边距约 18 mm。
- 正文页眉放置 MAPS Logo、文档名和版本；页脚放置版权、使用范围和页码。
- 封面不强制使用正文页眉页脚，但必须有 Logo、标题、版本、日期、密级和版权声明。
- 主色优先使用深蓝，强调色可取 Logo 红色或青色；正文保持高对比度。

## 2. Logo

- 使用 `assets/maps-logo.png`，保留透明背景。
- 按可见 alpha 边界定位，避免透明留白导致 Logo 过小。
- 仅等比例缩放；禁止拉伸、重绘、改色或增加效果。

## 3. 表格与代码

- 表头深色底、白字；正文行使用轻微斑马纹。
- 重复表头，允许跨页，但避免把单条关键提示拆到两页。
- 字段表推荐四列：字段、类型、必填/必返、说明。
- 接口目录必须包含数据方向和状态。
- JSON 使用等宽字体、深色代码块，并保证语法有效。

## 4. 流程编号居中

圆形内数字的垂直位置应基于字体度量计算：

```python
ascent, descent = pdfmetrics.getAscentDescent(font_name, font_size)
baseline = circle_center_y - (ascent + descent) / 2
canvas.drawCentredString(circle_center_x, baseline, number)
```

不要通过固定减去若干毫米来“看起来居中”；不同字体和字号会产生偏移。

## 5. PDF 生成

- 使用 ReportLab 生成带嵌入中文字体的 PDF。
- 目录使用多次构建并采用稳定 bookmark key；不要用每次构建都会变化的序号或随机 hash。
- 输出元数据至少包含 title、author、subject。
- 用户提供 Logo 或模板时优先使用，不凭空重绘品牌资产。

## 6. 双重质检

### 视觉检查

用 Poppler 渲染全部页面：

```powershell
pdftoppm -png -r 110 input.pdf work/page
```

逐页检查：

- Logo 透明背景、比例与清晰度
- 页眉页脚和页码
- 表格溢出、断页与重复表头
- 中文方框、乱码、裁切和重叠
- 代码块宽度和可读性
- 目录页码
- 异常空白页

### 文本检查

运行 `scripts/audit_document.py`，检查：

- 必需品牌与“数据方向”等关键文本是否存在
- 禁止品牌、域名或临时链接是否残留
- 是否存在文本过少的可疑页面

文本抽取不能替代视觉检查；视觉检查也不能证明敏感词已清除。
