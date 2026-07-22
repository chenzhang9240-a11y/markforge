# MarkForge — 文档锻造工坊

Streamlit Web 应用，将各种文件一键转换为 Markdown。支持批量上传、OCR 识别扫描件、图片 base64 嵌入、一键打包下载。

---

## 🚀 启动方式

```bash
cd ~/markforge
streamlit run app.py
# 或指定端口：streamlit run app.py --server.port 8502
```

浏览器打开 http://localhost:8501 即可使用。

---

## 📁 项目结构

```
C:\Users\chenz\markforge\
├── app.py               # Streamlit 入口 — UI、文件上传、转换流程、打包下载
├── engine.py            # 转换引擎 — 多格式 → Markdown 核心逻辑
├── CLAUDE.md            # 本文件
└── .streamlit/
    └── config.toml      # 主题 & 服务器配置 (暗色主题)
```

---

## 🧩 功能特性

| 功能 | 说明 |
|------|------|
| **批量转换** | 同时上传多个文件，逐一转换 |
| **格式支持** | PDF · DOCX · PPTX · XLSX · 图片 · HTML · EPUB · CSV · TXT · MD |
| **智能 OCR** | PDF 先尝试文本提取，< 50 字符自动回退到 OCR 逐页识别 |
| **图片识别** | EasyOCR 引擎，支持中/英/日/韩等多语言（默认 `ch_sim,en`）|
| **图片嵌入** | DOCX/PPTX 中的图片自动以 base64 嵌入 Markdown（可关闭）|
| **一键下载** | 所有结果打包为 `.zip` |
| **本地运行** | 所有处理在本地完成，文件不上传服务器 |

---

## ⚙️ 架构说明

### 入口层 [app.py](app.py)
- Streamlit 单页应用
- 自定义 CSS 暗色主题（扫描线动画、文件卡片状态）
- 会话状态管理（`st.session_state`）保存结果、临时目录、上传文件列表
- OCR 语言和图片嵌入开关在侧边栏

### 引擎层 [engine.py](engine.py)
- **`ConversionEngine`** 类 — 统一入口，按文件后缀分发到不同转换路径
- **`ConversionResult`** dataclass — 结果封装（文件名、内容、状态、字符数、来源类型）
- **转换策略**：
  - MarkItDown 原生格式：DOCX / PPTX / XLSX / HTML / EPUB / CSV / TXT / MD / JSON / XML / 音频
  - 图片（PNG/JPG/…）：EasyOCR 识别
  - PDF：MarkItDown 提取 → 文本不足时回退到 PyMuPDF 渲染 → EasyOCR
- **图片嵌入**：从 DOCX/PPTX（ZIP 压缩包）中提取图片 → base64 data URI（最大 5 MiB）

---

## 📦 依赖项

| 包名 | 用途 |
|------|------|
| streamlit 1.59.2 | Web 框架 |
| markitdown | 多格式 → Markdown 转换核心 |
| Pillow | 图片处理 |
| easyocr | OCR 文字识别（首次运行自动下载模型） |
| PyMuPDF (fitz) | PDF 渲染为图片（扫描件 OCR 用） |
| numpy | 图片数据转换（PIL → ndarray） |

---

## 🔧 配置 (.streamlit/config.toml)

- `headless = true` — 不自动打开浏览器
- 暗色主题配色：主色 `#F0B34B`（金色），背景 `#0F1117`
- `fastReruns = true` — 启用快速重运行

---

## 🧪 开发指南

### 启动开发环境
```bash
streamlit run app.py
```

### 添加新的文件格式支持
1. 在 [engine.py](engine.py) 中：
   - 如果 MarkItDown 支持，将后缀加入 `MD_SUPPORTED` 集合
   - 如果需要自定义处理，添加 `_convert_xxx()` 方法并在 `convert()` 中注册
2. 在 [app.py](app.py) 的 `file_uploader` 的 `type` 参数中加入新后缀

### OCR 模型
EasyOCR 模型在首次调用时自动下载到 `~/.EasyOCR/`。目前使用 CPU 模式（`gpu=False`），GPU 加速需安装 CUDA 版 PyTorch。