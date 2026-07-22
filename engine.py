"""
MarkForge 转换引擎
支持: DOCX / PPTX / XLSX / PDF / 图片 / HTML / EPUB / CSV / TXT
"""

import os
import io
import re
import base64
import zipfile
import tempfile
from pathlib import Path
from dataclasses import dataclass
from typing import Optional

import warnings
warnings.filterwarnings("ignore")

from markitdown import MarkItDown
from PIL import Image


@dataclass
class ConversionResult:
    filename: str
    markdown: str
    success: bool
    error: str = ""
    char_count: int = 0
    source_type: str = ""


class ConversionEngine:
    """多格式文件 → Markdown 转换引擎"""

    # MarkItDown 原生支持的格式
    MD_SUPPORTED = {
        ".docx", ".pptx", ".xlsx", ".xls",
        ".html", ".htm",
        ".txt", ".md",
        ".csv", ".json", ".xml",
        ".epub", ".zip",
        ".mp3", ".wav", ".m4a", ".flac", ".ogg", ".wma", ".aac",
    }

    # 需要 OCR 的图片格式
    IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif", ".webp"}

    def __init__(self, lang: str = "ch_sim,en", embed_images: bool = True, ocr_embedded: bool = False):
        self.lang = lang
        self.embed_images = embed_images
        self.ocr_embedded = ocr_embedded
        self._md_converter = MarkItDown()
        self._ocr_reader = None
        self._ocr_initialized = False

    # ── 公共接口 ──

    def convert(self, file_path: str, progress_callback=None) -> ConversionResult:
        """转换单个文件为 Markdown"""
        path = Path(file_path)
        ext = path.suffix.lower()
        filename = path.name

        try:
            if ext in self.IMAGE_EXTS:
                result = self._convert_image(file_path)
                result.source_type = "image+ocr"
            elif ext == ".pdf":
                result = self._convert_pdf(file_path)
            elif ext in self.MD_SUPPORTED:
                result = self._convert_with_markitdown(
                    file_path,
                    ocr_embedded=self.ocr_embedded,
                    progress_callback=progress_callback,
                )
                result.source_type = f"markitdown:{ext}"
            else:
                return ConversionResult(
                    filename=filename,
                    markdown="",
                    success=False,
                    error=f"不支持的文件格式: {ext}",
                )

            result.filename = filename
            result.char_count = len(result.markdown.strip())
            result.success = True
            return result

        except Exception as e:
            return ConversionResult(
                filename=filename,
                markdown="",
                success=False,
                error=str(e),
            )

    # ── 私有方法 ──

    def _get_ocr(self):
        """延迟加载 EasyOCR（首次调用时才下载模型）"""
        if not self._ocr_initialized:
            import easyocr
            lang_list = [l.strip() for l in self.lang.split(",") if l.strip()]
            if not lang_list:
                lang_list = ["ch_sim", "en"]
            self._ocr_reader = easyocr.Reader(lang_list, gpu=False)
            self._ocr_initialized = True
        return self._ocr_reader

    def _convert_with_markitdown(self, file_path: str, ocr_embedded: bool = False, progress_callback=None) -> ConversionResult:
        """使用 MarkItDown 转换 + 自动嵌入图片 + 可选 OCR"""
        filename = Path(file_path).name
        try:
            result = self._md_converter.convert(file_path)
            md = result.text_content or ""

            # 处理图片：嵌入 base64 和/或 OCR
            if self.embed_images or ocr_embedded:
                md = self._process_document_images(
                    md, file_path,
                    embed=self.embed_images,
                    ocr_embedded=ocr_embedded,
                    progress_callback=progress_callback,
                )

            return ConversionResult(
                filename=filename,
                markdown=md,
                success=True,
                char_count=len(md.strip()),
            )
        except Exception as e:
            return ConversionResult(
                filename=filename,
                markdown="",
                success=False,
                error=f"MarkItDown 转换失败: {e}",
            )

    # ── 图片处理 ──

    @staticmethod
    def _extract_images_from_archive(file_path: str) -> dict:
        """
        从 DOCX / PPTX / EPUB（实为 ZIP 压缩包）中提取所有图片。
        返回 {完整压缩包路径: bytes} 字典（保持迭代插入顺序）。
        """
        ext = Path(file_path).suffix.lower()
        if ext == ".docx":
            media_prefix = "word/media/"
        elif ext == ".pptx":
            media_prefix = "ppt/media/"
        elif ext == ".epub":
            media_prefix = None  # 无前缀限制，扫描全部
        else:
            return {}

        IMAGE_EXTS = {'.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp', '.tiff', '.tif'}
        images = {}
        try:
            with zipfile.ZipFile(file_path, "r") as z:
                for name in z.namelist():
                    if name.endswith("/"):
                        continue
                    if media_prefix is not None and not name.startswith(media_prefix):
                        continue
                    if Path(name).suffix.lower() in IMAGE_EXTS:
                        images[name] = z.read(name)
        except Exception:
            pass
        return images

    @staticmethod
    def _detect_image_mime(data: bytes) -> str:
        """根据文件头检测图片 MIME 类型"""
        if data[:2] == b"\xff\xd8":
            return "image/jpeg"
        if data[:4] == b"\x89PNG":
            return "image/png"
        if data[:3] in (b"GIF", b"GIF"):
            return "image/gif"
        if data[:4] == b"RIFF":
            return "image/webp"
        if data[:2] == b"BM":
            return "image/bmp"
        if data[:4] == b"\x49\x49\x2a\x00":
            return "image/tiff"
        if data[:4] == b"\x4d\x4d\x00\x2a":
            return "image/tiff"
        return "image/png"  # fallback

    # 单张图片最大体积（字节），超过则跳过 base64 嵌入
    _MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MiB

    def _ocr_image_bytes(self, data: bytes) -> str:
        """对图片 bytes 运行 EasyOCR，返回识别文本（空串表示未识别到）"""
        reader = self._get_ocr()
        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        tmp.write(data)
        tmp.close()
        try:
            result = reader.readtext(tmp.name)
            lines = [text for _, text, conf in result if conf > 0.3]
            return "\n".join(lines)
        except Exception:
            return ""
        finally:
            try:
                os.unlink(tmp.name)
            except Exception:
                pass

    def _process_document_images(
        self, md_text: str, source_path: str,
        embed: bool = True,
        ocr_embedded: bool = False,
        progress_callback=None,
    ) -> str:
        """
        处理文档中的图片引用：
        - 嵌入 base64 data URI（替换 ![alt](path) 引用）
        - 可选 OCR 识别图片文字，追加到图片下方
        - 通过 progress_callback(current, total, action) 报告进度

        三级图片查找：精确路径 → 文件名匹配 → 顺序回退
        """
        images_dict = self._extract_images_from_archive(source_path)  # {full_path: bytes}
        image_items = list(images_dict.items())  # [(path, bytes), ...]
        used_indices: set[int] = set()

        # 预统计图片引用数量，用于进度报告
        all_matches = list(re.finditer(r'!\[([^\]]*)\]\(([^)]*)\)', md_text))
        total_refs = len(all_matches)
        processed = 0

        def _find_image(url: str):
            """三级查找：精确路径 → 文件名 → 顺序回退，返回 bytes 或 None"""
            url_stripped = url.strip()

            # 一级：精确路径匹配
            if url_stripped in images_dict:
                for idx, (p, _) in enumerate(image_items):
                    if p == url_stripped:
                        used_indices.add(idx)
                        return images_dict[url_stripped]
                return images_dict[url_stripped]

            # 二级：文件名匹配（basename 忽略大小写）
            url_basename = Path(url_stripped).name.lower()
            for idx, (path, data) in enumerate(image_items):
                if idx not in used_indices and Path(path).name.lower() == url_basename:
                    used_indices.add(idx)
                    return data

            # 三级：顺序回退（第一个未使用的）
            for idx, (_, data) in enumerate(image_items):
                if idx not in used_indices:
                    used_indices.add(idx)
                    return data

            return None

        def _filesystem_fallback(url: str) -> bytes | None:
            """从本地文件系统查找图片"""
            search_bases = [
                Path(source_path).parent,
                Path(tempfile.gettempdir()),
                Path.cwd(),
            ]
            for base in search_bases:
                fp = (base / url.strip()).resolve()
                if fp.is_file():
                    try:
                        return fp.read_bytes()
                    except Exception:
                        pass
            return None

        def _replacer(match: re.Match) -> str:
            nonlocal processed
            processed += 1

            alt = match.group(1) or "image"
            url = match.group(2).strip()

            # 已经是 data URI 则跳过
            if url.startswith("data:"):
                if progress_callback:
                    progress_callback(processed, total_refs, "跳过")
                return match.group(0)

            # 查找图片数据
            data = _find_image(url)
            source_desc = "压缩包"
            if data is None:
                data = _filesystem_fallback(url)
                source_desc = "文件系统"

            if data is None:
                if progress_callback:
                    progress_callback(processed, total_refs, "未找到")
                return f'{match.group(0)}\n<!-- ⚠️ 图片未找到: {url} -->'

            # 超大图片跳过嵌入（但仍可用于 OCR）
            oversized = len(data) > self._MAX_IMAGE_BYTES

            if embed and not oversized:
                mime = self._detect_image_mime(data)
                b64 = base64.b64encode(data).decode()
                result = f'![{alt}](data:{mime};base64,{b64})'
            elif oversized:
                size_str = f"{len(data)/1024:.0f} KiB"
                result = f'![{alt}]({url})\n<!-- 图片过大已跳过嵌入（{size_str}） -->'
            else:
                result = match.group(0)  # 保持原始引用

            # OCR 后处理（独立于嵌入开关）
            if ocr_embedded and not oversized:
                if progress_callback:
                    progress_callback(processed, total_refs, "OCR")
                ocr_text = self._ocr_image_bytes(data)
                if ocr_text and ocr_text.strip():
                    result += f'\n\n> 📝 OCR：{ocr_text.strip()}'
            elif progress_callback:
                action = f"嵌入({source_desc})" if embed else "已提取"
                progress_callback(processed, total_refs, action)

            return result

        return re.sub(r'!\[([^\]]*)\]\(([^)]*)\)', _replacer, md_text)

    def _convert_image(self, file_path: str) -> ConversionResult:
        """图片 OCR 识别"""
        filename = Path(file_path).name
        reader = self._get_ocr()
        result = reader.readtext(file_path)

        lines = []
        for bbox, text, confidence in result:
            if confidence > 0.3:
                lines.append(text)

        md = "\n".join(lines) if lines else "（未识别到文字）"
        return ConversionResult(
            filename=filename,
            markdown=md,
            success=True,
            source_type="image+ocr",
        )

    def _convert_pdf(self, file_path: str) -> ConversionResult:
        """
        PDF 转换策略：
        1. 先用 MarkItDown 提取文本
        2. 如果文本太少（< 50 字符），判定为扫描件 → OCR 逐页识别
        """
        filename = Path(file_path).name

        # 尝试 MarkItDown
        try:
            result = self._md_converter.convert(file_path)
            md = result.text_content or ""
            if len(md.strip()) > 50:
                return ConversionResult(
                    filename=filename,
                    markdown=md,
                    success=True,
                    source_type="pdf:text",
                )
        except Exception:
            pass  # 回退到 OCR

        # 扫描件 → 逐页 OCR
        return self._ocr_pdf(file_path)

    @staticmethod
    def _pil_to_ndarray(pil_img):
        """PIL Image → numpy ndarray（EasyOCR 需要的格式）"""
        import numpy as np
        return np.array(pil_img.convert("RGB"))

    def _ocr_pdf(self, file_path: str) -> ConversionResult:
        """使用 PyMuPDF 渲染 PDF 页面 → OCR"""
        filename = Path(file_path).name
        reader = self._get_ocr()

        try:
            import fitz  # PyMuPDF
        except ImportError:
            return ConversionResult(
                filename=filename,
                markdown="",
                success=False,
                error="PyMuPDF 未安装，无法处理扫描版 PDF",
            )

        try:
            doc = fitz.open(file_path)
        except Exception as e:
            return ConversionResult(
                filename=filename, markdown="", success=False,
                error=f"无法打开 PDF 文件: {e}",
            )

        total_pages = len(doc)
        all_pages = []

        for page_num in range(total_pages):
            try:
                page = doc[page_num]
                # 渲染页面为图片
                pix = page.get_pixmap(dpi=200)
                img_bytes = pix.tobytes("png")

                # 写入临时文件（最稳妥的方式：传文件路径给 EasyOCR）
                import tempfile
                tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
                tmp.write(img_bytes)
                tmp.close()

                try:
                    result = reader.readtext(tmp.name)
                finally:
                    os.unlink(tmp.name)  # 用完删除

                page_lines = []
                for bbox, text, confidence in result:
                    if confidence > 0.3:
                        page_lines.append(text)

                page_text = "\n".join(page_lines) if page_lines else "（未识别到文字）"
                if total_pages > 1:
                    page_text = f"--- 第 {page_num + 1} 页 ---\n{page_text}"
                all_pages.append(page_text)

            except Exception as page_err:
                all_pages.append(
                    f"--- 第 {page_num + 1} 页 ---\n（处理失败: {page_err}）"
                )

        doc.close()

        md = "\n\n".join(all_pages)
        if not md.strip():
            md = "（PDF 所有页均未识别到文字）"
        return ConversionResult(
            filename=filename,
            markdown=md,
            success=True,
            source_type="pdf:ocr",
        )
