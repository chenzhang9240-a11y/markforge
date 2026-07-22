# 🔨 MarkForge — 文档锻造工坊

> 将各种文件一键转换为 Markdown — PDF/DOCX/PPTX/图片/EPUB 批量转换 + OCR，批量处理，本地运行，文件不上传服务器。

[![Streamlit](https://img.shields.io/badge/Streamlit-1.59.2-FF4B4B)](https://streamlit.io)
[![License](https://img.shields.io/badge/License-MIT-green)](#)

---

## ✨ 功能特性

| 特性 | 说明 |
|------|------|
| **批量转换** | 同时上传多个文件，逐一转换，一键打包下载 ZIP |
| **多格式支持** | PDF · DOCX · PPTX · XLSX · PNG/JPG/… · HTML · EPUB · CSV · TXT · MD |
| **智能 OCR** | PDF 先尝试文本提取，不足 50 字符自动回退到逐页 OCR |
| **图片识别** | EasyOCR 引擎，中/英/日/韩等多语言可选 |
| **图片嵌入** | DOCX/PPTX/EPUB 中的图片自动以 base64 嵌入 Markdown（可关闭） |
| **文档内嵌 OCR** | 对 DOCX/PPTX/EPUB 中的图片进行文字识别，结果追加到图片下方 |
| **暗色主题** | 精心调校的暗色 UI，扫描线动画，文件状态卡片 |
| **本地运行** | 所有处理在本地完成，文件不上传服务器，无需网络 |

---

## 📦 安装

### 前置要求

- Python 3.9+
- pip

### 步骤

```bash
# 1. 克隆仓库
git clone https://github.com/chenzhang9240-a11y/markforge.git
cd markforge

# 2. （推荐）创建虚拟环境
python -m venv venv
source venv/bin/activate    # Linux/Mac
# venv\Scripts\activate     # Windows

# 3. 安装依赖
pip install streamlit markitdown pillow easyocr PyMuPDF numpy
```

> **注意**：`easyocr` 首次运行时会自动下载模型文件（~100MB）到 `~/.EasyOCR/`。
> **可选项**：如需 GPU 加速 OCR，安装 CUDA 版 PyTorch 后再安装 `easyocr`。

---

## 🚀 使用

### 启动

```bash
streamlit run app.py
```

浏览器自动打开 http://localhost:8501，或手动访问。

自定义端口：

```bash
streamlit run app.py --server.port 8502
```

### 操作流程

1. **拖放文件** 到上传区域（或点击选择），支持多选
2. **调整设置**（可选）：
   - OCR 语言：默认 `ch_sim,en`（简体中文 + 英文）
   - 图片嵌入：开启则图片以 base64 嵌入 Markdown
   - 内嵌图片 OCR：对文档中的图片进行文字识别
3. 点击 **⚡ 开始转换**
4. 等待处理完成，查看结果卡片
5. 点击 **📦 下载 .zip** 打包所有 Markdown 文件

### 支持的输入格式

```
📄 PDF · DOCX · PPTX · XLSX
🖼 PNG · JPG · JPEG · BMP · TIFF · WEBP
📝 HTML · EPUB · CSV · TXT · MD
```

---

## ⚙️ 配置

### OCR 语言

侧边栏的「OCR 语言」输入框支持逗号分隔的语种代码：

| 代码 | 语言 |
|------|------|
| `ch_sim` | 简体中文 |
| `ch_tra` | 繁体中文 |
| `en` | 英语 |
| `ja` | 日语 |
| `ko` | 韩语 |

示例：`ch_sim,en,ja`（同时识别中、英、日文）

### 图片选项

- **嵌入文档中的图片**：将图片以 base64 格式嵌入 Markdown（文件体积增大，但图片可直接在 Markdown 中显示）
- **识别文档内嵌图片文字**：对 DOCX/PPTX/EPUB 中的每张图片运行 OCR，识别结果追加在图片下方（独立于嵌入开关，可同时开启）

---

## 🏗️ 项目结构

```
C:\Users\chenz\markforge\
├── app.py               # Streamlit 入口 — UI、文件上传、转换流程
├── engine.py            # 转换引擎 — 多格式 → Markdown 核心逻辑
├── CLAUDE.md            # Claude Code 项目说明
├── .streamlit/
│   └── config.toml      # 主题 & 服务器配置（暗色主题）
```

### 架构

```
app.py (Streamlit UI)
  └─→ engine.py (ConversionEngine)
        ├─ MarkItDown → DOCX、PPTX、XLSX、HTML、EPUB、CSV、TXT…
        ├─ EasyOCR    → 图片 / 扫描 PDF / 文档内嵌图片
        └─ PyMuPDF    → PDF 渲染（扫描件 OCR 用）
```

---

## 🧩 技术栈

| 库 | 用途 |
|----|------|
| [Streamlit](https://streamlit.io/) | Web 框架，快速构建数据应用 |
| [MarkItDown](https://github.com/microsoft/markitdown) | 微软出品，多格式 → Markdown 转换 |
| [EasyOCR](https://github.com/JaidedAI/EasyOCR) | 深度学习 OCR 引擎 |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | PDF 渲染与处理 |
| [Pillow](https://python-pillow.org/) | 图片处理 |

---

## 🧪 本地开发

```bash
# 安装依赖
pip install streamlit markitdown pillow easyocr PyMuPDF numpy

# 启动
streamlit run app.py

# 启用热重载（Streamlit 默认支持）
```

添加新文件格式支持：
1. 在 [engine.py](engine.py) 中将后缀加入 `MD_SUPPORTED` 集合，或添加 `_convert_xxx()` 方法
2. 在 [app.py](app.py) 的 `file_uploader` 的 `type` 列表中添加新后缀

---

## 📄 License

MIT
