"""
MarkForge — 文档锻造工坊
Streamlit Web UI — 将各种文件一键转换为 Markdown
"""

import os
import io
import tempfile
import zipfile
from pathlib import Path

import streamlit as st

from engine import ConversionEngine

# ── 页面配置 ──

st.set_page_config(
    page_title="MarkForge",
    page_icon="🔨",
    layout="centered",
    initial_sidebar_state="expanded",
)

# ── 自定义 CSS ──

st.markdown("""
<style>
    /* 全局 */
    .stApp { background: #0F1117; }

    # .main-title, .subtitle */
    .mf-title {
        font-size: 2.2rem;
        font-weight: 600;
        color: #E8E6E3;
        text-align: center;
        margin-bottom: 0.2rem;
        letter-spacing: -0.02em;
    }
    .mf-sub {
        color: #8B8F9C;
        text-align: center;
        font-size: 0.95rem;
        margin-bottom: 1.8rem;
    }

    /* 上传区 */
    div[data-testid="stFileUploader"] > section {
        border: 2px dashed #2A2E3A !important;
        border-radius: 12px !important;
        background: #1A1D28 !important;
        padding: 2rem 1rem !important;
        transition: border-color .25s, background .25s;
    }
    div[data-testid="stFileUploader"] > section:hover {
        border-color: #F0B34B !important;
        background: #1D2130 !important;
    }
    div[data-testid="stFileUploader"] > section > span {
        color: #F0B34B !important;
    }

    /* 文件卡片 */
    .mf-card {
        background: #1A1D28;
        border: 1px solid #2A2E3A;
        border-radius: 10px;
        padding: 0.9rem 1rem;
        position: relative;
        overflow: hidden;
        transition: border-color .3s;
        margin-bottom: 0.6rem;
    }
    .mf-card.done   { border-color: #5BC07E; }
    .mf-card.err    { border-color: #E55B5B; }
    .mf-card .name  { font-weight: 500; color: #E8E6E3; font-size: 0.95rem; }
    .mf-card .meta  { color: #8B8F9C; font-size: 0.78rem; margin-top: 0.4rem; display: flex; gap: 1rem; flex-wrap: wrap; }
    .mf-card .error { color: #E55B5B; font-size: 0.8rem; margin-top: 0.4rem; }

    /* 扫描线动画 */
    @keyframes mf-scan {
        0%   { top: 0%; opacity: 0; }
        10%  { opacity: 0.9; }
        90%  { opacity: 0.9; }
        100% { top: 100%; opacity: 0; }
    }
    .mf-card.busy::before {
        content: '';
        position: absolute;
        left: 0; top: 0;
        width: 100%; height: 2px;
        background: linear-gradient(90deg, transparent, #F0B34B, transparent);
        animation: mf-scan 1.6s ease-in-out infinite;
        z-index: 1;
    }

    /* 标签 */
    .mf-badge {
        display: inline-block;
        padding: 0.1rem 0.45rem;
        border-radius: 4px;
        font-size: 0.7rem;
        font-weight: 500;
        line-height: 1.4;
    }
    .mf-badge.lark      { background: #1A1E2A; color: #8B8F9C; }
    .mf-badge.ocr       { background: #2A1F0E; color: #F0B34B; }
    .mf-badge.text      { background: #0E2A1A; color: #5BC07E; }
    .mf-badge.err       { background: #2A0E0E; color: #E55B5B; }

    /* 计数 */
    .mf-count { color: #8B8F9C; font-size: 0.85rem; margin: 0.5rem 0 1rem 0; }

    /* Progress bar 颜色 */
    .stProgress > div > div > div > div { background-color: #F0B34B !important; }
</style>
""", unsafe_allow_html=True)

# ── 初始化会话状态（必须在任何组件之前）──

if "results" not in st.session_state:
    st.session_state.results = {}
if "temp_dir" not in st.session_state:
    st.session_state.temp_dir = None
if "prev_files" not in st.session_state:
    st.session_state.prev_files = None
