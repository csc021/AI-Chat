"""Persona source file parsing helpers."""

from __future__ import annotations

import io
import re
import zipfile
from xml.etree import ElementTree

from fastapi import HTTPException


def parse_file(content: bytes, filename: str) -> str:
    fn = filename.lower()
    if fn.endswith(".docx"):
        text = _parse_docx(content)
        text = _clean_wechat_format(text)
        if len(text.strip()) < 50:
            raise HTTPException(status_code=400, detail="聊天记录内容太少，至少需要50字")
        return text

    if fn.endswith(".doc"):
        text = _parse_doc_binary(content)
        text = _clean_wechat_format(text)
        if len(text.strip()) < 50:
            raise HTTPException(
                status_code=400,
                detail="聊天记录内容太少，至少需要 50 字。\n如文件为旧版 .doc 格式，请先另存为 .docx 或 .txt 后重新上传。",
            )
        return text

    for enc in ["utf-8", "gbk", "gb2312", "latin-1"]:
        try:
            text = content.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise HTTPException(status_code=400, detail="无法解码文件，请使用 UTF-8 或 GBK 编码")

    if fn.endswith((".html", ".htm")):
        text = _strip_html(text)
    text = _clean_wechat_format(text)
    if len(text.strip()) < 50:
        raise HTTPException(status_code=400, detail="聊天记录内容太少，至少需要50字")
    return text


def _parse_docx(content: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            if "word/document.xml" not in zf.namelist():
                raise HTTPException(status_code=400, detail="无效的 docx 文件：缺少 document.xml")
            xml_content = zf.read("word/document.xml").decode("utf-8")
    except zipfile.BadZipFile as exc:
        raise HTTPException(status_code=400, detail="文件损坏或不是有效的 docx 格式") from exc

    root = ElementTree.fromstring(xml_content)
    paragraphs = []
    for p in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
        texts = [
            t.text
            for t in p.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t")
            if t.text
        ]
        if texts:
            paragraphs.append("".join(texts))
    return "\n".join(paragraphs)


def _parse_doc_binary(content: bytes) -> str:
    text_blocks = []
    current = []
    for byte in content:
        if 32 <= byte < 127 or byte in (10, 13):
            current.append(chr(byte))
        elif current:
            block = "".join(current).strip()
            if len(block) > 3:
                text_blocks.append(block)
            current = []
    if current:
        block = "".join(current).strip()
        if len(block) > 3:
            text_blocks.append(block)

    for enc in ["utf-8", "gbk", "gb2312"]:
        try:
            decoded = content.decode(enc, errors="ignore")
            text_blocks.extend(
                re.findall(
                    r"[一-鿿　-〿＀-￯\w\s，。！？、；：\"\"''（）…—\-\.\,\!\?\;\:\(\)\[\]\@\#\$\%\^\&\*\+\=\/\\\|～]{10,}",
                    decoded,
                )
            )
            break
        except UnicodeDecodeError:
            continue
    return "\n".join(text_blocks)


def _strip_html(html: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", html, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"&nbsp;", " ", text)
    text = re.sub(r"&\w+;", "", text)
    return text


def _clean_wechat_format(text: str) -> str:
    text = re.sub(r"\d{4}[-/]\d{2}[-/]\d{2}\s+\d{2}:\d{2}:\d{2}\s+\S+", "", text)
    text = re.sub(r"^\d{2}:\d{2}$", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()
