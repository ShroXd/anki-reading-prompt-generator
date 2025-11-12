# -*- coding: utf-8 -*-
# Export Notes to JSON by Search — Qt5/Qt6 compatible (Format A + Prompt)
# Tools -> Export JSON by Search...

import json
import random

from anki.notes import Note
from anki.utils import stripHTML
from aqt import mw
from aqt.qt import (
    QAction,
    QApplication,
    QDialog,
    QInputDialog,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
)

# ---- Qt5/Qt6 compatibility for EchoMode ----
if hasattr(QLineEdit, "EchoMode"):  # PyQt6 / Qt6
    ECHO_NORMAL = QLineEdit.EchoMode.Normal
else:  # PyQt5 / Qt5
    ECHO_NORMAL = QLineEdit.Normal


DEFAULT_QUERY = "deck:eggrolls-JLPT10k-v3::1-N4+N5 is:review"
DEFAULT_FIELD = "VocabKanji"


PROMPT_TEMPLATE = (
    "你是一名日语教学写作助手。请根据给定的“目标词汇 terms”写一篇日语短文，难度为 JLPT N4–N5，长度约 250–350 个日文字符。\n"
    "要求：\n"
    "1) 尽量自然地在文中融入尽可能多的目标词汇，每个目标词至少出现一次。\n"
    "2) 仅对不在目标词汇列表中且可能超出 N4–N5 难度或属于新增生词的词汇标注假名读音（例：留学生（りゅうがくせい））。目标词汇本身不标注读音。\n"
    "3) 可以在文章中使用目标词汇的多种活用或形式变化，例如动词活用、形容词变形等。\n"
    "4) 尽量采用较长的单句结构，使内容语义连贯自然。\n"
    "5) 主题可自由选择（如校园、日常、旅行、家人等），但内容必须自然流畅、符合语境。\n"
    "输出格式：\n"
    "[本文（日语）]\n"
    "---\n"
    "[中文翻译]\n"
)


def _search_notes(col, query: str):
    """Search notes across Anki versions."""
    if hasattr(col, "search_notes"):
        return col.search_notes(query)
    if hasattr(col, "find_notes"):
        return col.find_notes(query)
    raise RuntimeError("Your Anki version doesn't expose search_notes/find_notes")


def _note_fields_dict(note: Note):
    """Return {fieldName: fieldValue} preserving note type field order."""
    nt = note.note_type()
    names = [f["name"] for f in nt["flds"]]
    return dict(zip(names, note.fields))


def _unique_preserve_order(items):
    seen = set()
    out = []
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def _choose_default_field_name(col, nids):
    """Use the first field name from the first note as default."""
    if not nids:
        return None
    first = col.get_note(nids[0])
    nt = first.note_type()
    if nt and nt.get("flds"):
        return nt["flds"][0]["name"]
    return None


def _export_json_by_search():
    # 1) 输入搜索语句
    query, ok = QInputDialog.getText(
        mw,
        "Export JSON by Search",
        "Enter Anki search query (e.g. deck:English is:new tag:EVP -is:suspended):",
        ECHO_NORMAL,
        DEFAULT_QUERY,
    )
    if not ok or not query.strip():
        return

    col = mw.col
    try:
        nids = _search_notes(col, query)
    except Exception as e:
        QMessageBox.critical(mw, "Export JSON by Search", f"Search failed:\n{e}")
        return

    # 2) 选择“单字段”（用于 terms）
    field_input, _ = QInputDialog.getText(
        mw,
        "Field for Terms",
        "Single field name to export as terms (leave blank = first field of the first note):",
        ECHO_NORMAL,
        DEFAULT_FIELD,
    )
    field_input = field_input.strip()

    # 自动选择默认字段
    if not field_input:
        field_name = DEFAULT_FIELD
    else:
        # 若用户输入了逗号或多个字段，只取第一个并提示
        if "," in field_input:
            first = field_input.split(",")[0].strip()
            QMessageBox.information(
                mw,
                "Field Notice",
                f"Multiple fields provided. Using only the first: {first}",
            )
            field_name = first
        else:
            field_name = field_input

    # 3) 收集 terms（去 HTML、去空、去重；保序）
    terms_raw = []
    for nid in nids:
        note = col.get_note(nid)
        fields_map = _note_fields_dict(note)
        val = fields_map.get(field_name, "")
        val = stripHTML(val or "").strip()
        if val:
            terms_raw.append(val)

    terms = _unique_preserve_order(terms_raw)

    if not terms:
        QMessageBox.information(
            mw, "Export JSON by Search", "No terms found for the given query."
        )
        return

    max_terms = len(terms)
    default_count = min(20, max_terms)
    count, ok = QInputDialog.getInt(
        mw,
        "Number of Terms",
        f"How many terms to include? (1-{max_terms})",
        default_count,
        1,
        max_terms,
    )
    if not ok:
        return

    terms = random.sample(terms, count)

    payload = {
        "v": 1,
        "intent": "jp_vocab->reading",
        "query": query,
        "count": len(terms),
        "terms": terms,
        "prompt": PROMPT_TEMPLATE,
    }

    text = json.dumps(payload, ensure_ascii=False, indent=2)

    # 4) 结果弹窗 + 复制
    dlg = QDialog(mw)
    dlg.setWindowTitle("Export JSON — Reading Prompt (Format A)")
    layout = QVBoxLayout(dlg)

    editor = QTextEdit(dlg)
    editor.setReadOnly(True)
    editor.setPlainText(text)
    layout.addWidget(editor)

    copy_btn = QPushButton("Copy to Clipboard", dlg)

    def _copy():
        QApplication.clipboard().setText(text)
        QMessageBox.information(dlg, "Copied", "JSON has been copied to clipboard.")

    copy_btn.clicked.connect(_copy)
    layout.addWidget(copy_btn)

    close_btn = QPushButton("Close", dlg)
    close_btn.clicked.connect(dlg.accept)
    layout.addWidget(close_btn)

    dlg.resize(900, 640)
    dlg.exec()


def _setup_menu():
    action = QAction("Export JSON by Search...", mw)
    action.triggered.connect(_export_json_by_search)
    mw.form.menuTools.addAction(action)


_setup_menu()