if "uploader_key" not in st.session_state:
    st.session_state.uploader_key = 0

# ── 侧边栏 ──

with st.sidebar:
    st.markdown("### 🔨 MarkForge")
    st.markdown("文档 → Markdown")
    st.divider()

    lang = st.text_input(
        "OCR 语言",
        value="ch_sim,en",
        help="逗号分隔。常用：ch_sim（简体中文）, en（英语）, ja（日语）, ko（韩语）, ch_tra（繁体）",
    )
    embed_images = st.checkbox(
        "嵌入文档中的图片",
        value=True,
        help="将 DOCX/PPTX/EPUB 中的图片以 base64 嵌入到 Markdown 中（勾选后图片可直接在 md 中显示，但文件会更大）",
    )
    ocr_embedded = st.checkbox(
        "识别文档内嵌图片文字",
        value=False,
        help="对 DOCX/PPTX/EPUB 等文档中的图片进行 OCR 识别，结果追加到文件下方（独立于嵌入开关，会增加处理时间）",
    )

    st.divider()
    st.caption("支持格式")
    st.caption(
        "📄 PDF · DOCX · PPTX · XLSX\n"
        "🖼 PNG · JPG · JPEG · BMP · TIFF · WEBP\n"
        "📝 HTML · EPUB · CSV · TXT · MD"
    )
    st.divider()
    st.caption("v0.1 · 本地运行 · 文件不上传服务器")

    if st.session_state.get("results") or st.session_state.prev_files:
        st.divider()
        if st.button("🗑️ 清除文件", type="secondary", use_container_width=True):
            st.session_state.results = {}
            st.session_state.prev_files = None
            st.session_state.uploader_key += 1
            st.rerun()

# ── 主面板 ──

st.markdown('<p class="mf-title">拖放文件 · 获取 Markdown</p>', unsafe_allow_html=True)
st.markdown('<p class="mf-sub">批量转换文档、PDF、图片 — 自动识别扫描件</p>', unsafe_allow_html=True)

# ── 文件上传 ──

uploaded_files = st.file_uploader(
    "选择文件",
    type=[
        "pdf", "docx", "pptx", "xlsx",
        "png", "jpg", "jpeg", "bmp", "tiff", "tif", "webp",
        "html", "epub", "csv", "txt", "md",
    ],
    accept_multiple_files=True,
    label_visibility="collapsed",
    key=f"uploader_{st.session_state.uploader_key}",
)

# ── 逻辑 ──

# 如果文件列表变了，清除之前的结果
file_list_changed = (
    uploaded_files
    and st.session_state.get("prev_files") is not None
    and st.session_state.prev_files != [f.name for f in uploaded_files]
)

if not uploaded_files:
    st.session_state.results = {}
    st.session_state.prev_files = None
elif file_list_changed:
    st.session_state.results = {}
    st.session_state.prev_files = [f.name for f in uploaded_files]

if uploaded_files:
    st.markdown(f'<p class="mf-count">已选择 {len(uploaded_files)} 个文件</p>', unsafe_allow_html=True)

    # 保存当前文件列表（首次上传时）
    if st.session_state.get("prev_files") is None:
        st.session_state.prev_files = [f.name for f in uploaded_files]

    has_results = bool(st.session_state.results)
    col1, col2 = st.columns([3, 1])
    with col1:
        btn_label = "重新转换" if has_results else "⚡ 开始转换"
        convert_clicked = st.button(btn_label, type="primary", use_container_width=True)
    with col2:
        if has_results:
            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
                for fname, result in st.session_state.results.items():
                    md_name = Path(fname).stem + ".md"
                    zf.writestr(md_name, result.markdown)
            zip_buffer.seek(0)

            st.download_button(
                "📦 下载 .zip",
                data=zip_buffer,
                file_name="markforge-output.zip",
                mime="application/zip",
                use_container_width=True,
            )

    # ── 执行转换（每次点击都会执行）──

    if convert_clicked:
        # 创建/刷新临时目录
        import shutil
        if st.session_state.temp_dir and os.path.exists(st.session_state.temp_dir):
            shutil.rmtree(st.session_state.temp_dir, ignore_errors=True)
        st.session_state.temp_dir = tempfile.mkdtemp(prefix="markforge_")
        tmp = st.session_state.temp_dir

        # 保存上传文件
        saved_paths = []
        for f in uploaded_files:
            dst = os.path.join(tmp, f.name)
            with open(dst, "wb") as fh:
                fh.write(f.getbuffer())
            saved_paths.append(dst)

        engine = ConversionEngine(lang=lang, embed_images=embed_images, ocr_embedded=ocr_embedded)

        progress_bar = st.progress(0, text="准备中…")
        status_area = st.container()

        n = len(saved_paths)
        results = {}

        for idx, fpath in enumerate(saved_paths):
            fname = os.path.basename(fpath)

            # 构建进度回调：文件内图片级粒度
            def _make_callback(file_idx=idx, total_files=n, filename=fname):
                def _cb(current, total, action):
                    if total > 0:
                        overall = (file_idx + current / total) / total_files
                        progress_bar.progress(
                            overall,
                            text=f"处理 ({file_idx+1}/{total_files}): {filename} — {action} {current}/{total}",
                        )
                    else:
                        progress_bar.progress(
                            (file_idx + 1) / total_files,
                            text=f"处理 ({file_idx+1}/{total_files}): {filename}",
                        )
                return _cb

            # 扫描线卡片
            card_ph = status_area.empty()
            card_ph.markdown(f"""
            <div class="mf-card busy">
                <div class="name">⏳ {fname}</div>
                <div class="meta">处理中…</div>
            </div>
            """, unsafe_allow_html=True)

            result = engine.convert(fpath, progress_callback=_make_callback())
            results[fname] = result

            # 确保当前文件完成进度
            progress_bar.progress(
                (idx + 1) / n,
                text=f"处理 ({idx+1}/{n}): {fname} — 完成",
            )

            if result.success:
                badge = result.source_type or "md"
                badge_cls = "ocr" if "ocr" in badge else "text"
                char_str = f"{result.char_count:,} 字符" if result.char_count else "空"
                card_ph.markdown(f"""
                <div class="mf-card done">
                    <div class="name">✅ {fname}</div>
                    <div class="meta">
                        <span class="mf-badge {badge_cls}">{badge}</span>
                        <span>{char_str}</span>
                    </div>
                </div>
                """, unsafe_allow_html=True)
            else:
                card_ph.markdown(f"""
                <div class="mf-card err">
                    <div class="name">❌ {fname}</div>
                    <div class="error">{result.error}</div>
                </div>
                """, unsafe_allow_html=True)

        progress_bar.progress(1.0, text=f"完成！处理了 {n} 个文件")
        st.session_state.results = results

        success_count = sum(1 for r in results.values() if r.success)
        total_chars = sum(r.char_count for r in results.values())

        if success_count == n:
            st.success(f"全部完成！共 {n} 个文件，{total_chars:,} 字符")
        else:
            st.warning(f"完成 {success_count}/{n} 个文件（{n - success_count} 个失败），{total_chars:,} 字符")

        st.rerun()

    # ── 显示已有结果 ──

    if st.session_state.results and not convert_clicked:
        for fname, result in st.session_state.results.items():
            if result.success:
                badge = result.source_type or "md"
                badge_cls = "ocr" if "ocr" in badge else "text"
                char_str = f"{result.char_count:,} 字符" if result.char_count else "空"
                st.markdown(f"""
                <div class="mf-card done">
                    <div class="name">✅ {fname}</div>
                    <div class="meta">
                        <span class="mf-badge {badge_cls}">{badge}</span>
                        <span>{char_str}</span>
                    </div>
                </div>
                """, unsafe_allow_html=True)
            else:
                st.markdown(f"""
                <div class="mf-card err">
                    <div class="name">❌ {fname}</div>
                    <div class="error">{result.error}</div>
                </div>
                """, unsafe_allow_html=True)
