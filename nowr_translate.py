from __future__ import annotations

import ctypes
from ctypes import wintypes
import csv
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
import uuid
from xml.sax.saxutils import escape as xml_escape
import zipfile

from PySide6.QtCore import Qt, QObject, QPoint, QRect, QRectF, Signal, QTimer
from PySide6.QtGui import (
    QAction,
    QColor,
    QCursor,
    QFont,
    QIcon,
    QKeySequence,
    QPageLayout,
    QPageSize,
    QPainter,
    QPdfWriter,
    QPen,
    QPixmap,
    QPolygon,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHeaderView,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QInputDialog,
    QSizePolicy,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from shiboken6 import isValid


APP_NAME = "NoWr-Translate"
APP_VERSION = "1"
PROGRAM_ROOT = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)
CONFIG_PATH = PROGRAM_ROOT / "config.json"
WORDBOOK_DIR = PROGRAM_ROOT / "WordBook"
LEGACY_ROOT_WORDBOOK_PATH = PROGRAM_ROOT / "wordbook.csv"
EXPORT_DIR = PROGRAM_ROOT / "exports"
LEGACY_APP_DIR = Path(os.environ.get("APPDATA", Path.home())) / APP_NAME
LEGACY_WORD_BOOK_PATH = LEGACY_APP_DIR / "wordbook.json"
LEGACY_CONFIG_PATH = Path(os.environ.get("APPDATA", Path.home())) / "LingoLens" / "config.json"
WORDS_PER_CSV = 500
MAX_WORDBOOK_ENTRIES = 50_000
STARTUP_TASK_NAME = "NoWr-Translate AutoStart"
AUTOSTART_ARGUMENT = "--autostart"
CREATE_NO_WINDOW = 0x08000000

API_MODE_CHAT_COMPLETIONS = "chat_completions"
API_MODE_COMPLETIONS = "completions"
API_MODES = (API_MODE_CHAT_COMPLETIONS, API_MODE_COMPLETIONS)
API_MODE_UI_LABELS = {
    API_MODE_CHAT_COMPLETIONS: "Chat Completions（/chat/completions）",
    API_MODE_COMPLETIONS: "Completions（/completions）",
}
API_MODE_UI_TOOLTIPS = {
    API_MODE_CHAT_COMPLETIONS: (
        "调用 /chat/completions；只发送一条 user 消息，内容完全来自用户填写的提示词。"
    ),
    API_MODE_COMPLETIONS: (
        "调用 /completions；只发送一个 prompt 字段，内容与 Chat 模式相同，"
        "完全来自用户填写的提示词。"
    ),
}

DEFAULT_PROFILE = {
    "id": "default",
    "name": "模型 1",
    "api_base": "http://127.0.0.1:11434/v1",
    "api_key": "",
    "model": "qwen2.5:7b",
    "api_mode": API_MODE_CHAT_COMPLETIONS,
    "enable_thinking": True,
    "target_language": "简体中文",
    "temperature": 0.2,
    "top_p": 0.9,
    "prompt": "",
}

DEFAULT_CONFIG = {
    "auto_acrobat": True,
    "auto_all_apps": False,
    "preserve_clipboard": True,
    "launch_at_startup": False,
    "popup_width": 620,
    "popup_height": 500,
    "popup_source_font_size": 10,
    "popup_translation_font_size": 12,
    "hotkey": "Alt+D",
    "wordbook_hotkey": "Alt+C",
    "exit_hotkey": "Alt+Esc",
    "active_profile_id": "default",
    "profiles": [dict(DEFAULT_PROFILE)],
}

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
try:
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
except Exception:
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass

VK_LBUTTON = 0x01
VK_MENU = 0x12
VK_CONTROL = 0x11
VK_SHIFT = 0x10
VK_ESCAPE = 0x1B
KEYEVENTF_KEYUP = 0x0002
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
MAX_API_RESPONSE_BYTES = 16 * 1024 * 1024
MAX_PROMPT_CHARS = 16_000
WM_HOTKEY = 0x0312
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WH_KEYBOARD_LL = 13
LLKHF_ALTDOWN = 0x20
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000
HOTKEY_TRANSLATE = 0x4E01
HOTKEY_WORDBOOK = 0x4E02
HOTKEY_SHOW = 0x4E03

user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.GetCursorPos.restype = wintypes.BOOL
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.LPWSTR,
    ctypes.POINTER(wintypes.DWORD),
]
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL
user32.RegisterHotKey.argtypes = [
    wintypes.HWND,
    ctypes.c_int,
    wintypes.UINT,
    wintypes.UINT,
]
user32.RegisterHotKey.restype = wintypes.BOOL
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wintypes.BOOL


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


LOW_LEVEL_KEYBOARD_PROC = ctypes.WINFUNCTYPE(
    ctypes.c_ssize_t,
    ctypes.c_int,
    wintypes.WPARAM,
    wintypes.LPARAM,
)
user32.SetWindowsHookExW.argtypes = [
    ctypes.c_int,
    LOW_LEVEL_KEYBOARD_PROC,
    wintypes.HINSTANCE,
    wintypes.DWORD,
]
user32.SetWindowsHookExW.restype = wintypes.HHOOK
user32.CallNextHookEx.argtypes = [
    wintypes.HHOOK,
    ctypes.c_int,
    wintypes.WPARAM,
    wintypes.LPARAM,
]
user32.CallNextHookEx.restype = ctypes.c_ssize_t
user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
user32.UnhookWindowsHookEx.restype = wintypes.BOOL
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE

MODIFIER_KEYS = {
    "CTRL": VK_CONTROL,
    "ALT": VK_MENU,
    "SHIFT": VK_SHIFT,
}
NAMED_KEYS = {
    "SPACE": 0x20,
    "TAB": 0x09,
    "ESC": 0x1B,
    **{f"F{i}": 0x6F + i for i in range(1, 13)},
}

COLORS = {
    "bg": "#F4F6FA",
    "surface": "#FFFFFF",
    "surface2": "#F7F8FB",
    "text": "#182230",
    "muted": "#667085",
    "faint": "#98A2B3",
    "border": "#E1E6ED",
    "accent": "#5547E8",
    "accent_hover": "#4638D5",
    "accent_pale": "#F0EEFF",
    "green": "#0F8A6A",
    "green_pale": "#EAF8F3",
    "red": "#D92D20",
}


def key_down(vk: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


def parse_hotkey(value: str) -> tuple[tuple[int, ...], int] | None:
    parts = [part.strip().upper() for part in value.split("+") if part.strip()]
    if len(parts) < 2:
        return None
    modifiers = tuple(MODIFIER_KEYS[p] for p in parts[:-1] if p in MODIFIER_KEYS)
    if len(modifiers) != len(parts) - 1 or not modifiers:
        return None
    key_name = parts[-1]
    if len(key_name) == 1 and ("A" <= key_name <= "Z" or "0" <= key_name <= "9"):
        main_key = ord(key_name)
    else:
        main_key = NAMED_KEYS.get(key_name)
    if main_key is None:
        return None
    return modifiers, main_key


def hotkey_is_down(binding: tuple[tuple[int, ...], int] | None) -> bool:
    if not binding:
        return False
    modifiers, main_key = binding
    return all(key_down(vk) for vk in modifiers) and key_down(main_key)


def hotkey_display(value: str) -> str:
    return "  +  ".join(part.strip() for part in value.split("+"))


def hotkey_modifiers(binding: tuple[tuple[int, ...], int]) -> int:
    modifiers, _main_key = binding
    flags = MOD_NOREPEAT
    if VK_MENU in modifiers:
        flags |= MOD_ALT
    if VK_CONTROL in modifiers:
        flags |= MOD_CONTROL
    if VK_SHIFT in modifiers:
        flags |= MOD_SHIFT
    return flags


def resource_path(relative: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative


def application_icon() -> QIcon:
    candidates = [resource_path("assets/nowr-icon.png")]
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / "assets/nowr-icon.png")
    for candidate in candidates:
        if candidate.exists():
            return QIcon(str(candidate))
    pixmap = QPixmap(256, 256)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#26C6DA"))
    painter.drawRoundedRect(QRectF(76, 66, 150, 132), 40, 40)
    painter.setBrush(QColor("#5B4BE8"))
    painter.drawRoundedRect(QRectF(28, 28, 168, 168), 48, 48)
    painter.setBrush(QColor("#5B4BE8"))
    painter.drawPolygon(QPolygon([QPoint(52, 178), QPoint(38, 222), QPoint(92, 190)]))
    painter.setPen(QColor("#FFFFFF"))
    painter.setFont(QFont("Segoe UI", 88, QFont.Bold))
    painter.drawText(QRectF(38, 35, 148, 143), Qt.AlignCenter, "N")
    painter.end()
    return QIcon(pixmap)


def ensure_administrator() -> bool:
    if not getattr(sys, "frozen", False):
        return True
    if os.environ.get("NOWR_SKIP_ELEVATION") == "1":
        return True
    if PROGRAM_ROOT.name.lower().startswith("dist-"):
        return True
    try:
        if ctypes.windll.shell32.IsUserAnAdmin():
            return True
        parameters = subprocess.list2cmdline(sys.argv[1:])
        result = ctypes.windll.shell32.ShellExecuteW(
            None,
            "runas",
            sys.executable,
            parameters,
            str(PROGRAM_ROOT),
            1,
        )
        return result <= 32
    except OSError:
        return True


def tap_ctrl_c() -> None:
    user32.keybd_event(VK_CONTROL, 0, 0, 0)
    user32.keybd_event(ord("C"), 0, 0, 0)
    user32.keybd_event(ord("C"), 0, KEYEVENTF_KEYUP, 0)
    user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)


def cursor_position() -> tuple[int, int]:
    point = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(point))
    return point.x, point.y


def foreground_process_name() -> str:
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return ""
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(1024)
        buf = ctypes.create_unicode_buffer(size.value)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value).lower()
    finally:
        kernel32.CloseHandle(handle)
    return ""


def normalize_api_mode(value) -> str:
    return (
        value
        if value in API_MODES
        else API_MODE_CHAT_COMPLETIONS
    )


PROFILE_KEYS = (
    "api_base",
    "api_key",
    "model",
    "api_mode",
    "enable_thinking",
    "target_language",
    "temperature",
    "top_p",
    "prompt",
)


def bounded_int(value, default: int, minimum: int, maximum: int) -> int:
    try:
        return max(minimum, min(maximum, int(value)))
    except (TypeError, ValueError):
        return default


def normalize_config(raw: dict | None) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    config = {
        "auto_acrobat": bool(raw.get("auto_acrobat", DEFAULT_CONFIG["auto_acrobat"])),
        "auto_all_apps": bool(raw.get("auto_all_apps", DEFAULT_CONFIG["auto_all_apps"])),
        "preserve_clipboard": bool(
            raw.get("preserve_clipboard", DEFAULT_CONFIG["preserve_clipboard"])
        ),
        "launch_at_startup": bool(
            raw.get("launch_at_startup", DEFAULT_CONFIG["launch_at_startup"])
        ),
        "popup_width": bounded_int(
            raw.get("popup_width"),
            DEFAULT_CONFIG["popup_width"],
            500,
            1200,
        ),
        "popup_height": bounded_int(
            raw.get("popup_height"),
            DEFAULT_CONFIG["popup_height"],
            400,
            900,
        ),
        "popup_source_font_size": bounded_int(
            raw.get("popup_source_font_size"),
            DEFAULT_CONFIG["popup_source_font_size"],
            9,
            24,
        ),
        "popup_translation_font_size": bounded_int(
            raw.get("popup_translation_font_size"),
            DEFAULT_CONFIG["popup_translation_font_size"],
            9,
            24,
        ),
        "hotkey": str(raw.get("hotkey", DEFAULT_CONFIG["hotkey"])),
        "wordbook_hotkey": str(
            raw.get("wordbook_hotkey", DEFAULT_CONFIG["wordbook_hotkey"])
        ),
        "exit_hotkey": str(
            raw.get("exit_hotkey", DEFAULT_CONFIG["exit_hotkey"])
        ),
    }
    profiles = []
    for index, item in enumerate(raw.get("profiles", [])):
        if not isinstance(item, dict):
            continue
        profile = dict(DEFAULT_PROFILE)
        profile.update({key: item.get(key, profile[key]) for key in PROFILE_KEYS})
        profile["api_mode"] = normalize_api_mode(profile.get("api_mode"))
        profile["enable_thinking"] = profile.get("enable_thinking") is not False
        profile["id"] = str(item.get("id") or uuid.uuid4().hex)
        profile["name"] = str(item.get("name") or f"模型 {index + 1}").strip()
        profiles.append(profile)
    if not profiles:
        profile = dict(DEFAULT_PROFILE)
        for key in PROFILE_KEYS:
            if key in raw:
                profile[key] = raw[key]
        profile["api_mode"] = normalize_api_mode(profile.get("api_mode"))
        profile["enable_thinking"] = profile.get("enable_thinking") is not False
        profiles = [profile]
    active_id = str(raw.get("active_profile_id", profiles[0]["id"]))
    if not any(profile["id"] == active_id for profile in profiles):
        active_id = profiles[0]["id"]
    config["profiles"] = profiles
    config["active_profile_id"] = active_id
    active = next(profile for profile in profiles if profile["id"] == active_id)
    config.update({key: active[key] for key in PROFILE_KEYS})
    return config


def load_config() -> dict:
    sources = (
        CONFIG_PATH,
        LEGACY_APP_DIR / "config.json",
        LEGACY_CONFIG_PATH,
    )
    for source in sources:
        try:
            if source.exists():
                return normalize_config(json.loads(source.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            continue
    return normalize_config({})


def save_config(config: dict) -> bool:
    try:
        PROGRAM_ROOT.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(
            json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return True
    except OSError:
        return False


def run_scheduled_task_command(arguments: list[str]) -> subprocess.CompletedProcess:
    executable = (
        Path(os.environ.get("WINDIR", r"C:\Windows"))
        / "System32"
        / "schtasks.exe"
    )
    return subprocess.run(
        [str(executable), *arguments],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=20,
        creationflags=CREATE_NO_WINDOW,
        check=False,
    )


def startup_task_exists() -> bool:
    if not getattr(sys, "frozen", False):
        return False
    try:
        result = run_scheduled_task_command(
            ["/Query", "/TN", STARTUP_TASK_NAME]
        )
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def startup_task_matches_current_executable() -> bool:
    if not getattr(sys, "frozen", False):
        return False
    try:
        result = run_scheduled_task_command(
            ["/Query", "/TN", STARTUP_TASK_NAME, "/XML"]
        )
    except (OSError, subprocess.SubprocessError):
        return False
    if result.returncode != 0:
        return False
    task_xml = result.stdout.casefold()
    return (
        str(Path(sys.executable).resolve()).casefold() in task_xml
        and AUTOSTART_ARGUMENT.casefold() in task_xml
    )


def set_startup_task(enabled: bool) -> tuple[bool, str]:
    if not getattr(sys, "frozen", False):
        return False, "开机自启动只能在打包后的 EXE 中启用。"
    try:
        if enabled:
            command = subprocess.list2cmdline(
                [str(Path(sys.executable).resolve()), AUTOSTART_ARGUMENT]
            )
            result = run_scheduled_task_command(
                [
                    "/Create",
                    "/TN",
                    STARTUP_TASK_NAME,
                    "/TR",
                    command,
                    "/SC",
                    "ONLOGON",
                    "/RL",
                    "HIGHEST",
                    "/F",
                ]
            )
        else:
            if not startup_task_exists():
                return True, ""
            result = run_scheduled_task_command(
                ["/Delete", "/TN", STARTUP_TASK_NAME, "/F"]
            )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, str(exc)
    if result.returncode == 0:
        return True, ""
    message = (result.stderr or result.stdout or "Windows 任务计划操作失败").strip()
    return False, message[:500]


class WordbookStore:
    def __init__(self, directory: Path = WORDBOOK_DIR):
        self.directory = directory
        self.entries: list[dict] = []
        self.load()
        if not any(self.directory.glob("wordbook_*.csv")):
            self.save()

    def load(self):
        self.entries = []
        shard_files = sorted(self.directory.glob("wordbook_*.csv"))
        if shard_files:
            for path in shard_files:
                if len(self.entries) >= MAX_WORDBOOK_ENTRIES:
                    break
                self.entries.extend(
                    self.read_csv(path, MAX_WORDBOOK_ENTRIES - len(self.entries))
                )
            self.normalize_loaded_entries()
            return
        if LEGACY_ROOT_WORDBOOK_PATH.exists():
            self.entries = self.read_csv(
                LEGACY_ROOT_WORDBOOK_PATH, MAX_WORDBOOK_ENTRIES
            )
            self.normalize_loaded_entries()
            self.save()
            return
        legacy_candidates = (
            PROGRAM_ROOT / "wordbook.json",
            LEGACY_WORD_BOOK_PATH,
        )
        for legacy in legacy_candidates:
            if self.load_legacy_json(legacy):
                self.save()
                return

    def read_csv(self, path: Path, limit: int) -> list[dict]:
        loaded = []
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as stream:
                for row in csv.DictReader(stream):
                    if len(loaded) >= limit:
                        break
                    word = str(row.get("英文单词", "")).strip()[:1000]
                    translation = str(row.get("简体中文翻译", "")).strip()[:8000]
                    if not word or not translation:
                        continue
                    try:
                        count = max(1, int(row.get("添加次数", 1) or 1))
                    except (TypeError, ValueError):
                        count = 1
                    now = time.strftime("%Y-%m-%d %H:%M:%S")
                    loaded.append(
                        {
                            "word": word,
                            "translation": translation,
                            "count": count,
                            "first_added_at": str(
                                row.get("首次添加时间", "")
                                or row.get("添加时间", "")
                                or now
                            ),
                            "last_added_at": str(
                                row.get("最近添加时间", "")
                                or row.get("添加时间", "")
                                or now
                            ),
                        }
                    )
        except (OSError, ValueError, TypeError):
            return []
        return loaded

    def normalize_loaded_entries(self):
        aggregated: dict[str, dict] = {}
        for entry in self.entries:
            key = entry["word"].casefold()
            existing = aggregated.get(key)
            if existing:
                existing["count"] += int(entry.get("count", 1))
                existing["first_added_at"] = min(
                    existing["first_added_at"], entry["first_added_at"]
                )
                if entry["last_added_at"] >= existing["last_added_at"]:
                    existing["last_added_at"] = entry["last_added_at"]
            else:
                aggregated[key] = dict(entry)
        self.entries = sorted(
            aggregated.values(), key=lambda item: item["last_added_at"], reverse=True
        )[:MAX_WORDBOOK_ENTRIES]

    def load_legacy_json(self, path: Path) -> bool:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            return False
        if not isinstance(raw, list):
            return False
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        self.entries = []
        for item in raw[:MAX_WORDBOOK_ENTRIES]:
            if not isinstance(item, dict):
                continue
            word = str(item.get("word", "")).strip()[:1000]
            translation = str(item.get("translation", "")).strip()[:8000]
            if not word or not translation:
                continue
            added = str(item.get("added_at") or now)
            try:
                count = max(1, int(item.get("count", 1) or 1))
            except (TypeError, ValueError):
                count = 1
            self.entries.append(
                {
                    "word": word,
                    "translation": translation,
                    "count": count,
                    "first_added_at": str(item.get("first_added_at") or added),
                    "last_added_at": str(item.get("last_added_at") or added),
                }
            )
        self.normalize_loaded_entries()
        return bool(self.entries)

    def write_shard(self, path: Path, entries: list[dict]):
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=WORDBOOK_HEADERS)
            writer.writeheader()
            for entry in entries:
                writer.writerow(
                    {
                        "英文单词": entry["word"],
                        "简体中文翻译": entry["translation"],
                        "添加次数": int(entry.get("count", 1)),
                        "首次添加时间": entry.get("first_added_at", ""),
                        "最近添加时间": entry.get("last_added_at", ""),
                    }
                )

    def save(self) -> bool:
        temporary_paths: list[Path] = []
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            chunks = [
                self.entries[index : index + WORDS_PER_CSV]
                for index in range(0, len(self.entries), WORDS_PER_CSV)
            ] or [[]]
            destinations = [
                self.directory / f"wordbook_{index:03d}.csv"
                for index in range(1, len(chunks) + 1)
            ]
            for destination, chunk in zip(destinations, chunks):
                temporary = destination.with_suffix(".tmp")
                self.write_shard(temporary, chunk)
                temporary_paths.append(temporary)
            for temporary, destination in zip(temporary_paths, destinations):
                temporary.replace(destination)
            expected = {path.resolve() for path in destinations}
            for stale in self.directory.glob("wordbook_*.csv"):
                if stale.resolve() not in expected:
                    stale.unlink()
            return True
        except OSError:
            for temporary in temporary_paths:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError:
                    pass
            return False

    def add(self, word: str, translation: str) -> bool:
        word = " ".join(word.strip().split())[:1000]
        translation = translation.strip()[:8000]
        if not word:
            return False
        key = word.casefold()
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        existing = self.find(word)
        snapshot = [dict(item) for item in self.entries]
        if existing:
            existing["count"] = int(existing.get("count", 1)) + 1
            existing["last_added_at"] = now
            self.entries.remove(existing)
            self.entries.insert(0, existing)
        else:
            if (
                not translation
                or len(self.entries) >= MAX_WORDBOOK_ENTRIES
            ):
                return False
            self.entries.insert(
                0,
                {
                    "word": word,
                    "translation": translation,
                    "count": 1,
                    "first_added_at": now,
                    "last_added_at": now,
                },
            )
        if self.save():
            return True
        self.entries = snapshot
        return False

    def find(self, word: str) -> dict | None:
        key = " ".join(word.strip().split()).casefold()
        if not key:
            return None
        return next(
            (
                item
                for item in self.entries
                if item.get("word", "").casefold() == key
            ),
            None,
        )

    def remove_keys(self, keys: list[str]) -> bool:
        normalized = {key.casefold() for key in keys}
        self.entries = [
            entry
            for entry in self.entries
            if entry.get("word", "").casefold() not in normalized
        ]
        return self.save()

    def update_entry(
        self, original_word: str, new_word: str, new_translation: str
    ) -> bool:
        original_key = original_word.strip().casefold()
        normalized_word = " ".join(new_word.strip().split())[:1000]
        normalized_translation = new_translation.strip()[:8000]
        if not original_key or not normalized_word or not normalized_translation:
            return False
        original = next(
            (
                item
                for item in self.entries
                if item.get("word", "").casefold() == original_key
            ),
            None,
        )
        if original is None:
            return False
        snapshot = [dict(item) for item in self.entries]
        new_key = normalized_word.casefold()
        target = next(
            (
                item
                for item in self.entries
                if item is not original
                and item.get("word", "").casefold() == new_key
            ),
            None,
        )
        if target:
            target["word"] = normalized_word
            target["translation"] = normalized_translation
            target["count"] = int(target.get("count", 1)) + int(
                original.get("count", 1)
            )
            target["first_added_at"] = min(
                target.get("first_added_at", ""),
                original.get("first_added_at", ""),
            )
            target["last_added_at"] = max(
                target.get("last_added_at", ""),
                original.get("last_added_at", ""),
            )
            self.entries.remove(original)
            self.entries.remove(target)
            self.entries.insert(0, target)
        else:
            original["word"] = normalized_word
            original["translation"] = normalized_translation
        if self.save():
            return True
        self.entries = snapshot
        return False


WORDBOOK_HEADERS = [
    "英文单词",
    "简体中文翻译",
    "添加次数",
    "首次添加时间",
    "最近添加时间",
]


def entry_row(entry: dict) -> list:
    return [
        entry.get("word", ""),
        entry.get("translation", ""),
        int(entry.get("count", 1)),
        entry.get("first_added_at", ""),
        entry.get("last_added_at", ""),
    ]


def export_wordbook_csv(entries: list[dict], path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(WORDBOOK_HEADERS)
        writer.writerows(entry_row(entry) for entry in entries)


def excel_date_serial(value: str) -> float | None:
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        return (parsed - datetime(1899, 12, 30)).total_seconds() / 86400
    except (TypeError, ValueError):
        return None


def xlsx_cell(column: str, row: int, value, style: int = 0) -> str:
    reference = f"{column}{row}"
    style_attr = f' s="{style}"' if style else ""
    if isinstance(value, (int, float)):
        return f'<c r="{reference}"{style_attr}><v>{value}</v></c>'
    text = xml_escape(str(value))
    return (
        f'<c r="{reference}" t="inlineStr"{style_attr}>'
        f"<is><t>{text}</t></is></c>"
    )


def export_wordbook_xlsx(entries: list[dict], path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    header_cells = "".join(
        xlsx_cell(column, 1, header, 1)
        for column, header in zip("ABCDE", WORDBOOK_HEADERS)
    )
    rows.append(f'<row r="1" ht="28" customHeight="1">{header_cells}</row>')
    for row_number, entry in enumerate(entries, start=2):
        values = entry_row(entry)
        cells = [
            xlsx_cell("A", row_number, values[0]),
            xlsx_cell("B", row_number, values[1]),
            xlsx_cell("C", row_number, values[2], 3),
        ]
        for column, value in zip(("D", "E"), values[3:]):
            serial = excel_date_serial(value)
            cells.append(
                xlsx_cell(column, row_number, serial, 2)
                if serial is not None
                else xlsx_cell(column, row_number, value)
            )
        rows.append(
            f'<row r="{row_number}" ht="24" customHeight="1">'
            + "".join(cells)
            + "</row>"
        )
    last_row = max(1, len(entries) + 1)
    sheet_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <sheetViews><sheetView showGridLines="0" workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>
  <sheetFormatPr defaultRowHeight="20"/>
  <cols><col min="1" max="1" width="24" customWidth="1"/><col min="2" max="2" width="42" customWidth="1"/><col min="3" max="3" width="12" customWidth="1"/><col min="4" max="5" width="22" customWidth="1"/></cols>
  <sheetData>{''.join(rows)}</sheetData>
  <autoFilter ref="A1:E{last_row}"/>
</worksheet>"""
    styles_xml = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <numFmts count="1"><numFmt numFmtId="164" formatCode="yyyy-mm-dd hh:mm:ss"/></numFmts>
  <fonts count="2"><font><sz val="11"/><name val="Microsoft YaHei UI"/></font><font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Microsoft YaHei UI"/></font></fonts>
  <fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF5547E8"/><bgColor indexed="64"/></patternFill></fill></fills>
  <borders count="2"><border/><border><bottom style="thin"><color rgb="FFD9DEE8"/></bottom></border></borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="4"><xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1"/><xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment vertical="center"/></xf><xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"/><xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="right"/></xf></cellXfs>
  <cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""
    files = {
        "[Content_Types].xml": """<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/><Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/><Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/></Types>""",
        "_rels/.rels": """<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/><Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/></Relationships>""",
        "xl/workbook.xml": """<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="NoWr 单词本" sheetId="1" r:id="rId1"/></sheets></workbook>""",
        "xl/_rels/workbook.xml.rels": """<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>""",
        "xl/worksheets/sheet1.xml": sheet_xml,
        "xl/styles.xml": styles_xml,
        "docProps/core.xml": """<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>NoWr-Translate 单词本</dc:title><dc:creator>NoWr-Translate</dc:creator></cp:coreProperties>""",
        "docProps/app.xml": """<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"><Application>NoWr-Translate</Application></Properties>""",
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)


def export_wordbook_pdf(entries: list[dict], path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = QPdfWriter(str(path))
    writer.setPageSize(QPageSize(QPageSize.A4))
    writer.setPageOrientation(QPageLayout.Landscape)
    writer.setResolution(96)
    writer.setTitle("NoWr-Translate 单词本")
    painter = QPainter(writer)
    page = writer.pageLayout().paintRectPixels(writer.resolution())
    margin = 34
    widths = [190, 300, 72, 150, 150]
    row_height = 34
    x_positions = [margin]
    for width in widths[:-1]:
        x_positions.append(x_positions[-1] + width)

    def page_header(page_number: int):
        painter.setPen(QColor("#182230"))
        painter.setFont(QFont("Microsoft YaHei UI", 18, QFont.Bold))
        painter.drawText(margin, margin + 24, "NoWr-Translate 单词本")
        painter.setFont(QFont("Microsoft YaHei UI", 9))
        painter.setPen(QColor("#667085"))
        painter.drawText(
            margin,
            margin + 46,
            f"共 {len(entries)} 个词条 · 导出时间 {datetime.now():%Y-%m-%d %H:%M} · 第 {page_number} 页",
        )
        y = margin + 62
        painter.fillRect(
            QRectF(margin, y, sum(widths), row_height), QColor("#5547E8")
        )
        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(QFont("Microsoft YaHei UI", 9, QFont.Bold))
        for index, header in enumerate(WORDBOOK_HEADERS):
            painter.drawText(
                QRectF(x_positions[index] + 7, y, widths[index] - 14, row_height),
                Qt.AlignVCenter | Qt.AlignLeft,
                header,
            )
        return y + row_height

    page_number = 1
    y = page_header(page_number)
    painter.setFont(QFont("Microsoft YaHei UI", 9))
    for index, entry in enumerate(entries):
        height = max(row_height, 46 if len(entry.get("translation", "")) > 30 else row_height)
        if y + height > page.bottom() - margin:
            writer.newPage()
            page_number += 1
            y = page_header(page_number)
        if index % 2:
            painter.fillRect(
                QRectF(margin, y, sum(widths), height), QColor("#F7F8FB")
            )
        painter.setPen(QPen(QColor("#DDE2EA"), 1))
        painter.drawLine(margin, y + height, margin + sum(widths), y + height)
        painter.setPen(QColor("#182230"))
        values = entry_row(entry)
        for column, value in enumerate(values):
            alignment = Qt.AlignCenter if column == 2 else Qt.AlignLeft
            painter.drawText(
                QRectF(
                    x_positions[column] + 7,
                    y + 3,
                    widths[column] - 14,
                    height - 6,
                ),
                Qt.AlignVCenter | alignment | Qt.TextWordWrap,
                str(value),
            )
        y += height
    painter.end()


def endpoint(base: str, path: str) -> str:
    base = base.strip().rstrip("/")
    if base.endswith(path):
        return base
    if (
        path in ("/chat/completions", "/completions")
        and ":11434" in base
        and not base.endswith("/v1")
    ):
        base += "/v1"
    return base + path


def api_mode_path(config: dict) -> str:
    mode = normalize_api_mode(config.get("api_mode"))
    if mode == API_MODE_CHAT_COMPLETIONS:
        return "/chat/completions"
    return "/completions"


def api_endpoint(config: dict) -> str:
    return endpoint(
        str(config.get("api_base", "")),
        api_mode_path(config),
    )


def connection_probe_text(config: dict) -> str:
    return build_user_prompt(config, "")


def build_user_prompt(config: dict, text: str) -> str:
    # Only the user-entered prompt may become model-facing text. The program
    # never synthesizes a system prompt, reinforcement wrapper, dictionary
    # prompt, or official translation template.
    prompt_template = str(config.get("prompt") or "")[:MAX_PROMPT_CHARS]
    prompt_template = (
        prompt_template.replace("\\r\\n", "\n")
        .replace("\\n", "\n")
        .replace("\\r", "\n")
    )
    target_language = str(
        config.get("target_language") or DEFAULT_PROFILE["target_language"]
    )
    prompt_template = prompt_template.replace(
        "{target_language}", target_language
    )
    selected_text = str(text)
    if "{text}" in prompt_template:
        return prompt_template.replace("{text}", selected_text)
    if prompt_template:
        return f"{prompt_template}\n{selected_text}"
    return selected_text


def build_chat_payload(
    config: dict, text: str, prebuilt_prompt: str | None = None
) -> dict:
    content = (
        prebuilt_prompt
        if prebuilt_prompt is not None
        else build_user_prompt(config, text)
    )
    payload = {
        "model": config["model"],
        "messages": [
            {
                "role": "user",
                "content": content,
            }
        ],
        "temperature": float(config.get("temperature", 0.2)),
        "top_p": float(config.get("top_p", 0.9)),
        "stream": False,
    }
    if config.get("enable_thinking", True) is False:
        payload["reasoning_effort"] = "none"
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    return payload


def build_completion_payload(
    config: dict, text: str, prebuilt_prompt: str | None = None
) -> dict:
    prompt = (
        prebuilt_prompt
        if prebuilt_prompt is not None
        else build_user_prompt(config, text)
    )
    return {
        "model": config["model"],
        "prompt": prompt,
        "temperature": 0.0,
        "top_k": 1,
        "max_tokens": 512,
        "stream": False,
    }


def build_api_payload(
    config: dict, text: str, prebuilt_prompt: str | None = None
) -> dict:
    if normalize_api_mode(config.get("api_mode")) == API_MODE_CHAT_COMPLETIONS:
        return build_chat_payload(
            config, text, prebuilt_prompt=prebuilt_prompt
        )
    return build_completion_payload(
        config, text, prebuilt_prompt=prebuilt_prompt
    )


def build_wordbook_request_config(config: dict) -> dict:
    # Alt+C uses the same user-entered prompt as normal translation. Copy the
    # saved profile so the request cannot mutate saved state, and do not inject
    # a hidden dictionary prompt or force a different API mode.
    return dict(config)


def incompatible_response_error(data, detail: str = "缺少可用的 choices 结果") -> RuntimeError:
    try:
        preview = json.dumps(data, ensure_ascii=False)[:400]
    except (TypeError, ValueError):
        preview = str(data)[:400]
    return RuntimeError(
        f"接口响应格式不兼容：{detail}。响应前 400 字符：{preview}"
    )


def extract_chat_text(data, allow_empty_response: bool = False) -> str:
    try:
        text = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise incompatible_response_error(
            data,
            "choices[0].message.content 缺失或类型错误",
        ) from exc
    if not isinstance(text, str):
        raise incompatible_response_error(
            data,
            "choices[0].message.content 为空或格式错误",
        )
    if not text.strip():
        if allow_empty_response:
            return ""
        raise incompatible_response_error(
            data,
            "choices[0].message.content 为空或格式错误",
        )
    return text.strip()


def extract_completion_text(data, allow_empty_response: bool = False) -> str:
    try:
        text = data["choices"][0]["text"]
    except (KeyError, IndexError, TypeError) as exc:
        raise incompatible_response_error(
            data,
            "choices[0].text 缺失或类型错误",
        ) from exc
    if not isinstance(text, str):
        raise incompatible_response_error(
            data,
            "choices[0].text 为空或格式错误",
        )
    if not text.strip():
        if allow_empty_response:
            return ""
        raise incompatible_response_error(
            data,
            "choices[0].text 为空或格式错误",
        )
    return text.strip()


def extract_api_text(
    config: dict, data, allow_empty_response: bool = False
) -> str:
    if normalize_api_mode(config.get("api_mode")) == API_MODE_CHAT_COMPLETIONS:
        return extract_chat_text(
            data, allow_empty_response=allow_empty_response
        )
    return extract_completion_text(
        data, allow_empty_response=allow_empty_response
    )


def api_request(
    config: dict,
    text: str,
    timeout: int = 90,
    prebuilt_prompt: str | None = None,
    allow_empty_response: bool = False,
) -> str:
    mode = normalize_api_mode(config.get("api_mode"))
    url = api_endpoint(config)
    payload = build_api_payload(
        config, text, prebuilt_prompt=prebuilt_prompt
    )
    headers = {"Content-Type": "application/json"}
    if config.get("api_key"):
        headers["Authorization"] = f"Bearer {config['api_key']}"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(MAX_API_RESPONSE_BYTES + 1)
            if len(raw) > MAX_API_RESPONSE_BYTES:
                raise RuntimeError("模型响应超过 16 MB，已停止读取以保护内存。")
            try:
                data = json.loads(raw.decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                preview = raw.decode("utf-8", errors="replace")[:400]
                raise RuntimeError(
                    f"模型响应不是有效 JSON：{preview}"
                ) from exc
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"模型接口返回 HTTP {exc.code}：{body[:300]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"无法连接本地模型：{exc.reason}") from exc
    if mode == API_MODE_CHAT_COMPLETIONS:
        return extract_chat_text(
            data, allow_empty_response=allow_empty_response
        )
    return extract_completion_text(
        data, allow_empty_response=allow_empty_response
    )


class Bridge(QObject):
    completed = Signal(object)
    exit_requested = Signal()


class ToggleSwitch(QWidget):
    changed = Signal(bool)

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self._checked = bool(checked)
        self.setFixedSize(46, 26)
        self.setCursor(Qt.PointingHandCursor)

    def isChecked(self):
        return self._checked

    def setChecked(self, checked):
        self._checked = bool(checked)
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._checked = not self._checked
            self.changed.emit(self._checked)
            self.update()
        super().mousePressEvent(event)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(COLORS["accent"] if self._checked else "#C9D1DD"))
        painter.drawRoundedRect(0, 1, 46, 24, 12, 12)
        painter.setBrush(QColor("white"))
        x = 23 if self._checked else 3
        painter.drawEllipse(x, 4, 18, 18)


def make_button(text: str, primary=False) -> QPushButton:
    button = QPushButton(text)
    button.setCursor(Qt.PointingHandCursor)
    button.setMinimumHeight(40)
    button.setProperty("kind", "primary" if primary else "secondary")
    return button


def add_shadow(widget: QWidget, blur=28, y=8, alpha=28):
    shadow = QGraphicsDropShadowEffect(widget)
    shadow.setBlurRadius(blur)
    shadow.setOffset(0, y)
    shadow.setColor(QColor(30, 41, 59, alpha))
    widget.setGraphicsEffect(shadow)


class HotkeyDialog(QDialog):
    def __init__(self, current: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("设置翻译快捷键")
        self.setModal(True)
        self.setFixedWidth(430)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(12)

        title = QLabel("自定义全局快捷键")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)
        hint = QLabel("请按下一个组合键。支持 Ctrl / Alt / Shift 与字母、数字或 F1–F12。")
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        layout.addWidget(hint)

        self.editor = QKeySequenceEdit(QKeySequence(current))
        self.editor.setMaximumSequenceLength(1)
        self.editor.setMinimumHeight(46)
        layout.addWidget(self.editor)
        warning = QLabel("为避免误触，必须至少包含一个修饰键。")
        warning.setObjectName("muted")
        layout.addWidget(warning)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("保存快捷键")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def validate_and_accept(self):
        value = self.hotkey()
        if not parse_hotkey(value):
            QMessageBox.warning(
                self,
                "快捷键不可用",
                "请选择“修饰键 + 字母/数字/F1–F12”，例如 Alt+D 或 Ctrl+Shift+K。",
            )
            return
        self.accept()

    def hotkey(self):
        return self.editor.keySequence().toString(QKeySequence.PortableText)


class AdvancedSettingsDialog(QDialog):
    def __init__(self, config: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("提示词与采样参数")
        self.setModal(True)
        self.resize(620, 680)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 24)
        layout.setSpacing(12)

        title = QLabel("提示词与采样参数")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)
        help_text = QLabel(
            "提示词由用户自行填写；可用 {text} 插入选中文本，"
            "{target_language} 插入目标语言；留空则只发送原文。"
            "Chat Completions 与 Completions 模式都只发送这份用户提示词，"
            "程序不会自动补充系统提示词或官方翻译模板。"
        )
        help_text.setObjectName("muted")
        help_text.setWordWrap(True)
        layout.addWidget(help_text)

        prompt_label = QLabel("提示词（由用户完整填写）")
        prompt_label.setObjectName("fieldLabel")
        layout.addWidget(prompt_label)
        self.prompt_edit = QTextEdit(config.get("prompt", ""))
        self.prompt_edit.setObjectName("promptEditor")
        self.prompt_edit.setMinimumHeight(230)
        layout.addWidget(self.prompt_edit, 1)

        params = QHBoxLayout()
        temp_box = QVBoxLayout()
        temp_label = QLabel("Temperature")
        temp_label.setObjectName("fieldLabel")
        temp_box.addWidget(temp_label)
        self.temperature = QDoubleSpinBox()
        self.temperature.setRange(0.0, 2.0)
        self.temperature.setSingleStep(0.05)
        self.temperature.setDecimals(2)
        self.temperature.setValue(float(config.get("temperature", 0.2)))
        self.temperature.setMinimumHeight(40)
        temp_box.addWidget(self.temperature)
        temp_help = QLabel("越低越稳定，越高越灵活")
        temp_help.setObjectName("muted")
        temp_box.addWidget(temp_help)
        params.addLayout(temp_box, 1)

        params.addSpacing(18)
        top_p_box = QVBoxLayout()
        top_p_label = QLabel("Top-P")
        top_p_label.setObjectName("fieldLabel")
        top_p_box.addWidget(top_p_label)
        self.top_p = QDoubleSpinBox()
        self.top_p.setRange(0.0, 1.0)
        self.top_p.setSingleStep(0.05)
        self.top_p.setDecimals(2)
        self.top_p.setValue(float(config.get("top_p", 0.9)))
        self.top_p.setMinimumHeight(40)
        top_p_box.addWidget(self.top_p)
        top_p_help = QLabel("控制候选词的概率范围")
        top_p_help.setObjectName("muted")
        top_p_box.addWidget(top_p_help)
        params.addLayout(top_p_box, 1)
        layout.addLayout(params)

        thinking_row = QWidget()
        thinking_layout = QHBoxLayout(thinking_row)
        thinking_layout.setContentsMargins(0, 0, 0, 0)
        thinking_copy = QVBoxLayout()
        thinking_copy.setSpacing(2)
        thinking_title = QLabel("开启思考")
        thinking_title.setObjectName("toggleTitle")
        thinking_copy.addWidget(thinking_title)
        thinking_help = QLabel(
            "开启时跟随模型/服务默认；关闭时仅在 Chat Completions 请求中发送"
            "非思考参数，是否生效取决于服务端支持。"
        )
        thinking_help.setObjectName("muted")
        thinking_help.setWordWrap(True)
        thinking_copy.addWidget(thinking_help)
        thinking_layout.addLayout(thinking_copy, 1)
        self.enable_thinking = ToggleSwitch(
            config.get("enable_thinking", True) is not False
        )
        thinking_layout.addWidget(self.enable_thinking)
        layout.addWidget(thinking_row)

        buttons_row = QHBoxLayout()
        reset = make_button("恢复默认")
        reset.clicked.connect(self.reset_defaults)
        buttons_row.addWidget(reset)
        buttons_row.addStretch()
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("应用设置")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        buttons_row.addWidget(buttons)
        layout.addLayout(buttons_row)

    def reset_defaults(self):
        self.prompt_edit.setPlainText("")
        self.temperature.setValue(DEFAULT_PROFILE["temperature"])
        self.top_p.setValue(DEFAULT_PROFILE["top_p"])
        self.enable_thinking.setChecked(DEFAULT_PROFILE["enable_thinking"])

    def validate_and_accept(self):
        self.accept()

    def values(self):
        return {
            "prompt": self.prompt_edit.toPlainText(),
            "temperature": self.temperature.value(),
            "top_p": self.top_p.value(),
            "enable_thinking": self.enable_thinking.isChecked(),
        }


class WordEntryDialog(QDialog):
    def __init__(self, entry: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("编辑单词本词条")
        self.setModal(True)
        self.resize(560, 360)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 24)
        layout.setSpacing(11)

        title = QLabel("编辑英文原文与中文翻译")
        title.setObjectName("sectionTitle")
        layout.addWidget(title)
        hint = QLabel("修改会保留原有计数和添加日期；若英文与现有词条相同，将自动合并计数。")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        word_label = QLabel("英文原文")
        word_label.setObjectName("fieldLabel")
        layout.addWidget(word_label)
        self.word_edit = QLineEdit(str(entry.get("word", "")))
        self.word_edit.setMinimumHeight(42)
        self.word_edit.setMaxLength(1000)
        layout.addWidget(self.word_edit)

        translation_label = QLabel("简体中文翻译")
        translation_label.setObjectName("fieldLabel")
        layout.addWidget(translation_label)
        self.translation_edit = QTextEdit(str(entry.get("translation", "")))
        self.translation_edit.setMinimumHeight(120)
        layout.addWidget(self.translation_edit, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("保存修改")
        buttons.button(QDialogButtonBox.Cancel).setText("取消")
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.word_edit.selectAll()
        self.word_edit.setFocus()

    def validate_and_accept(self):
        if not self.word().strip():
            QMessageBox.warning(self, "英文原文不能为空", "请输入需要保存的英文原文。")
            return
        if not self.translation().strip():
            QMessageBox.warning(self, "中文翻译不能为空", "请输入对应的简体中文翻译。")
            return
        self.accept()

    def word(self) -> str:
        return self.word_edit.text().strip()

    def translation(self) -> str:
        return self.translation_edit.toPlainText().strip()


class WordbookDialog(QDialog):
    def __init__(self, store: WordbookStore, parent=None):
        super().__init__(parent)
        self.store = store
        self.filtered_entries: list[dict] = []
        self.setWindowTitle(f"单词本 · {len(store.entries)} 个词条")
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.resize(1080, 660)
        self.setMinimumSize(900, 560)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("我的单词本")
        title.setObjectName("sectionTitle")
        title_box.addWidget(title)
        wordbook_hotkey = (
            parent.config.get("wordbook_hotkey", "Alt+C")
            if parent and hasattr(parent, "config")
            else "Alt+C"
        )
        subtitle = QLabel(
            f"按 {wordbook_hotkey} 可将当前选词翻译为简体中文并加入这里"
        )
        subtitle.setObjectName("muted")
        title_box.addWidget(subtitle)
        header.addLayout(title_box)
        header.addStretch()
        self.count_label = QLabel()
        self.count_label.setObjectName("version")
        header.addWidget(self.count_label)
        layout.addLayout(header)

        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索英文单词或中文翻译…")
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumHeight(38)
        self.search.textChanged.connect(self.refresh)
        filters.addWidget(self.search, 2)

        self.letter_filter = QComboBox()
        self.letter_filter.addItem("全部首字母", "")
        for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            self.letter_filter.addItem(letter, letter)
        self.letter_filter.addItem("数字与其他", "#")
        self.letter_filter.currentIndexChanged.connect(self.refresh)
        filters.addWidget(self.letter_filter)

        self.date_filter = QComboBox()
        self.date_filter.addItem("全部日期", "all")
        self.date_filter.addItem("今天", "today")
        self.date_filter.addItem("最近 7 天", "7d")
        self.date_filter.addItem("最近 30 天", "30d")
        self.date_filter.addItem("今年", "year")
        self.date_filter.currentIndexChanged.connect(self.refresh)
        filters.addWidget(self.date_filter)

        self.sort_by = QComboBox()
        self.sort_by.addItem("最近添加", "last_desc")
        self.sort_by.addItem("最早添加", "first_asc")
        self.sort_by.addItem("首字母 A → Z", "word_asc")
        self.sort_by.addItem("首字母 Z → A", "word_desc")
        self.sort_by.addItem("计数 高 → 低", "count_desc")
        self.sort_by.addItem("计数 低 → 高", "count_asc")
        self.sort_by.currentIndexChanged.connect(self.refresh)
        filters.addWidget(self.sort_by)
        layout.addLayout(filters)

        self.table = QTableWidget()
        self.table.setObjectName("wordbookTable")
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(WORDBOOK_HEADERS)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            3, QHeaderView.ResizeToContents
        )
        self.table.horizontalHeader().setSectionResizeMode(
            4, QHeaderView.ResizeToContents
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.cellDoubleClicked.connect(
            lambda _row, _column: self.edit_selected()
        )
        layout.addWidget(self.table, 1)

        actions = QHBoxLayout()
        copy_button = make_button("复制所选")
        copy_button.clicked.connect(self.copy_selected)
        actions.addWidget(copy_button)
        edit_button = make_button("编辑词条")
        edit_button.clicked.connect(self.edit_selected)
        actions.addWidget(edit_button)
        delete_button = make_button("删除词条")
        delete_button.setObjectName("dangerButton")
        delete_button.clicked.connect(self.delete_selected)
        actions.addWidget(delete_button)
        actions.addStretch()
        export_button = make_button("导出当前结果", primary=True)
        export_button.clicked.connect(self.export_entries)
        actions.addWidget(export_button)
        close_button = make_button("关闭", primary=True)
        close_button.clicked.connect(self.close)
        actions.addWidget(close_button)
        layout.addLayout(actions)
        self.refresh()

    def matches_date(self, entry: dict) -> bool:
        mode = self.date_filter.currentData()
        if mode == "all":
            return True
        try:
            added = datetime.strptime(
                entry.get("last_added_at", ""), "%Y-%m-%d %H:%M:%S"
            )
        except (TypeError, ValueError):
            return False
        now = datetime.now()
        if mode == "today":
            return added.date() == now.date()
        if mode == "7d":
            return added >= now - timedelta(days=7)
        if mode == "30d":
            return added >= now - timedelta(days=30)
        if mode == "year":
            return added.year == now.year
        return True

    def current_entries(self) -> list[dict]:
        query = self.search.text().strip().casefold()
        letter = self.letter_filter.currentData()
        entries = []
        for entry in self.store.entries:
            word = entry.get("word", "")
            translation = entry.get("translation", "")
            if (
                query
                and query not in word.casefold()
                and query not in translation.casefold()
            ):
                continue
            initial = word[:1].upper()
            if letter == "#" and initial in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
                continue
            if letter and letter != "#" and initial != letter:
                continue
            if not self.matches_date(entry):
                continue
            entries.append(entry)
        mode = self.sort_by.currentData()
        if mode == "word_asc":
            entries.sort(key=lambda item: item.get("word", "").casefold())
        elif mode == "word_desc":
            entries.sort(
                key=lambda item: item.get("word", "").casefold(), reverse=True
            )
        elif mode == "count_desc":
            entries.sort(key=lambda item: int(item.get("count", 1)), reverse=True)
        elif mode == "count_asc":
            entries.sort(key=lambda item: int(item.get("count", 1)))
        elif mode == "first_asc":
            entries.sort(key=lambda item: item.get("first_added_at", ""))
        else:
            entries.sort(
                key=lambda item: item.get("last_added_at", ""), reverse=True
            )
        return entries

    def refresh(self):
        self.filtered_entries = self.current_entries()
        self.table.setRowCount(len(self.filtered_entries))
        for row, entry in enumerate(self.filtered_entries):
            word_item = QTableWidgetItem(entry["word"])
            word_item.setData(Qt.UserRole, entry["word"].casefold())
            self.table.setItem(row, 0, word_item)
            self.table.setItem(row, 1, QTableWidgetItem(entry["translation"]))
            count_item = QTableWidgetItem(str(int(entry.get("count", 1))))
            count_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 2, count_item)
            self.table.setItem(
                row, 3, QTableWidgetItem(entry.get("first_added_at", ""))
            )
            self.table.setItem(
                row, 4, QTableWidgetItem(entry.get("last_added_at", ""))
            )
            self.table.setRowHeight(row, 40)
        total_count = sum(int(entry.get("count", 1)) for entry in self.store.entries)
        self.count_label.setText(
            f"显示 {len(self.filtered_entries)} / {len(self.store.entries)} 个词条"
            f" · 累计 {total_count} 次"
        )
        self.setWindowTitle(f"单词本 · {len(self.store.entries)} 个词条")

    def selected_rows(self):
        return sorted({index.row() for index in self.table.selectedIndexes()})

    def copy_selected(self):
        rows = self.selected_rows()
        if not rows:
            return
        text = "\n".join(
            f"{self.filtered_entries[row]['word']}\t"
            f"{self.filtered_entries[row]['translation']}"
            for row in rows
        )
        QApplication.clipboard().setText(text)

    def edit_selected(self):
        rows = self.selected_rows()
        if not rows:
            QMessageBox.information(self, "编辑词条", "请先选择一个需要编辑的词条。")
            return
        if len(rows) != 1:
            QMessageBox.information(self, "编辑词条", "一次只能编辑一个词条。")
            return
        entry = self.filtered_entries[rows[0]]
        original_word = entry["word"]
        dialog = WordEntryDialog(entry, self)
        if dialog.exec() != QDialog.Accepted:
            return
        if not self.store.update_entry(
            original_word, dialog.word(), dialog.translation()
        ):
            QMessageBox.warning(
                self,
                "保存失败",
                "未能保存修改。请检查英文、翻译内容以及单词本文件是否可写。",
            )
            return
        self.refresh()
        if self.parent() and hasattr(self.parent(), "update_wordbook_count"):
            self.parent().update_wordbook_count()

    def delete_selected(self):
        rows = self.selected_rows()
        if not rows:
            return
        answer = QMessageBox.question(
            self,
            "删除词条",
            f"确定删除选中的 {len(rows)} 个词条吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        keys = [self.filtered_entries[row]["word"] for row in rows]
        if not self.store.remove_keys(keys):
            QMessageBox.warning(self, "保存失败", "单词本文件当前不可写。")
        self.refresh()
        if self.parent() and hasattr(self.parent(), "update_wordbook_count"):
            self.parent().update_wordbook_count()

    def export_entries(self):
        EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        default_path = EXPORT_DIR / f"NoWr-Translate-单词本-{datetime.now():%Y%m%d}.pdf"
        path_text, selected_filter = QFileDialog.getSaveFileName(
            self,
            "导出单词本",
            str(default_path),
            "PDF 文档 (*.pdf);;Excel 工作簿 (*.xlsx);;CSV 表格 (*.csv)",
            "PDF 文档 (*.pdf)",
        )
        if not path_text:
            return
        path = Path(path_text)
        if not path.suffix:
            if "Excel" in selected_filter:
                path = path.with_suffix(".xlsx")
            elif "CSV" in selected_filter:
                path = path.with_suffix(".csv")
            else:
                path = path.with_suffix(".pdf")
        try:
            if path.suffix.lower() == ".xlsx":
                export_wordbook_xlsx(self.filtered_entries, path)
            elif path.suffix.lower() == ".csv":
                export_wordbook_csv(self.filtered_entries, path)
            elif path.suffix.lower() == ".pdf":
                export_wordbook_pdf(self.filtered_entries, path)
            else:
                raise ValueError("仅支持 PDF、XLSX 和 CSV 格式。")
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "导出失败", str(exc))
            return
        QMessageBox.information(
            self,
            "导出成功",
            f"已导出 {len(self.filtered_entries)} 个词条：\n{path}",
        )


class SelectionErrorFlash(QLabel):
    def __init__(self, shortcut: str, position: tuple[int, int]):
        super().__init__(f"未识别到文本  ·  请先选中文字再按 {shortcut}")
        self.setWindowFlags(
            Qt.ToolTip
            | Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.setStyleSheet(
            "QLabel { color: white; background: #D92D20; border: 2px solid #FFB4AB;"
            " border-radius: 10px; padding: 11px 16px; font-weight: 700; }"
        )
        self.adjustSize()
        self.move(position[0] + 14, position[1] + 18)
        self.flashes_left = 5
        self.flash_timer = QTimer(self)
        self.flash_timer.setInterval(115)
        self.flash_timer.timeout.connect(self.tick)

    def start(self):
        self.show()
        self.flash_timer.start()

    def tick(self):
        self.setVisible(not self.isVisible())
        self.flashes_left -= 1
        if self.flashes_left <= 0:
            self.flash_timer.stop()
            self.close()


class PopupTitleBar(QFrame):
    def __init__(self, popup: "TranslationPopup"):
        super().__init__(popup)
        self.popup = popup
        self.drag_offset: QPoint | None = None
        self.setObjectName("popupTitleBar")
        self.setCursor(Qt.OpenHandCursor)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.drag_offset = (
                event.globalPosition().toPoint()
                - self.popup.frameGeometry().topLeft()
            )
            self.setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.popup.move(event.globalPosition().toPoint() - self.drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self.drag_offset is not None:
            self.drag_offset = None
            self.setCursor(Qt.OpenHandCursor)
            self.popup.persist_preferences()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class TranslationPopup(QDialog):
    FONT_SIZES = (9, 10, 11, 12, 13, 14, 16, 18, 20, 22, 24)
    RESIZE_MARGIN = 12

    def __init__(
        self,
        app: "MainWindow",
        original: str,
        show_model_controls: bool = True,
    ):
        super().__init__(app)
        self.app = app
        self.original_text = original
        self.result_text = ""
        self.show_model_controls = show_model_controls
        self.profile_selector: QComboBox | None = None
        self.current_model_label: QLabel | None = None
        self._positioned = False
        self._resize_edges: tuple[bool, bool, bool, bool] | None = None
        self._resize_origin = QPoint()
        self._resize_geometry = QRect()
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.setMouseTracking(True)
        self.setMinimumSize(500, 400)
        self.resize(
            int(app.config.get("popup_width", 620)),
            int(app.config.get("popup_height", 500)),
        )

        shell = QFrame()
        shell.setObjectName("popupShell")
        add_shadow(shell, 32, 8, 60)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        outer.addWidget(shell)
        layout = QVBoxLayout(shell)
        layout.setContentsMargins(20, 16, 20, 18)
        layout.setSpacing(10)

        title_bar = PopupTitleBar(self)
        top = QHBoxLayout(title_bar)
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(8)
        brand = QLabel()
        brand.setAlignment(Qt.AlignCenter)
        brand.setFixedSize(28, 28)
        brand.setPixmap(app.app_icon.pixmap(28, 28))
        brand.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        top.addWidget(brand)
        name = QLabel("NoWr-Translate")
        name.setObjectName("popupBrand")
        name.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        top.addWidget(name)
        self.status = QLabel("本地模型翻译中…")
        self.status.setObjectName("muted")
        self.status.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        top.addWidget(self.status)
        top.addStretch()
        close_btn = QPushButton("×")
        close_btn.setObjectName("iconButton")
        close_btn.setFixedSize(30, 30)
        close_btn.clicked.connect(self.close)
        top.addWidget(close_btn)
        layout.addWidget(title_bar)

        if show_model_controls:
            controls = QFrame()
            controls.setObjectName("popupControls")
            controls_layout = QVBoxLayout(controls)
            controls_layout.setContentsMargins(12, 9, 12, 9)
            controls_layout.setSpacing(7)

            model_row = QHBoxLayout()
            model_row.setSpacing(8)
            model_label = QLabel("模型配置")
            model_label.setObjectName("fieldLabel")
            model_row.addWidget(model_label)
            self.profile_selector = QComboBox()
            self.profile_selector.setMinimumHeight(34)
            self.profile_selector.setMinimumWidth(180)
            for profile in app.config["profiles"]:
                self.profile_selector.addItem(profile["name"], profile["id"])
            active_index = self.profile_selector.findData(app.active_profile_id)
            self.profile_selector.setCurrentIndex(max(0, active_index))
            model_row.addWidget(self.profile_selector, 1)
            controls_layout.addLayout(model_row)

            self.current_model_label = QLabel()
            self.current_model_label.setObjectName("popupModelInfo")
            self.current_model_label.setWordWrap(True)
            controls_layout.addWidget(self.current_model_label)

            font_row = QHBoxLayout()
            font_row.setSpacing(7)
            source_size_label = QLabel("原文字号")
            source_size_label.setObjectName("fieldLabel")
            font_row.addWidget(source_size_label)
            self.source_font_selector = self.create_font_selector(
                int(app.config.get("popup_source_font_size", 10))
            )
            font_row.addWidget(self.source_font_selector)
            font_row.addSpacing(10)
            result_size_label = QLabel("译文字号")
            result_size_label.setObjectName("fieldLabel")
            font_row.addWidget(result_size_label)
            self.translation_font_selector = self.create_font_selector(
                int(app.config.get("popup_translation_font_size", 12))
            )
            font_row.addWidget(self.translation_font_selector)
            font_row.addStretch()
            font_hint = QLabel("切换模型后自动重新翻译")
            font_hint.setObjectName("muted")
            font_row.addWidget(font_hint)
            controls_layout.addLayout(font_row)
            layout.addWidget(controls)

        self.source = QTextEdit(original)
        self.source.setReadOnly(True)
        self.source.setObjectName("sourceText")
        self.source.setMinimumHeight(64)
        self.source.setMaximumHeight(96)
        layout.addWidget(self.source)
        divider = QFrame()
        divider.setFrameShape(QFrame.HLine)
        divider.setObjectName("divider")
        layout.addWidget(divider)
        self.result = QTextEdit("正在等待模型响应…")
        self.result.setReadOnly(True)
        self.result.setObjectName("resultText")
        self.result.setMinimumHeight(160)
        layout.addWidget(self.result, 1)

        bottom = QHBoxLayout()
        hint = QLabel(
            f"Esc 关闭浮窗  ·  {app.config['exit_hotkey']} 退出程序  ·  "
            f"{app.config['hotkey']} 再次取词"
        )
        hint.setObjectName("muted")
        bottom.addWidget(hint)
        bottom.addStretch()
        self.copy_button = make_button("复制译文")
        self.copy_button.setFixedHeight(34)
        self.copy_button.clicked.connect(self.copy_result)
        bottom.addWidget(self.copy_button)
        layout.addLayout(bottom)

        self.apply_text_fonts()
        if show_model_controls and self.profile_selector:
            self.update_current_model(app.active_profile())
            self.profile_selector.currentIndexChanged.connect(
                self.on_profile_changed
            )
            self.source_font_selector.currentIndexChanged.connect(
                self.on_font_sizes_changed
            )
            self.translation_font_selector.currentIndexChanged.connect(
                self.on_font_sizes_changed
            )

    def create_font_selector(self, current: int) -> QComboBox:
        selector = QComboBox()
        selector.setFixedWidth(96)
        selector.setMinimumContentsLength(5)
        selector.setMinimumHeight(32)
        for size in self.FONT_SIZES:
            selector.addItem(f"{size} pt", size)
        index = selector.findData(current)
        selector.setCurrentIndex(index if index >= 0 else 1)
        return selector

    def text_font(self, size: int) -> QFont:
        font = QFont("Microsoft YaHei UI", size, QFont.Normal)
        font.setHintingPreference(QFont.PreferFullHinting)
        font.setStyleStrategy(QFont.PreferAntialias)
        return font

    def apply_text_fonts(self):
        source_size = int(
            self.app.config.get("popup_source_font_size", 10)
        )
        translation_size = int(
            self.app.config.get("popup_translation_font_size", 12)
        )
        if self.show_model_controls:
            source_size = int(self.source_font_selector.currentData())
            translation_size = int(
                self.translation_font_selector.currentData()
            )
        self.source.setFont(self.text_font(source_size))
        self.source.document().setDefaultFont(self.text_font(source_size))
        self.result.setFont(self.text_font(translation_size))
        self.result.document().setDefaultFont(
            self.text_font(translation_size)
        )

    def on_font_sizes_changed(self, _index=None):
        self.apply_text_fonts()
        self.app.config["popup_source_font_size"] = int(
            self.source_font_selector.currentData()
        )
        self.app.config["popup_translation_font_size"] = int(
            self.translation_font_selector.currentData()
        )
        save_config(self.app.form_config())

    def update_current_model(self, profile: dict):
        if not self.current_model_label:
            return
        model_name = str(profile.get("model") or "未设置模型")
        profile_name = str(profile.get("name") or "未命名配置")
        self.current_model_label.setText(
            f"当前模型：{model_name}  ·  配置：{profile_name}"
        )
        self.current_model_label.setToolTip(
            f"当前模型：{model_name}\n配置方案：{profile_name}"
        )

    def on_profile_changed(self, index: int):
        if index < 0 or not self.profile_selector:
            return
        profile_id = self.profile_selector.itemData(index)
        self.app.switch_popup_profile(self, profile_id)

    def set_requesting(self, profile: dict, queued=False):
        self.update_current_model(profile)
        self.result_text = ""
        self.result.setPlainText(
            "等待当前模型请求结束后重新翻译…"
            if queued
            else "正在等待模型响应…"
        )
        self.status.setText("等待切换模型…" if queued else "本地模型翻译中…")
        self.status.setStyleSheet(f"color:{COLORS['accent']};")

    def showEvent(self, event):
        super().showEvent(event)
        if not self._positioned:
            self.move_to_default_corner()
            self._positioned = True
            QTimer.singleShot(80, self.finish_initial_position)

    def finish_initial_position(self):
        if isValid(self) and self.isVisible():
            self.move_to_default_corner()

    def move_to_default_corner(self):
        screen = QApplication.primaryScreen()
        if not screen:
            return
        area = screen.availableGeometry()
        margin = 14
        width = min(self.width(), max(self.minimumWidth(), area.width() - margin * 2))
        height = min(
            self.height(), max(self.minimumHeight(), area.height() - margin * 2)
        )
        self.resize(width, height)
        self.move(
            area.x() + area.width() - self.width() - margin,
            area.y() + area.height() - self.height() - margin,
        )

    def edges_at(self, position: QPoint) -> tuple[bool, bool, bool, bool]:
        margin = self.RESIZE_MARGIN
        return (
            position.x() <= margin,
            position.y() <= margin,
            position.x() >= self.width() - margin,
            position.y() >= self.height() - margin,
        )

    def update_resize_cursor(self, edges):
        left, top, right, bottom = edges
        if (left and top) or (right and bottom):
            self.setCursor(Qt.SizeFDiagCursor)
        elif (right and top) or (left and bottom):
            self.setCursor(Qt.SizeBDiagCursor)
        elif left or right:
            self.setCursor(Qt.SizeHorCursor)
        elif top or bottom:
            self.setCursor(Qt.SizeVerCursor)
        else:
            self.unsetCursor()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            edges = self.edges_at(event.position().toPoint())
            if any(edges):
                self._resize_edges = edges
                self._resize_origin = event.globalPosition().toPoint()
                self._resize_geometry = QRect(self.geometry())
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._resize_edges and event.buttons() & Qt.LeftButton:
            delta = event.globalPosition().toPoint() - self._resize_origin
            geometry = QRect(self._resize_geometry)
            left, top, right, bottom = self._resize_edges
            if left:
                geometry.setLeft(
                    min(
                        geometry.left() + delta.x(),
                        geometry.right() - self.minimumWidth() + 1,
                    )
                )
            if right:
                geometry.setRight(
                    max(
                        geometry.right() + delta.x(),
                        geometry.left() + self.minimumWidth() - 1,
                    )
                )
            if top:
                geometry.setTop(
                    min(
                        geometry.top() + delta.y(),
                        geometry.bottom() - self.minimumHeight() + 1,
                    )
                )
            if bottom:
                geometry.setBottom(
                    max(
                        geometry.bottom() + delta.y(),
                        geometry.top() + self.minimumHeight() - 1,
                    )
                )
            self.setGeometry(geometry)
            event.accept()
            return
        self.update_resize_cursor(self.edges_at(event.position().toPoint()))
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._resize_edges:
            self._resize_edges = None
            self.update_resize_cursor(self.edges_at(event.position().toPoint()))
            self.persist_preferences()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def leaveEvent(self, event):
        if not self._resize_edges:
            self.unsetCursor()
        super().leaveEvent(event)

    def contains_global_point(self, position: QPoint) -> bool:
        if self.frameGeometry().contains(position):
            return True
        active_popup = QApplication.activePopupWidget()
        if active_popup and isValid(active_popup):
            top_left = active_popup.mapToGlobal(QPoint(0, 0))
            popup_geometry = QRect(top_left, active_popup.size())
            if popup_geometry.contains(position):
                return True
        return False

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def set_result(self, value: str, error=False):
        self.result_text = value
        self.result.setPlainText(value)
        self.apply_text_fonts()
        self.result.setProperty("error", error)
        self.result.style().unpolish(self.result)
        self.result.style().polish(self.result)
        self.status.setText("翻译失败" if error else "翻译完成")
        self.status.setStyleSheet(
            f"color: {COLORS['red'] if error else COLORS['green']};"
        )

    def copy_result(self):
        if not self.result_text:
            return
        QApplication.clipboard().setText(self.result_text)
        self.copy_button.setText("已复制 ✓")
        QTimer.singleShot(1400, lambda popup=self: popup.reset_copy_label())

    def reset_copy_label(self):
        if isValid(self) and isValid(self.copy_button):
            self.copy_button.setText("复制译文")

    def persist_preferences(self):
        if not self.show_model_controls or not isValid(self):
            return
        self.app.config["popup_width"] = max(
            500, min(1200, self.width())
        )
        self.app.config["popup_height"] = max(
            400, min(900, self.height())
        )
        self.app.config["popup_source_font_size"] = int(
            self.source_font_selector.currentData()
        )
        self.app.config["popup_translation_font_size"] = int(
            self.translation_font_selector.currentData()
        )
        save_config(self.app.form_config())

    def closeEvent(self, event):
        self.persist_preferences()
        super().closeEvent(event)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.config = load_config()
        if not parse_hotkey(str(self.config.get("hotkey", ""))):
            self.config["hotkey"] = DEFAULT_CONFIG["hotkey"]
        if not parse_hotkey(
            str(self.config.get("wordbook_hotkey", ""))
        ):
            self.config["wordbook_hotkey"] = DEFAULT_CONFIG[
                "wordbook_hotkey"
            ]
        if not parse_hotkey(str(self.config.get("exit_hotkey", ""))):
            self.config["exit_hotkey"] = DEFAULT_CONFIG["exit_hotkey"]
        fixed_bindings = {
            parse_hotkey("Ctrl+Alt+M"),
        }
        if parse_hotkey(self.config["hotkey"]) in fixed_bindings:
            self.config["hotkey"] = DEFAULT_CONFIG["hotkey"]
        if parse_hotkey(self.config["wordbook_hotkey"]) in fixed_bindings:
            self.config["wordbook_hotkey"] = DEFAULT_CONFIG[
                "wordbook_hotkey"
            ]
        if parse_hotkey(self.config["exit_hotkey"]) in fixed_bindings:
            self.config["exit_hotkey"] = DEFAULT_CONFIG["exit_hotkey"]
        if (
            parse_hotkey(self.config["hotkey"])
            == parse_hotkey(self.config["wordbook_hotkey"])
        ):
            self.config["wordbook_hotkey"] = DEFAULT_CONFIG[
                "wordbook_hotkey"
            ]
            if (
                parse_hotkey(self.config["hotkey"])
                == parse_hotkey(self.config["wordbook_hotkey"])
            ):
                self.config["hotkey"] = DEFAULT_CONFIG["hotkey"]
        if (
            parse_hotkey(self.config["exit_hotkey"])
            in {
                parse_hotkey(self.config["hotkey"]),
                parse_hotkey(self.config["wordbook_hotkey"]),
            }
        ):
            self.config["exit_hotkey"] = DEFAULT_CONFIG["exit_hotkey"]
            if (
                parse_hotkey(self.config["exit_hotkey"])
                == parse_hotkey(self.config["wordbook_hotkey"])
            ):
                self.config["wordbook_hotkey"] = DEFAULT_CONFIG[
                    "wordbook_hotkey"
                ]
            if (
                parse_hotkey(self.config["exit_hotkey"])
                == parse_hotkey(self.config["hotkey"])
            ):
                self.config["hotkey"] = DEFAULT_CONFIG["hotkey"]
        self.startup_task_registered = startup_task_exists()
        if (
            self.config.get("launch_at_startup", False)
            and self.startup_task_registered
        ):
            self.startup_task_registered = (
                startup_task_matches_current_executable()
            )
        self.active_profile_id = self.config["active_profile_id"]
        self.profile_loading = False
        self.hotkey_binding = parse_hotkey(self.config["hotkey"])
        self.wordbook_hotkey_binding = parse_hotkey(
            self.config["wordbook_hotkey"]
        )
        self.exit_hotkey_binding = parse_hotkey(
            self.config["exit_hotkey"]
        )
        self.app_icon = application_icon()
        self.wordbook = WordbookStore()
        self.wordbook_dialog: WordbookDialog | None = None
        self.bridge = Bridge()
        self.bridge.completed.connect(self.handle_worker_result)
        self.bridge.exit_requested.connect(
            self.exit_application, Qt.QueuedConnection
        )
        self.popup: TranslationPopup | None = None
        self.error_flash: SelectionErrorFlash | None = None
        self.busy = False
        self.active_task_kind: str | None = None
        self.pending_popup_translation: tuple[
            TranslationPopup, str, dict
        ] | None = None
        self.exiting = False
        self.mouse_was_down = False
        self.mouse_start = (0, 0)
        self.mouse_started_at = 0.0
        self.capture_generation = 0
        self.capture_in_progress = False
        self.registered_hotkey_ids: set[int] = set()
        self.hotkey_down_states: dict[int, bool] = {}
        self.pending_hotkey_action = None
        self.pending_hotkey_keys: tuple[int, ...] = ()
        self.hotkey_release_started = 0.0
        self.exit_hotkey_was_down = False
        self.exit_hook_pressed = False
        self.exit_keyboard_hook = None
        self.exit_keyboard_callback = None
        self.hotkey_release_timer = QTimer(self)
        self.hotkey_release_timer.setInterval(20)
        self.hotkey_release_timer.timeout.connect(self.finish_hotkey_after_release)
        self.tray_notified = False
        self.last_text = ""
        self.last_text_at = 0.0
        self.footer_reset_timer = QTimer(self)
        self.footer_reset_timer.setSingleShot(True)
        self.footer_reset_timer.timeout.connect(self.reset_footer)

        self.setWindowTitle(f"{APP_NAME} · 本地 AI 划词翻译器")
        self.setWindowIcon(self.app_icon)
        self.resize(1040, 790)
        self.setMinimumSize(940, 720)
        self.build_ui()
        self.create_tray()
        save_config(self.config)

        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self.poll_inputs)
        self.poll_timer.start(20)
        if not any(
            flag in sys.argv
            for flag in ("--self-test-popup", "--self-test-main-ui")
        ):
            QTimer.singleShot(0, self.initialize_global_input)

    def build_ui(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        page = QVBoxLayout(root)
        page.setContentsMargins(0, 0, 0, 0)
        page.setSpacing(0)

        header = QFrame()
        header.setObjectName("header")
        header.setFixedHeight(82)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(36, 16, 36, 16)
        logo = QLabel()
        logo.setAlignment(Qt.AlignCenter)
        logo.setFixedSize(46, 46)
        logo.setPixmap(self.app_icon.pixmap(46, 46))
        header_layout.addWidget(logo)
        brand_box = QVBoxLayout()
        brand_box.setSpacing(0)
        brand = QLabel(
            '<span style="color:#182230">NoWr</span>'
            '<span style="color:#5547E8">-Translate</span>'
        )
        brand.setObjectName("brand")
        brand_box.addWidget(brand)
        strapline = QLabel("LOCAL AI TRANSLATION")
        strapline.setObjectName("strapline")
        brand_box.addWidget(strapline)
        header_layout.addLayout(brand_box)
        version = QLabel(f"v{APP_VERSION}")
        version.setObjectName("version")
        header_layout.addWidget(version)
        header_layout.addStretch()
        service = QLabel("●  服务运行中")
        service.setObjectName("service")
        header_layout.addWidget(service)
        self.wordbook_button = make_button("")
        self.wordbook_button.clicked.connect(self.open_wordbook)
        header_layout.addWidget(self.wordbook_button)
        self.update_wordbook_count()
        hide_button = make_button("隐藏到托盘")
        hide_button.clicked.connect(self.hide_to_background)
        header_layout.addWidget(hide_button)
        page.addWidget(header)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(36, 26, 36, 20)
        content_layout.setSpacing(20)

        hero = QFrame()
        hero.setObjectName("hero")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(22, 17, 22, 17)
        hero_icon = QLabel("译")
        hero_icon.setObjectName("heroIcon")
        hero_icon.setAlignment(Qt.AlignCenter)
        hero_icon.setFixedSize(48, 48)
        hero_layout.addWidget(hero_icon)
        hero_copy = QVBoxLayout()
        hero_copy.setSpacing(3)
        hero_title = QLabel("划词翻译器已就绪")
        hero_title.setObjectName("heroTitle")
        hero_copy.addWidget(hero_title)
        self.runtime_status = QLabel(
            f"拖选文本，或按 {self.config['hotkey']} 翻译当前选区"
        )
        self.runtime_status.setObjectName("muted")
        hero_copy.addWidget(self.runtime_status)
        hero_layout.addLayout(hero_copy)
        hero_layout.addStretch()
        self.listen_status = QLabel("●  监听中")
        self.listen_status.setObjectName("listening")
        hero_layout.addWidget(self.listen_status)
        content_layout.addWidget(hero)

        columns = QHBoxLayout()
        columns.setSpacing(20)
        model_card = self.card()
        model_layout = QVBoxLayout(model_card)
        model_layout.setContentsMargins(26, 23, 26, 24)
        model_layout.setSpacing(0)
        model_layout.addWidget(self.section_title("模型连接"))
        model_layout.addWidget(
            self.section_subtitle("连接 Ollama、LM Studio 或其他 OpenAI 兼容服务")
        )
        model_layout.addSpacing(14)
        profile_label = QLabel("配置方案")
        profile_label.setObjectName("fieldLabel")
        model_layout.addWidget(profile_label)
        model_layout.addSpacing(6)
        profile_row = QHBoxLayout()
        profile_row.setSpacing(6)
        self.profile_selector = QComboBox()
        self.profile_selector.setMinimumHeight(38)
        self.profile_selector.setMinimumWidth(210)
        self.profile_selector.setMinimumContentsLength(18)
        for profile in self.config["profiles"]:
            self.profile_selector.addItem(profile["name"], profile["id"])
        active_index = self.profile_selector.findData(self.active_profile_id)
        self.profile_selector.setCurrentIndex(max(0, active_index))
        self.profile_selector.setToolTip(self.profile_selector.currentText())
        profile_row.addWidget(self.profile_selector, 1)
        add_profile = make_button("新增")
        add_profile.setObjectName("profileButton")
        add_profile.setFixedHeight(34)
        add_profile.setFixedWidth(58)
        add_profile.clicked.connect(self.add_profile)
        profile_row.addWidget(add_profile)
        rename_profile = make_button("重命名")
        rename_profile.setObjectName("profileButton")
        rename_profile.setFixedHeight(34)
        rename_profile.setFixedWidth(72)
        rename_profile.clicked.connect(self.rename_profile)
        profile_row.addWidget(rename_profile)
        delete_profile = make_button("删除")
        delete_profile.setObjectName("profileDangerButton")
        delete_profile.setFixedHeight(34)
        delete_profile.setFixedWidth(58)
        delete_profile.clicked.connect(self.delete_profile)
        profile_row.addWidget(delete_profile)
        model_layout.addLayout(profile_row)
        model_layout.addSpacing(12)
        self.api_base = self.add_field(
            model_layout, "API 地址", self.config["api_base"]
        )
        self.api_mode = self.add_combo_field(
            model_layout,
            "API 模式",
            (
                (
                    API_MODE_UI_LABELS[API_MODE_CHAT_COMPLETIONS],
                    API_MODE_CHAT_COMPLETIONS,
                ),
                (
                    API_MODE_UI_LABELS[API_MODE_COMPLETIONS],
                    API_MODE_COMPLETIONS,
                ),
            ),
        )
        self.api_mode.setCurrentIndex(
            max(
                0,
                self.api_mode.findData(
                    normalize_api_mode(self.config.get("api_mode"))
                ),
            )
        )
        for mode_index in (0, 1):
            mode_value = self.api_mode.itemData(mode_index)
            self.api_mode.setItemData(
                mode_index,
                API_MODE_UI_TOOLTIPS[mode_value],
                Qt.ToolTipRole,
            )
        self.model = self.add_field(model_layout, "模型名称", self.config["model"])
        self.api_key = self.add_field(
            model_layout, "API Key（可留空）", self.config["api_key"], password=True
        )
        self.target_language = self.add_field(
            model_layout, "目标语言", self.config["target_language"]
        )
        self.profile_selector.currentIndexChanged.connect(self.switch_profile)
        advanced_row = QFrame()
        advanced_row.setObjectName("advancedRow")
        advanced_row.setFixedHeight(50)
        advanced_layout = QHBoxLayout(advanced_row)
        advanced_layout.setContentsMargins(13, 7, 10, 7)
        advanced_title = QLabel("提示词与采样参数")
        advanced_title.setObjectName("toggleTitle")
        advanced_layout.addWidget(advanced_title)
        advanced_layout.addStretch()
        advanced_button = make_button("编辑")
        advanced_button.setFixedHeight(34)
        advanced_button.clicked.connect(self.edit_advanced_settings)
        advanced_layout.addWidget(advanced_button)
        model_layout.addWidget(advanced_row)
        self.update_advanced_summary()
        model_layout.addSpacing(8)
        model_layout.addStretch()
        action_row = QHBoxLayout()
        save_button = make_button("保存设置", primary=True)
        save_button.clicked.connect(self.save_settings)
        action_row.addWidget(save_button)
        self.test_button = make_button("测试连接")
        self.test_button.clicked.connect(self.test_connection)
        action_row.addWidget(self.test_button)
        self.connection_status = QLabel("尚未测试")
        self.connection_status.setObjectName("muted")
        action_row.addWidget(self.connection_status)
        action_row.addStretch()
        model_layout.addLayout(action_row)
        columns.addWidget(model_card, 1)

        behavior_card = self.card()
        behavior_layout = QVBoxLayout(behavior_card)
        behavior_layout.setContentsMargins(26, 23, 26, 24)
        behavior_layout.setSpacing(0)
        behavior_layout.addWidget(self.section_title("取词与快捷键"))
        behavior_layout.addWidget(self.section_subtitle("控制何时读取和翻译所选文字"))
        behavior_layout.addSpacing(22)
        self.auto_acrobat = self.add_toggle(
            behavior_layout,
            "文本拖选后自动翻译",
            "松开鼠标后自动读取并翻译所选内容",
            self.config["auto_acrobat"],
        )
        self.auto_all_apps = self.add_toggle(
            behavior_layout,
            "在所有软件中自动翻译",
            "实验功能：任意软件拖选即触发",
            self.config["auto_all_apps"],
        )
        self.preserve_clipboard = self.add_toggle(
            behavior_layout,
            "取词后恢复原剪贴板文字",
            "不会覆盖原先复制的纯文本",
            self.config["preserve_clipboard"],
        )
        self.launch_at_startup = self.add_toggle(
            behavior_layout,
            "开机后自动在后台运行",
            "登录 Windows 后不显示主界面，仅保留托盘图标",
            self.config["launch_at_startup"],
        )
        behavior_layout.addStretch()
        hotkey = QFrame()
        hotkey.setObjectName("hotkey")
        hotkey_layout = QVBoxLayout(hotkey)
        hotkey_layout.setContentsMargins(18, 15, 18, 15)
        translate_row = QHBoxLayout()
        hotkey_copy = QVBoxLayout()
        hotkey_copy.setSpacing(2)
        hotkey_label = QLabel("翻译当前选区")
        hotkey_label.setObjectName("muted")
        hotkey_copy.addWidget(hotkey_label)
        self.hotkey_value = QLabel(hotkey_display(self.config["hotkey"]))
        self.hotkey_value.setObjectName("hotkeyValue")
        hotkey_copy.addWidget(self.hotkey_value)
        translate_row.addLayout(hotkey_copy)
        translate_row.addStretch()
        change_hotkey = make_button("更改快捷键")
        change_hotkey.setFixedHeight(34)
        change_hotkey.setFixedWidth(112)
        change_hotkey.clicked.connect(self.edit_hotkey)
        translate_row.addWidget(change_hotkey)
        hotkey_layout.addLayout(translate_row)

        hotkey_divider = QFrame()
        hotkey_divider.setFrameShape(QFrame.HLine)
        hotkey_divider.setObjectName("divider")
        hotkey_layout.addWidget(hotkey_divider)
        word_row = QHBoxLayout()
        word_copy = QVBoxLayout()
        word_copy.setSpacing(2)
        word_label = QLabel("将当前选词加入单词本")
        word_label.setObjectName("muted")
        word_copy.addWidget(word_label)
        self.word_hotkey_value = QLabel(
            hotkey_display(self.config["wordbook_hotkey"])
        )
        self.word_hotkey_value.setObjectName("hotkeyValue")
        word_copy.addWidget(self.word_hotkey_value)
        word_row.addLayout(word_copy)
        word_row.addStretch()
        change_word_hotkey = make_button("更改快捷键")
        change_word_hotkey.setFixedHeight(34)
        change_word_hotkey.setFixedWidth(112)
        change_word_hotkey.clicked.connect(self.edit_wordbook_hotkey)
        word_row.addWidget(change_word_hotkey)
        hotkey_layout.addLayout(word_row)

        exit_hotkey_divider = QFrame()
        exit_hotkey_divider.setFrameShape(QFrame.HLine)
        exit_hotkey_divider.setObjectName("divider")
        hotkey_layout.addWidget(exit_hotkey_divider)
        exit_row = QHBoxLayout()
        exit_copy = QVBoxLayout()
        exit_copy.setSpacing(2)
        exit_label = QLabel("完整退出界面、托盘和后台进程")
        exit_label.setObjectName("muted")
        exit_copy.addWidget(exit_label)
        self.exit_hotkey_value = QLabel(
            hotkey_display(self.config["exit_hotkey"])
        )
        self.exit_hotkey_value.setObjectName("hotkeyValue")
        exit_copy.addWidget(self.exit_hotkey_value)
        exit_row.addLayout(exit_copy)
        exit_row.addStretch()
        change_exit_hotkey = make_button("更改快捷键")
        change_exit_hotkey.setFixedHeight(34)
        change_exit_hotkey.setFixedWidth(112)
        change_exit_hotkey.clicked.connect(self.edit_exit_hotkey)
        exit_row.addWidget(change_exit_hotkey)
        hotkey_layout.addLayout(exit_row)
        behavior_layout.addWidget(hotkey)
        columns.addWidget(behavior_card, 1)
        content_layout.addLayout(columns, 1)

        footer = QHBoxLayout()
        self.footer_status = QLabel("配置与单词本保存在程序目录，不上传密钥")
        self.footer_status.setObjectName("muted")
        footer.addWidget(self.footer_status)
        footer.addStretch()
        privacy = QLabel("剪贴板取词  ·  多模型配置  ·  数据位于程序根目录")
        privacy.setObjectName("muted")
        footer.addWidget(privacy)
        content_layout.addLayout(footer)
        page.addWidget(content, 1)

    def card(self):
        card = QFrame()
        card.setObjectName("card")
        add_shadow(card)
        return card

    def section_title(self, text):
        label = QLabel(text)
        label.setObjectName("sectionTitle")
        return label

    def section_subtitle(self, text):
        label = QLabel(text)
        label.setObjectName("muted")
        return label

    def add_field(self, layout, label_text, value, password=False):
        label = QLabel(label_text)
        label.setObjectName("fieldLabel")
        layout.addWidget(label)
        field = QLineEdit(value)
        if password:
            field.setEchoMode(QLineEdit.Password)
        field.setMinimumHeight(40)
        layout.addWidget(field)
        layout.addSpacing(7)
        return field

    def add_combo_field(self, layout, label_text, options):
        label = QLabel(label_text)
        label.setObjectName("fieldLabel")
        layout.addWidget(label)
        combo = QComboBox()
        combo.setMinimumHeight(40)
        for option_text, option_value in options:
            combo.addItem(option_text, option_value)
        layout.addWidget(combo)
        layout.addSpacing(7)
        return combo

    def add_toggle(self, layout, title, subtitle, checked):
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 0, 0, 0)
        copy = QVBoxLayout()
        copy.setSpacing(2)
        name = QLabel(title)
        name.setObjectName("toggleTitle")
        copy.addWidget(name)
        detail = QLabel(subtitle)
        detail.setObjectName("muted")
        copy.addWidget(detail)
        row_layout.addLayout(copy)
        row_layout.addStretch()
        switch = ToggleSwitch(checked)
        row_layout.addWidget(switch)
        layout.addWidget(row)
        layout.addSpacing(21)
        return switch

    def create_tray(self):
        self.tray = QSystemTrayIcon(self.app_icon, self)
        self.tray.setToolTip(f"{APP_NAME} · 本地 AI 划词翻译器")
        menu = QMenu()
        show_action = QAction("打开主窗口", self)
        show_action.triggered.connect(self.show_main_window)
        menu.addAction(show_action)
        wordbook_action = QAction("打开单词本", self)
        wordbook_action.triggered.connect(self.open_wordbook)
        menu.addAction(wordbook_action)
        menu.addSeparator()
        exit_action = QAction("退出 NoWr-Translate", self)
        exit_action.triggered.connect(self.exit_application)
        menu.addAction(exit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self.tray_activated)
        self.tray.show()

    def tray_activated(self, reason):
        if reason in (
            QSystemTrayIcon.Trigger,
            QSystemTrayIcon.DoubleClick,
            QSystemTrayIcon.MiddleClick,
        ):
            self.show_main_window()

    def show_main_window(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def exit_application(self):
        if self.exiting:
            return
        self.exiting = True
        save_config(self.form_config())
        self.poll_timer.stop()
        self.hotkey_release_timer.stop()
        self.footer_reset_timer.stop()
        self.unregister_global_hotkeys()
        self.close_current_popup()
        if self.error_flash and isValid(self.error_flash):
            self.error_flash.close()
        if self.wordbook_dialog and isValid(self.wordbook_dialog):
            self.wordbook_dialog.close()
        self.tray.hide()
        self.hide()
        QApplication.quit()

    def update_wordbook_count(self):
        self.wordbook_button.setText("单词本")

    def open_wordbook(self):
        if self.wordbook_dialog and isValid(self.wordbook_dialog):
            self.wordbook_dialog.show()
            self.wordbook_dialog.raise_()
            self.wordbook_dialog.activateWindow()
            return
        dialog = WordbookDialog(self.wordbook, self)
        self.wordbook_dialog = dialog
        dialog.destroyed.connect(lambda: setattr(self, "wordbook_dialog", None))
        dialog.show()

    def register_one_hotkey(
        self, hotkey_id: int, binding: tuple[tuple[int, ...], int]
    ) -> bool:
        _modifiers, main_key = binding
        ok = bool(
            user32.RegisterHotKey(
                None, hotkey_id, hotkey_modifiers(binding), main_key
            )
        )
        if ok:
            self.registered_hotkey_ids.add(hotkey_id)
        return ok

    def unregister_one_hotkey(self, hotkey_id: int):
        if hotkey_id in self.registered_hotkey_ids:
            user32.UnregisterHotKey(None, hotkey_id)
            self.registered_hotkey_ids.discard(hotkey_id)

    def initialize_global_input(self):
        self.register_global_hotkeys()
        self.install_exit_keyboard_hook()

    def install_exit_keyboard_hook(self):
        if self.exit_keyboard_hook:
            return True

        @LOW_LEVEL_KEYBOARD_PROC
        def keyboard_callback(code, message, data_pointer):
            if code >= 0:
                data = ctypes.cast(
                    data_pointer, ctypes.POINTER(KBDLLHOOKSTRUCT)
                ).contents
                modifiers, main_key = self.exit_hotkey_binding
                if data.vkCode == main_key:
                    if message in (WM_KEYDOWN, WM_SYSKEYDOWN):
                        modifier_states = {
                            VK_MENU: bool(data.flags & LLKHF_ALTDOWN)
                            or key_down(VK_MENU),
                            VK_CONTROL: key_down(VK_CONTROL),
                            VK_SHIFT: key_down(VK_SHIFT),
                        }
                        if all(
                            modifier_states[key] for key in modifiers
                        ) and not any(
                            modifier_states[key]
                            for key in MODIFIER_KEYS.values()
                            if key not in modifiers
                        ):
                            if not self.exit_hook_pressed:
                                self.exit_hook_pressed = True
                                self.bridge.exit_requested.emit()
                            return 1
                    elif (
                        message in (WM_KEYUP, WM_SYSKEYUP)
                        and self.exit_hook_pressed
                    ):
                        self.exit_hook_pressed = False
                        return 1
            return user32.CallNextHookEx(
                self.exit_keyboard_hook, code, message, data_pointer
            )

        self.exit_keyboard_callback = keyboard_callback
        module = kernel32.GetModuleHandleW(None)
        self.exit_keyboard_hook = user32.SetWindowsHookExW(
            WH_KEYBOARD_LL,
            self.exit_keyboard_callback,
            module,
            0,
        )
        if "--self-test-alt-esc" in sys.argv:
            (PROGRAM_ROOT / "alt-esc-selftest.log").write_text(
                "hook="
                f"{int(self.exit_keyboard_hook or 0)} "
                f"last_error={kernel32.GetLastError()}",
                encoding="utf-8",
            )
        if not self.exit_keyboard_hook:
            self.exit_keyboard_callback = None
            return False
        return True

    def uninstall_exit_keyboard_hook(self):
        if self.exit_keyboard_hook:
            user32.UnhookWindowsHookEx(self.exit_keyboard_hook)
            self.exit_keyboard_hook = None
        self.exit_keyboard_callback = None
        self.exit_hook_pressed = False

    def register_global_hotkeys(self):
        self.unregister_global_hotkeys()
        results = {
            "翻译快捷键": self.register_one_hotkey(
                HOTKEY_TRANSLATE, self.hotkey_binding
            ),
            f"{self.config['wordbook_hotkey']} 单词本": self.register_one_hotkey(
                HOTKEY_WORDBOOK, self.wordbook_hotkey_binding
            ),
            "Ctrl+Alt+M 主窗口": self.register_one_hotkey(
                HOTKEY_SHOW, parse_hotkey("Ctrl+Alt+M")
            ),
        }
        failed = [name for name, ok in results.items() if not ok]
        if failed:
            QTimer.singleShot(
                100,
                lambda names=", ".join(failed): QMessageBox.warning(
                    self,
                    "快捷键注册失败",
                    f"以下快捷键已被其他程序占用：{names}\n请关闭冲突程序或更换翻译快捷键。",
                ),
            )

    def unregister_global_hotkeys(self):
        for hotkey_id in list(self.registered_hotkey_ids):
            self.unregister_one_hotkey(hotkey_id)
        self.uninstall_exit_keyboard_hook()

    def register_translation_hotkey(self, binding) -> bool:
        self.unregister_one_hotkey(HOTKEY_TRANSLATE)
        return self.register_one_hotkey(HOTKEY_TRANSLATE, binding)

    def register_wordbook_hotkey(self, binding) -> bool:
        self.unregister_one_hotkey(HOTKEY_WORDBOOK)
        return self.register_one_hotkey(HOTKEY_WORDBOOK, binding)

    def active_profile(self) -> dict:
        for profile in self.config["profiles"]:
            if profile["id"] == self.active_profile_id:
                return profile
        return self.config["profiles"][0]

    def commit_active_profile(self):
        profile = self.active_profile()
        profile.update(
            {
                "api_base": self.api_base.text().strip(),
                "api_key": self.api_key.text().strip(),
                "model": self.model.text().strip(),
                "api_mode": normalize_api_mode(self.api_mode.currentData()),
                "enable_thinking": (
                    self.config.get("enable_thinking", True) is not False
                ),
                "target_language": self.target_language.text().strip(),
                "temperature": float(self.config.get("temperature", 0.2)),
                "top_p": float(self.config.get("top_p", 0.9)),
                "prompt": self.config.get("prompt", ""),
            }
        )
        self.config.update({key: profile[key] for key in PROFILE_KEYS})

    def load_profile(self, profile: dict):
        self.profile_loading = True
        self.active_profile_id = profile["id"]
        self.config["active_profile_id"] = profile["id"]
        self.config.update({key: profile[key] for key in PROFILE_KEYS})
        self.api_base.setText(profile["api_base"])
        self.api_key.setText(profile["api_key"])
        self.model.setText(profile["model"])
        self.api_mode.setCurrentIndex(
            max(
                0,
                self.api_mode.findData(
                    normalize_api_mode(profile.get("api_mode"))
                ),
            )
        )
        self.target_language.setText(profile["target_language"])
        self.profile_selector.setToolTip(profile["name"])
        self.update_advanced_summary()
        self.connection_status.setText("尚未测试")
        self.connection_status.setStyleSheet("")
        self.profile_loading = False

    def switch_profile(self, index: int):
        if self.profile_loading or index < 0:
            return
        self.commit_active_profile()
        profile_id = self.profile_selector.itemData(index)
        profile = next(
            item for item in self.config["profiles"] if item["id"] == profile_id
        )
        self.load_profile(profile)
        save_config(self.form_config())
        self.set_footer(f"已切换到“{profile['name']}”", COLORS["accent"])

    def switch_popup_profile(
        self, popup: TranslationPopup, profile_id: str
    ):
        if not popup or not isValid(popup):
            return
        index = self.profile_selector.findData(profile_id)
        if index < 0:
            return
        if index != self.profile_selector.currentIndex():
            self.profile_selector.setCurrentIndex(index)
        else:
            self.commit_active_profile()
            save_config(self.form_config())
        profile = self.active_profile()
        popup.update_current_model(profile)
        self.request_popup_translation(popup, popup.original_text)

    def add_profile(self):
        self.commit_active_profile()
        suggested = f"模型 {len(self.config['profiles']) + 1}"
        name, accepted = QInputDialog.getText(
            self, "新增模型配置", "配置名称", text=suggested
        )
        if not accepted or not name.strip():
            return
        profile = dict(self.active_profile())
        profile["id"] = uuid.uuid4().hex
        profile["name"] = name.strip()
        self.config["profiles"].append(profile)
        self.profile_selector.addItem(profile["name"], profile["id"])
        self.profile_selector.setCurrentIndex(self.profile_selector.count() - 1)

    def rename_profile(self):
        profile = self.active_profile()
        name, accepted = QInputDialog.getText(
            self, "重命名模型配置", "配置名称", text=profile["name"]
        )
        if not accepted or not name.strip():
            return
        profile["name"] = name.strip()
        self.profile_selector.setItemText(
            self.profile_selector.currentIndex(), profile["name"]
        )
        self.profile_selector.setToolTip(profile["name"])
        save_config(self.form_config())

    def delete_profile(self):
        if len(self.config["profiles"]) <= 1:
            QMessageBox.information(self, APP_NAME, "至少需要保留一个模型配置。")
            return
        profile = self.active_profile()
        answer = QMessageBox.question(
            self,
            "删除模型配置",
            f"确定删除“{profile['name']}”吗？",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        index = self.profile_selector.currentIndex()
        self.config["profiles"] = [
            item for item in self.config["profiles"] if item["id"] != profile["id"]
        ]
        self.profile_loading = True
        self.profile_selector.removeItem(index)
        new_index = max(0, min(index, self.profile_selector.count() - 1))
        self.profile_selector.setCurrentIndex(new_index)
        self.profile_loading = False
        new_profile_id = self.profile_selector.itemData(new_index)
        new_profile = next(
            item
            for item in self.config["profiles"]
            if item["id"] == new_profile_id
        )
        self.load_profile(new_profile)
        save_config(self.form_config())

    def queue_after_hotkey_release(self, action, binding):
        modifiers, main_key = binding
        self.pending_hotkey_action = action
        self.pending_hotkey_keys = (*modifiers, main_key)
        self.hotkey_release_started = time.monotonic()
        self.hotkey_release_timer.start()

    def finish_hotkey_after_release(self):
        if not any(key_down(vk) for vk in self.pending_hotkey_keys):
            self.hotkey_release_timer.stop()
            action = self.pending_hotkey_action
            self.pending_hotkey_action = None
            self.pending_hotkey_keys = ()
            if action:
                action()
        elif time.monotonic() - self.hotkey_release_started > 5:
            self.hotkey_release_timer.stop()
            self.pending_hotkey_action = None
            self.pending_hotkey_keys = ()

    def edit_hotkey(self):
        dialog = HotkeyDialog(self.config["hotkey"], self)
        if dialog.exec() != QDialog.Accepted:
            return
        value = dialog.hotkey()
        binding = parse_hotkey(value)
        if not binding:
            return
        reserved = {
            parse_hotkey("Ctrl+Alt+M"): "Ctrl+Alt+M 已固定用于恢复主窗口。",
            self.wordbook_hotkey_binding: (
                f"{self.config['wordbook_hotkey']} 已用于加入单词本。"
            ),
            self.exit_hotkey_binding: (
                f"{self.config['exit_hotkey']} 已用于一键退出程序。"
            ),
        }
        if binding in reserved:
            QMessageBox.warning(
                self,
                "快捷键冲突",
                f"{reserved[binding]}请另选翻译快捷键。",
            )
            return
        old_binding = self.hotkey_binding
        if not self.register_translation_hotkey(binding):
            self.register_translation_hotkey(old_binding)
            QMessageBox.warning(
                self,
                "快捷键不可用",
                f"{value} 已被其他程序占用，请选择其他组合键。",
            )
            return
        self.config["hotkey"] = value
        self.hotkey_binding = binding
        self.hotkey_value.setText(hotkey_display(value))
        self.runtime_status.setText(
            f"拖选文本，或按 {value} 翻译当前选区"
        )
        save_config(self.form_config())
        self.set_footer(f"翻译快捷键已改为 {value} ✓", COLORS["green"])

    def edit_wordbook_hotkey(self):
        dialog = HotkeyDialog(self.config["wordbook_hotkey"], self)
        dialog.setWindowTitle("设置加入单词本快捷键")
        if dialog.exec() != QDialog.Accepted:
            return
        value = dialog.hotkey()
        binding = parse_hotkey(value)
        if not binding:
            return
        reserved = {
            parse_hotkey("Ctrl+Alt+M"): "Ctrl+Alt+M 已固定用于恢复主窗口。",
            self.hotkey_binding: (
                f"{self.config['hotkey']} 已用于翻译当前选区。"
            ),
            self.exit_hotkey_binding: (
                f"{self.config['exit_hotkey']} 已用于一键退出程序。"
            ),
        }
        if binding in reserved:
            QMessageBox.warning(
                self,
                "快捷键冲突",
                f"{reserved[binding]}请另选单词本快捷键。",
            )
            return
        old_binding = self.wordbook_hotkey_binding
        if not self.register_wordbook_hotkey(binding):
            self.register_wordbook_hotkey(old_binding)
            QMessageBox.warning(
                self,
                "快捷键不可用",
                f"{value} 已被其他程序占用，请选择其他组合键。",
            )
            return
        self.config["wordbook_hotkey"] = value
        self.wordbook_hotkey_binding = binding
        self.word_hotkey_value.setText(hotkey_display(value))
        save_config(self.form_config())
        self.set_footer(f"单词本快捷键已改为 {value} ✓", COLORS["green"])

    def edit_exit_hotkey(self):
        dialog = HotkeyDialog(self.config["exit_hotkey"], self)
        dialog.setWindowTitle("设置退出程序快捷键")
        if dialog.exec() != QDialog.Accepted:
            return
        value = dialog.hotkey()
        binding = parse_hotkey(value)
        if not binding:
            return
        reserved = {
            parse_hotkey("Ctrl+Alt+M"): "Ctrl+Alt+M 已固定用于恢复主窗口。",
            self.hotkey_binding: (
                f"{self.config['hotkey']} 已用于翻译当前选区。"
            ),
            self.wordbook_hotkey_binding: (
                f"{self.config['wordbook_hotkey']} 已用于加入单词本。"
            ),
        }
        if binding in reserved:
            QMessageBox.warning(
                self,
                "快捷键冲突",
                f"{reserved[binding]}请另选退出快捷键。",
            )
            return
        self.config["exit_hotkey"] = value
        self.exit_hotkey_binding = binding
        self.exit_hook_pressed = False
        self.exit_hotkey_was_down = False
        self.exit_hotkey_value.setText(hotkey_display(value))
        save_config(self.form_config())
        self.set_footer(f"退出快捷键已改为 {value} ✓", COLORS["green"])

    def edit_advanced_settings(self):
        dialog = AdvancedSettingsDialog(self.config, self)
        if dialog.exec() != QDialog.Accepted:
            return
        self.config.update(dialog.values())
        self.update_advanced_summary()
        save_config(self.form_config())
        self.set_footer("提示词与采样参数已更新 ✓", COLORS["green"])

    def update_advanced_summary(self):
        # The values are intentionally shown only inside AdvancedSettingsDialog.
        return

    def form_config(self):
        self.commit_active_profile()
        self.config.update(
            {
                "auto_acrobat": self.auto_acrobat.isChecked(),
                "auto_all_apps": self.auto_all_apps.isChecked(),
                "preserve_clipboard": self.preserve_clipboard.isChecked(),
                "launch_at_startup": self.launch_at_startup.isChecked(),
                "active_profile_id": self.active_profile_id,
            }
        )
        return self.config

    def save_settings(self, quiet=False):
        updated = self.form_config()
        if not updated["api_base"] or not updated["model"]:
            if not quiet:
                QMessageBox.warning(self, APP_NAME, "API 地址和模型名称不能为空。")
            return False
        self.config = updated
        saved = save_config(self.config)
        if not saved and not quiet:
            QMessageBox.warning(
                self,
                APP_NAME,
                f"程序目录不可写，本次设置已生效，但无法保存到：\n{CONFIG_PATH}",
            )
            return True
        startup_enabled = bool(self.config.get("launch_at_startup", False))
        if saved and startup_enabled != self.startup_task_registered:
            task_saved, detail = set_startup_task(startup_enabled)
            if task_saved:
                self.startup_task_registered = startup_enabled
            else:
                self.config["launch_at_startup"] = self.startup_task_registered
                self.launch_at_startup.setChecked(self.startup_task_registered)
                save_config(self.config)
                if not quiet:
                    QMessageBox.warning(
                        self,
                        "开机自启动设置失败",
                        "Windows 登录任务未能更新，设置已恢复。\n\n"
                        f"{detail or '请确认程序正在以管理员权限运行。'}",
                    )
                return False
        if not quiet:
            startup_note = " · 开机自启动已更新" if startup_enabled else ""
            self.set_footer(f"设置已保存{startup_note} ✓", COLORS["green"])
        return True

    def set_footer(self, text, color=COLORS["muted"]):
        self.footer_status.setText(text)
        self.footer_status.setStyleSheet(f"color:{color};")
        self.footer_reset_timer.start(5000)

    def reset_footer(self):
        self.footer_status.setText("配置与单词本保存在程序目录，不上传密钥")
        self.footer_status.setStyleSheet("")

    def test_connection(self):
        if not self.save_settings(quiet=True):
            return
        if self.busy:
            QMessageBox.information(self, APP_NAME, "当前有翻译任务正在进行，请稍后再测试。")
            return
        self.busy = True
        self.active_task_kind = "test"
        self.test_button.setText("正在测试…")
        self.test_button.setEnabled(False)
        self.connection_status.setText("● 正在连接")
        self.connection_status.setStyleSheet(f"color:{COLORS['accent']};")
        self.set_footer("正在向本地模型发送测试消息…", COLORS["accent"])

        def worker():
            try:
                result = api_request(
                    self.config,
                    "",
                    timeout=25,
                    prebuilt_prompt=connection_probe_text(self.config),
                    allow_empty_response=True,
                )
                self.bridge.completed.emit(("test_ok", result))
            except Exception as exc:
                self.bridge.completed.emit(("test_error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def handle_worker_result(self, item):
        action = item[0]
        if action in {"translation_ok", "translation_error"}:
            popup, value = item[1], item[2]
            pending = self.pending_popup_translation
            self.pending_popup_translation = None
            self.busy = False
            self.active_task_kind = None
            if pending:
                pending_popup, text, config = pending
                if (
                    pending_popup
                    and isValid(pending_popup)
                    and self.popup is pending_popup
                ):
                    self.launch_popup_translation(
                        pending_popup, text, config
                    )
                    return
            self.runtime_status.setText(
                f"拖选文本，或按 {self.config['hotkey']} 翻译当前选区"
            )
            self.listen_status.setText("●  监听中")
            self.listen_status.setStyleSheet("")
            if popup and isValid(popup):
                popup.set_result(
                    value, error=action == "translation_error"
                )
            return

        self.busy = False
        self.active_task_kind = None
        self.runtime_status.setText(
            f"拖选文本，或按 {self.config['hotkey']} 翻译当前选区"
        )
        self.listen_status.setText("●  监听中")
        self.listen_status.setStyleSheet("")
        if action == "test_ok":
            result_text = str(item[1])
            empty_output = not result_text.strip()
            success_summary = (
                "HTTP 请求成功；模型未生成文本（连接已建立）。"
                if empty_output
                else "已成功连接本地模型。"
            )
            footer_text = (
                "HTTP 请求成功；模型未生成文本（连接已建立）"
                if empty_output
                else "本地模型连接成功 ✓"
            )
            response_line = (
                "" if empty_output else f"模型响应：{result_text[:120]}"
            )
            self.test_button.setText("重新测试")
            self.test_button.setEnabled(True)
            self.connection_status.setText("● 连接正常")
            self.connection_status.setStyleSheet(f"color:{COLORS['green']};")
            self.set_footer(footer_text, COLORS["green"])
            QMessageBox.information(
                self,
                "连接成功",
                f"{success_summary}\n\n模型：{self.config['model']}\n"
                "API 模式："
                f"{API_MODE_UI_LABELS[normalize_api_mode(self.config.get('api_mode'))]}\n"
                f"地址：{api_endpoint(self.config)}"
                + (f"\n\n{response_line}" if response_line else ""),
            )
        elif action == "test_error":
            self.test_button.setText("再次测试")
            self.test_button.setEnabled(True)
            self.connection_status.setText("● 连接失败")
            self.connection_status.setStyleSheet(f"color:{COLORS['red']};")
            self.set_footer("连接失败，请检查地址、模型名和服务状态", COLORS["red"])
            QMessageBox.critical(
                self,
                "连接失败",
                f"{item[1]}\n\n请检查：\n"
                "1. Ollama 或 LM Studio 是否已启动\n"
                "2. API 地址和模型名称是否正确\n"
                "3. 模型是否已经下载或加载",
            )
        elif action == "wordbook_ok":
            word, translation = item[1], item[2]
            saved = self.wordbook.add(word, translation)
            self.finish_wordbook_add(word, translation, saved)
        elif action == "wordbook_error":
            self.show_notice(f"加入单词本失败：{item[1]}")

    def hide_to_background(self):
        self.save_settings(quiet=True)
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self.showMinimized()
            QMessageBox.warning(
                self,
                "系统托盘不可用",
                "当前系统没有可用的任务栏通知区域，窗口已最小化而不是隐藏。",
            )
            return
        if self.wordbook_dialog and isValid(self.wordbook_dialog):
            self.wordbook_dialog.hide()
        self.close_current_popup()
        self.hide()
        self.tray.show()
        if not self.tray_notified:
            self.tray.showMessage(
                APP_NAME,
                "程序仍在后台运行。单击托盘图标可恢复窗口，右键可打开单词本或退出。",
                QSystemTrayIcon.Information,
                3500,
            )
            self.tray_notified = True

    def closeEvent(self, event):
        if self.exiting:
            event.accept()
            return
        self.hide_to_background()
        event.ignore()

    def poll_inputs(self):
        exit_down = hotkey_is_down(self.exit_hotkey_binding)
        if exit_down and not self.exit_hotkey_was_down:
            self.exit_hotkey_was_down = True
            self.exit_application()
            return
        self.exit_hotkey_was_down = exit_down
        self.poll_registered_hotkeys()
        mouse_down = key_down(VK_LBUTTON)
        if mouse_down and not self.mouse_was_down:
            self.mouse_start = cursor_position()
            self.mouse_started_at = time.monotonic()
            self.close_popup_for_outside_click(QCursor.pos())
        elif not mouse_down and self.mouse_was_down:
            end = cursor_position()
            distance = abs(end[0] - self.mouse_start[0]) + abs(
                end[1] - self.mouse_start[1]
            )
            duration = time.monotonic() - self.mouse_started_at
            process = foreground_process_name()
            is_acrobat = process in {"acrobat.exe", "acrord32.exe"}
            enabled = self.auto_all_apps.isChecked() or (
                self.auto_acrobat.isChecked() and is_acrobat
            )
            if enabled and distance >= 10 and duration >= 0.12:
                QTimer.singleShot(180, lambda: self.translate_selection(manual=False))
        self.mouse_was_down = mouse_down

    def close_popup_for_outside_click(
        self, position: QPoint | tuple[int, int]
    ):
        popup = self.popup
        if not popup or not isValid(popup) or not popup.isVisible():
            return
        point = (
            position
            if isinstance(position, QPoint)
            else QPoint(position[0], position[1])
        )
        if not popup.contains_global_point(point):
            self.close_current_popup()

    def poll_registered_hotkeys(self):
        hotkeys = (
            (
                HOTKEY_TRANSLATE,
                self.hotkey_binding,
                lambda: self.queue_after_hotkey_release(
                    lambda: self.translate_selection(manual=True),
                    self.hotkey_binding,
                ),
            ),
            (
                HOTKEY_WORDBOOK,
                self.wordbook_hotkey_binding,
                lambda: self.queue_after_hotkey_release(
                    self.add_selection_to_wordbook,
                    self.wordbook_hotkey_binding,
                ),
            ),
            (HOTKEY_SHOW, parse_hotkey("Ctrl+Alt+M"), self.show_main_window),
        )
        for hotkey_id, binding, action in hotkeys:
            if hotkey_id not in self.registered_hotkey_ids:
                continue
            modifiers, main_key = binding
            down = key_down(main_key) and all(key_down(key) for key in modifiers)
            was_down = self.hotkey_down_states.get(hotkey_id, False)
            self.hotkey_down_states[hotkey_id] = down
            if down and not was_down:
                action()

    def clipboard_text(self):
        return QApplication.clipboard().text().strip()

    def add_selection_to_wordbook(self):
        if self.busy:
            self.tray.showMessage(
                APP_NAME,
                "当前有模型任务正在运行，请稍后再按 "
                f"{self.config['wordbook_hotkey']}。",
                QSystemTrayIcon.Warning,
                2500,
            )
            return
        self.translate_selection(manual=True, purpose="wordbook")

    def translate_selection(self, manual=False, purpose="translate"):
        if self.busy or self.capture_in_progress:
            return
        self.capture_in_progress = True
        self.capture_generation += 1
        capture_id = self.capture_generation
        clipboard = QApplication.clipboard()
        old_text = clipboard.text()
        marker = f"__NOWR_{purpose.upper()}_{time.time_ns()}__"
        clipboard.setText(marker)
        tap_ctrl_c()
        QTimer.singleShot(
            30,
            lambda: self.poll_selection_clipboard(
                capture_id,
                old_text,
                marker,
                manual,
                purpose,
                time.monotonic() + 0.36,
            ),
        )

    def poll_selection_clipboard(
        self,
        capture_id,
        old_text,
        marker,
        manual,
        purpose,
        deadline,
    ):
        if capture_id != self.capture_generation:
            return
        text = self.clipboard_text()
        if text and text != marker:
            self.capture_in_progress = False
            self.after_copy(old_text, marker, manual, purpose, text)
            return
        if time.monotonic() < deadline:
            QTimer.singleShot(
                30,
                lambda: self.poll_selection_clipboard(
                    capture_id,
                    old_text,
                    marker,
                    manual,
                    purpose,
                    deadline,
                ),
            )
            return
        self.capture_in_progress = False
        self.after_copy(old_text, marker, manual, purpose, text)

    def after_copy(self, old_text, marker, manual, purpose, text=None):
        text = self.clipboard_text() if text is None else text
        if self.preserve_clipboard.isChecked():
            QApplication.clipboard().setText(old_text)
        if not text or text == marker:
            if manual:
                shortcut = (
                    self.config["wordbook_hotkey"]
                    if purpose == "wordbook"
                    else self.config["hotkey"]
                )
                self.show_selection_error_flash(shortcut)
            return
        text = text[:1000] if purpose == "wordbook" else text[:12000]
        if purpose == "wordbook":
            self.start_wordbook_add(text)
            return
        now = time.monotonic()
        if text == self.last_text and now - self.last_text_at < 1.2:
            return
        self.last_text, self.last_text_at = text, now
        self.start_translation(text)

    def start_wordbook_add(self, word):
        self.save_settings(quiet=True)
        existing = self.wordbook.find(word)
        if existing:
            preserved_word = str(existing["word"])
            preserved_translation = str(existing["translation"])
            saved = self.wordbook.add(word, "")
            self.finish_wordbook_add(
                preserved_word,
                preserved_translation,
                saved,
            )
            return
        self.busy = True
        self.active_task_kind = "wordbook"
        self.runtime_status.setText(f"正在把“{word[:24]}”加入单词本…")
        self.listen_status.setText("●  生成释义")
        self.listen_status.setStyleSheet(f"color:{COLORS['accent']};")
        # Alt+C uses the same user-entered prompt as normal translation.
        # build_wordbook_request_config only copies the saved profile so no
        # hidden dictionary prompt is injected and the saved profile is not
        # mutated.
        config = build_wordbook_request_config(self.config)

        def worker():
            try:
                translation = api_request(config, word, timeout=60)
                self.bridge.completed.emit(("wordbook_ok", word, translation))
            except Exception as exc:
                self.bridge.completed.emit(("wordbook_error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def finish_wordbook_add(
        self,
        word: str,
        translation: str,
        saved: bool,
    ):
        self.update_wordbook_count()
        if self.wordbook_dialog and isValid(self.wordbook_dialog):
            self.wordbook_dialog.refresh()
        if not saved:
            self.show_notice("单词本文件当前不可写，本次添加未能保存。")
            return
        entry = self.wordbook.find(word)
        count = int(entry.get("count", 1)) if entry else 1
        preserved_translation = (
            str(entry.get("translation", translation))
            if entry
            else translation
        )
        self.set_footer(
            f"“{word[:30]}”已加入单词本 · 第 {count} 次 ✓",
            COLORS["green"],
        )
        self.tray.showMessage(
            "已加入单词本",
            f"{word} · 第 {count} 次\n{preserved_translation}",
            QSystemTrayIcon.Information,
            4000,
        )

    def close_current_popup(self):
        popup = self.popup
        self.popup = None
        if popup and isValid(popup):
            popup.close()

    def show_selection_error_flash(self, shortcut: str):
        if self.error_flash and isValid(self.error_flash):
            self.error_flash.close()
        flash = SelectionErrorFlash(shortcut, cursor_position())
        self.error_flash = flash
        flash.destroyed.connect(
            lambda _obj=None, tracked=flash: self.clear_error_flash_reference(tracked)
        )
        flash.start()

    def clear_error_flash_reference(self, flash):
        if self.error_flash is flash:
            self.error_flash = None

    def track_popup(self, popup: TranslationPopup):
        self.popup = popup
        popup.destroyed.connect(
            lambda _obj=None, tracked=popup: self.clear_popup_reference(tracked)
        )

    def clear_popup_reference(self, popup):
        if self.popup is popup:
            self.popup = None
        if (
            self.pending_popup_translation
            and self.pending_popup_translation[0] is popup
        ):
            self.pending_popup_translation = None

    def show_notice(self, text):
        self.close_current_popup()
        popup = TranslationPopup(
            self, "取词提示", show_model_controls=False
        )
        self.track_popup(popup)
        popup.set_result(text, error=True)
        popup.show()

    def start_translation(self, text):
        self.save_settings(quiet=True)
        self.close_current_popup()
        popup = TranslationPopup(self, text)
        self.track_popup(popup)
        popup.show()
        self.request_popup_translation(popup, text)

    def request_popup_translation(
        self,
        popup: TranslationPopup,
        text: str,
    ):
        if not popup or not isValid(popup):
            return
        config = dict(self.config)
        profile = dict(self.active_profile())
        if self.busy:
            if self.active_task_kind == "translation":
                self.pending_popup_translation = (popup, text, config)
                popup.set_requesting(profile, queued=True)
            else:
                popup.set_result(
                    "当前有其他模型任务正在运行，请稍后切换模型。",
                    error=True,
                )
            return
        self.launch_popup_translation(popup, text, config)

    def launch_popup_translation(
        self,
        popup: TranslationPopup,
        text: str,
        config: dict,
    ):
        if not popup or not isValid(popup):
            return
        profile_id = str(config.get("active_profile_id", ""))
        profile = next(
            (
                dict(item)
                for item in config.get("profiles", [])
                if str(item.get("id")) == profile_id
            ),
            dict(self.active_profile()),
        )
        popup.set_requesting(profile)
        self.busy = True
        self.active_task_kind = "translation"
        self.runtime_status.setText("正在调用本地模型…")
        self.listen_status.setText("●  翻译中")
        self.listen_status.setStyleSheet(f"color:{COLORS['accent']};")

        def worker():
            try:
                result = api_request(config, text)
                self.bridge.completed.emit(("translation_ok", popup, result))
            except Exception as exc:
                self.bridge.completed.emit(("translation_error", popup, str(exc)))

        threading.Thread(target=worker, daemon=True).start()


STYLE = """
* {
    font-family: "Microsoft YaHei UI", "Segoe UI";
    font-size: 14px;
    font-weight: 400;
    color: #172033;
}
QWidget#root { background: #F4F6FA; }
QFrame#header {
    background: white;
    border-bottom: 1px solid #E1E6ED;
}
QLabel#logo, QLabel#smallLogo, QLabel#heroIcon {
    color: white;
    background: #5547E8;
    border-radius: 10px;
    font-weight: 700;
}
QLabel#brand { font-family: "Segoe UI"; font-size: 24px; font-weight: 700; }
QLabel#strapline {
    font-family: "Segoe UI";
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.2px;
    color: #98A2B3;
}
QLabel#version {
    color: #5547E8;
    background: #F0EEFF;
    border-radius: 8px;
    padding: 4px 8px;
    font-size: 12px;
    font-weight: 700;
}
QLabel#service, QLabel#listening {
    color: #0F8A6A;
    background: #EAF8F3;
    border-radius: 9px;
    padding: 7px 11px;
    font-weight: 600;
}
QFrame#hero {
    background: #F0EEFF;
    border: 1px solid #DDD8FF;
    border-radius: 14px;
}
QLabel#heroTitle, QLabel#sectionTitle {
    font-size: 18px;
    font-weight: 600;
}
QFrame#card, QFrame#popupShell {
    background: white;
    border: 1px solid #E1E6ED;
    border-radius: 15px;
}
QLabel#muted { color: #5D6B80; font-size: 13px; }
QLabel#fieldLabel { color: #3F4D61; font-size: 13px; font-weight: 600; }
QLabel#toggleTitle { font-weight: 600; }
QLineEdit, QComboBox {
    background: #FAFBFC;
    border: 1px solid #D9E0E8;
    border-radius: 9px;
    padding: 0 12px;
    selection-background-color: #5547E8;
}
QLineEdit:focus, QComboBox:focus {
    background: white;
    border: 2px solid #7C70F2;
}
QComboBox::drop-down { border: none; width: 24px; }
QComboBox QAbstractItemView {
    background: white;
    border: 1px solid #D9E0E8;
    selection-background-color: #F0EEFF;
    selection-color: #182230;
    padding: 5px;
}
QPushButton {
    min-width: 92px;
    border: 1px solid #D9E0E8;
    border-radius: 9px;
    padding: 0 15px;
    background: #F8F9FB;
    font-weight: 600;
}
QPushButton:hover { background: #EEF1F5; }
QPushButton[kind="primary"] {
    color: white;
    background: #5547E8;
    border: 1px solid #5547E8;
}
QPushButton[kind="primary"]:hover { background: #4638D5; }
QPushButton:disabled { color: #98A2B3; background: #EEF1F5; }
QFrame#hotkey {
    background: #F0EEFF;
    border: 1px solid #DDD8FF;
    border-radius: 12px;
}
QFrame#advancedRow {
    background: #F7F8FB;
    border: 1px solid #E1E6ED;
    border-radius: 10px;
}
QFrame#popupControls {
    background: #F7F8FB;
    border: 1px solid #E1E6ED;
    border-radius: 10px;
}
QLabel#popupModelInfo {
    color: #4B5A70;
    font-size: 12px;
    font-weight: 600;
}
QLabel#hotkeyValue {
    color: #5547E8;
    font-family: "Segoe UI";
    font-size: 23px;
    font-weight: 700;
}
QPushButton#dangerButton { color: #D92D20; }
QPushButton#profileButton, QPushButton#profileDangerButton {
    min-width: 0;
    padding: 0 8px;
}
QPushButton#profileDangerButton { color: #D92D20; }
QTableWidget#wordbookTable {
    background: white;
    alternate-background-color: #F8F9FC;
    border: 1px solid #D9E0E8;
    border-radius: 10px;
    gridline-color: #E7EAF0;
    selection-background-color: #E8E5FF;
    selection-color: #182230;
}
QTableWidget#wordbookTable QHeaderView::section {
    background: #F0EEFF;
    color: #475467;
    border: none;
    border-bottom: 1px solid #D9E0E8;
    padding: 10px;
    font-weight: 600;
}
QLabel#popupBrand { font-family: "Segoe UI"; font-weight: 700; font-size: 14px; }
QPushButton#iconButton {
    min-width: 30px;
    border: none;
    background: transparent;
    color: #667085;
    font-size: 22px;
}
QPushButton#iconButton:hover { background: #F1F3F6; }
QTextEdit#sourceText {
    color: #667085;
    background: #F8F9FB;
    border: 1px solid #E7EAF0;
    border-radius: 9px;
    padding: 8px;
}
QTextEdit#resultText {
    color: #182230;
    background: #FCFCFF;
    border: 1px solid #DCDFF0;
    border-radius: 9px;
    padding: 10px;
}
QTextEdit#resultText[error="true"] {
    color: #D92D20;
    background: #FFF9F8;
    border-color: #F3C7C2;
}
QTextEdit#promptEditor {
    color: #182230;
    background: #FAFBFC;
    border: 1px solid #D9E0E8;
    border-radius: 9px;
    padding: 10px;
}
QTextEdit#promptEditor:focus { border: 2px solid #7C70F2; }
QKeySequenceEdit, QDoubleSpinBox {
    background: #FAFBFC;
    border: 1px solid #D9E0E8;
    border-radius: 9px;
    padding: 0 10px;
}
QKeySequenceEdit:focus, QDoubleSpinBox:focus {
    background: white;
    border: 2px solid #7C70F2;
}
QFrame#divider { color: #E7EAF0; }
"""


def run_export_self_test():
    target = PROGRAM_ROOT / "_self-test-exports"
    target.mkdir(parents=True, exist_ok=True)
    sample_store = WordbookStore(target / "WordBook")
    sample_store.entries = []
    sample_store.add("acetone", "丙酮")
    sample_store.add("polymer", "聚合物")
    sample_store.add("acetone", "丙酮")
    sample_store.add("acetone", "丙酮")
    if next(item for item in sample_store.entries if item["word"] == "acetone")[
        "count"
    ] != 3:
        raise RuntimeError("Word count self-test failed")
    if not sample_store.update_entry("polymer", "polymerization", "聚合反应"):
        raise RuntimeError("Wordbook edit self-test failed")
    edited = next(
        item for item in sample_store.entries if item["word"] == "polymerization"
    )
    if edited["translation"] != "聚合反应" or int(edited["count"]) != 1:
        raise RuntimeError("Wordbook edit persistence self-test failed")
    sample_store.add("volatility", "波动性")
    if not sample_store.update_entry(
        "volatility", "volatility", "挥发性"
    ):
        raise RuntimeError("Wordbook manual correction self-test failed")
    sample_store.add("volatility", "波动性")
    preserved = sample_store.find("volatility")
    if (
        not preserved
        or preserved["translation"] != "挥发性"
        or int(preserved["count"]) != 2
    ):
        raise RuntimeError(
            "Repeated word overwrote the manually corrected translation"
        )
    sample_entries = [dict(item) for item in sample_store.entries]
    sample_store.entries.extend(
        [
            {
                "word": f"shard-test-{index:04d}",
                "translation": f"分片测试词条 {index}",
                "count": 1,
                "first_added_at": "2026-07-25 09:00:00",
                "last_added_at": "2026-07-25 18:00:00",
            }
            for index in range(998)
        ]
    )
    if not sample_store.save():
        raise RuntimeError("Wordbook shard save failed")
    shard_files = sorted(sample_store.directory.glob("wordbook_*.csv"))
    if len(shard_files) != 3:
        raise RuntimeError("Expected three wordbook CSV shards")
    reloaded = WordbookStore(sample_store.directory)
    if len(reloaded.entries) != 1001:
        raise RuntimeError("Wordbook shard reload failed")
    reloaded_volatility = reloaded.find("volatility")
    if (
        not reloaded_volatility
        or reloaded_volatility["translation"] != "挥发性"
        or int(reloaded_volatility["count"]) != 2
    ):
        raise RuntimeError(
            "Corrected wordbook translation was not persisted"
        )
    export_wordbook_csv(sample_entries, target / "wordbook-export.csv")
    export_wordbook_xlsx(sample_entries, target / "wordbook-export.xlsx")
    export_wordbook_pdf(sample_entries, target / "wordbook-export.pdf")
    many_entries = sample_entries + [
        {
            "word": f"sample-{index:03d}",
            "translation": f"用于分页验证的示例词条 {index}",
            "count": index % 7 + 1,
            "first_added_at": f"2026-07-{index % 28 + 1:02d} 09:00:00",
            "last_added_at": f"2026-07-{index % 28 + 1:02d} 18:00:00",
        }
        for index in range(80)
    ]
    export_wordbook_pdf(many_entries, target / "wordbook-export-many.pdf")


def run_prompt_self_test():
    if DEFAULT_PROFILE["prompt"] != "":
        raise RuntimeError("DEFAULT_PROFILE prompt is not blank")

    marker = "ELECTROCHEMISTRY_DOMAIN_MARKER"
    selected_text = "volatility"
    target_language = "简体中文"
    fixture_prompt = f"{marker}\\n第二行：{{target_language}}\\n{{text}}"
    expected_user_prompt = (
        f"{marker}\n第二行：{target_language}\n{selected_text}"
    )

    config = dict(DEFAULT_PROFILE)
    config["prompt"] = fixture_prompt
    config["target_language"] = target_language
    original_config = dict(config)

    built_prompt = build_user_prompt(config, selected_text)
    if built_prompt != expected_user_prompt:
        raise RuntimeError("build_user_prompt did not normalize the user prompt")
    if (
        "\\n" in built_prompt
        or "{target_language}" in built_prompt
        or "{text}" in built_prompt
    ):
        raise RuntimeError("User prompt still contains literal escapes/placeholders")
    if (
        built_prompt.count(marker) != 1
        or built_prompt.count(target_language) != 1
        or built_prompt.count(selected_text) != 1
    ):
        raise RuntimeError("User prompt placeholders/text were not inserted exactly once")
    if config != original_config:
        raise RuntimeError("build_user_prompt mutated the caller config")

    if (
        build_user_prompt(dict(DEFAULT_PROFILE), selected_text) != selected_text
        or build_user_prompt({}, selected_text) != selected_text
    ):
        raise RuntimeError("Empty user prompt did not return exactly the selected text")

    append_prompt = f"{marker}\\n只规定术语，不添加其他要求"
    expected_appended = f"{marker}\n只规定术语，不添加其他要求\n{selected_text}"
    appended = build_user_prompt(
        dict(DEFAULT_PROFILE, prompt=append_prompt), selected_text
    )
    if appended != expected_appended:
        raise RuntimeError("Non-empty prompt without {text} did not append the selected text")
    if appended.count(selected_text) != 1:
        raise RuntimeError("Selected text was not included exactly once")
    for built_in_prose in (
        "[必须遵守的翻译要求]",
        "请严格执行下面的翻译要求",
        "Translate this from",
        "English:",
        "英汉词典",
    ):
        if built_in_prose in appended:
            raise RuntimeError("Program-authored instruction prose leaked into the prompt")

    literal_selected_text = "line\\nsecond"
    if (
        build_user_prompt(dict(DEFAULT_PROFILE), literal_selected_text)
        != literal_selected_text
    ):
        raise RuntimeError("Selected text was decoded instead of being sent verbatim")

    missing_profile = normalize_config(
        {
            "profiles": [
                {
                    "id": "missing-prompt",
                    "api_base": "http://127.0.0.1:11434/v1",
                }
            ]
        }
    )
    if (
        missing_profile["profiles"][0]["prompt"] != ""
        or missing_profile["prompt"] != ""
    ):
        raise RuntimeError("Missing prompt did not normalize to empty")

    saved_prompt = "USER_SAVED_PROMPT_MUST_BE_PRESERVED"
    preserved = normalize_config(
        {
            "profiles": [
                {
                    "id": "saved-prompt",
                    "prompt": saved_prompt,
                }
            ]
        }
    )
    if (
        preserved["profiles"][0]["prompt"] != saved_prompt
        or preserved["prompt"] != saved_prompt
    ):
        raise RuntimeError("Existing non-empty user prompt was altered during normalization")

    chat_config = dict(DEFAULT_PROFILE)
    chat_config.update(
        {
            "api_mode": API_MODE_CHAT_COMPLETIONS,
            "model": "user-only-chat-model",
            "target_language": target_language,
            "temperature": 0.4,
            "top_p": 0.7,
            "prompt": fixture_prompt,
        }
    )
    chat_payload = build_chat_payload(chat_config, selected_text)
    if "messages" not in chat_payload or "prompt" in chat_payload:
        raise RuntimeError("Chat payload shape changed")
    if len(chat_payload["messages"]) != 1:
        raise RuntimeError("Chat payload must contain exactly one user message")
    chat_message = chat_payload["messages"][0]
    if (
        chat_message["role"] != "user"
        or chat_message["content"] != expected_user_prompt
    ):
        raise RuntimeError("Chat payload did not use the user-built prompt as one user message")
    if any(item.get("role") == "system" for item in chat_payload["messages"]):
        raise RuntimeError("Chat payload contains a program-authored system message")
    if (
        chat_payload["model"] != "user-only-chat-model"
        or chat_payload["temperature"] != 0.4
        or chat_payload["top_p"] != 0.7
        or chat_payload["stream"] is not False
    ):
        raise RuntimeError("Chat payload non-prompt fields changed")
    if "[必须遵守的翻译要求]" in chat_message["content"]:
        raise RuntimeError("Chat payload contains the built-in reinforcement label")

    completion_config = dict(DEFAULT_PROFILE)
    completion_config.update(
        {
            "api_mode": API_MODE_COMPLETIONS,
            "model": "user-only-completion-model",
            "target_language": target_language,
            "prompt": fixture_prompt,
        }
    )
    completion_payload = build_completion_payload(
        completion_config, selected_text
    )
    expected_completion_payload = {
        "model": "user-only-completion-model",
        "prompt": expected_user_prompt,
        "temperature": 0.0,
        "top_k": 1,
        "max_tokens": 512,
        "stream": False,
    }
    if completion_payload != expected_completion_payload:
        raise RuntimeError("Completions payload did not use the same user-built raw prompt")
    if "messages" in completion_payload or "system" in completion_payload:
        raise RuntimeError("Completions payload leaked Chat fields")
    if completion_payload["prompt"] != chat_message["content"]:
        raise RuntimeError("Chat and Completions did not share the same user-built prompt")
    if "Translate this from" in completion_payload["prompt"]:
        raise RuntimeError("Completions generated the removed official template")

    wordbook_config = dict(DEFAULT_PROFILE)
    wordbook_config.update(
        {
            "api_mode": API_MODE_COMPLETIONS,
            "model": "user-only-wordbook-model",
            "target_language": target_language,
            "temperature": 0.8,
            "top_p": 0.6,
            "prompt": "USER_WORDBOOK_PROMPT_ONLY",
        }
    )
    wordbook_before = dict(wordbook_config)
    wordbook_request = build_wordbook_request_config(wordbook_config)
    if wordbook_request is wordbook_config:
        raise RuntimeError("Wordbook request config was not copied")
    if wordbook_request != wordbook_before:
        raise RuntimeError("Wordbook request config injected non-user settings")
    if wordbook_config != wordbook_before:
        raise RuntimeError("Wordbook request mutated the saved profile")
    wordbook_payload = build_api_payload(wordbook_request, selected_text)
    expected_wordbook_prompt = build_user_prompt(
        wordbook_before, selected_text
    )
    if (
        wordbook_payload["prompt"] != expected_wordbook_prompt
        or "英汉词典" in wordbook_payload["prompt"]
        or "messages" in wordbook_payload
        or "system" in wordbook_payload
    ):
        raise RuntimeError("Wordbook request injected a hidden dictionary/system prompt")

    (PROGRAM_ROOT / "prompt-selftest.log").write_text(
        "passed "
        f"default_prompt_blank={DEFAULT_PROFILE['prompt'] == ''} "
        f"normalized_prompt_exact={built_prompt == expected_user_prompt} "
        f"empty_prompt_returns_text={build_user_prompt(dict(DEFAULT_PROFILE), selected_text) == selected_text} "
        "no_text_placeholder_append=true "
        "chat_messages=1 "
        f"chat_completion_prompt_equal={completion_payload['prompt'] == chat_message['content']} "
        "wordbook_copied_no_hidden_prompt=true "
        "missing_prompt_normalizes_empty=true "
        "saved_prompt_preserved=true",
        encoding="utf-8",
    )

def run_api_mode_self_test():
    base = "http://127.0.0.1:12349/v1"

    if DEFAULT_PROFILE.get("enable_thinking") is not True:
        raise RuntimeError("DEFAULT_PROFILE enable_thinking did not default to True")
    if "enable_thinking" not in PROFILE_KEYS:
        raise RuntimeError("enable_thinking is not persisted as a profile field")

    legacy_thinking_config = normalize_config(
        {
            "profiles": [
                {
                    "id": "legacy-thinking-profile",
                    "name": "Legacy Thinking Profile",
                }
            ],
            "active_profile_id": "legacy-thinking-profile",
        }
    )
    if (
        legacy_thinking_config["profiles"][0]["enable_thinking"] is not True
        or legacy_thinking_config["enable_thinking"] is not True
    ):
        raise RuntimeError("Legacy missing enable_thinking did not normalize to True")

    thinking_profiles = [
        {
            "id": "thinking-on-profile",
            "name": "Thinking On Profile",
            "enable_thinking": True,
        },
        {
            "id": "thinking-off-profile",
            "name": "Thinking Off Profile",
            "enable_thinking": False,
        },
    ]
    explicit_thinking_config = normalize_config(
        {
            "profiles": thinking_profiles,
            "active_profile_id": "thinking-off-profile",
        }
    )
    if [
        profile["enable_thinking"]
        for profile in explicit_thinking_config["profiles"]
    ] != [True, False]:
        raise RuntimeError("Per-profile enable_thinking values were not preserved")
    if explicit_thinking_config["enable_thinking"] is not False:
        raise RuntimeError("Active profile enable_thinking was not copied to config")
    active_thinking_config = normalize_config(
        {
            "profiles": thinking_profiles,
            "active_profile_id": "thinking-on-profile",
        }
    )
    if active_thinking_config["enable_thinking"] is not True:
        raise RuntimeError("Active thinking-on profile did not mirror True")

    legacy_config = normalize_config(
        {
            "profiles": [
                {
                    "id": "legacy-profile",
                    "name": "Legacy Profile",
                    "api_base": base,
                    "model": "legacy-model",
                    "target_language": "简体中文",
                }
            ]
        }
    )
    if (
        legacy_config["api_mode"] != API_MODE_CHAT_COMPLETIONS
        or legacy_config["profiles"][0]["api_mode"]
        != API_MODE_CHAT_COMPLETIONS
    ):
        raise RuntimeError("Legacy profile did not normalize to chat_completions")

    mixed_config = normalize_config(
        {
            "profiles": [
                {
                    "id": "chat-profile",
                    "name": "Chat Profile",
                    "api_mode": API_MODE_CHAT_COMPLETIONS,
                },
                {
                    "id": "raw-profile",
                    "name": "Raw Profile",
                    "api_mode": API_MODE_COMPLETIONS,
                },
                {
                    "id": "invalid-profile",
                    "name": "Invalid Profile",
                    "api_mode": "not-a-real-mode",
                },
            ],
            "active_profile_id": "raw-profile",
        }
    )
    profile_modes = [profile["api_mode"] for profile in mixed_config["profiles"]]
    if profile_modes != [
        API_MODE_CHAT_COMPLETIONS,
        API_MODE_COMPLETIONS,
        API_MODE_CHAT_COMPLETIONS,
    ]:
        raise RuntimeError("Per-profile api_mode normalization failed")
    if mixed_config["api_mode"] != API_MODE_COMPLETIONS:
        raise RuntimeError("Active profile api_mode was not copied to config")

    flat_legacy = normalize_config(
        {"api_base": base, "model": "legacy-model", "api_mode": "invalid"}
    )
    if flat_legacy["api_mode"] != API_MODE_CHAT_COMPLETIONS:
        raise RuntimeError("Flat legacy config did not normalize api_mode")

    chat_config = dict(DEFAULT_PROFILE)
    chat_config.update(
        {
            "api_base": base,
            "model": "hy-mt2",
            "api_mode": API_MODE_CHAT_COMPLETIONS,
            "target_language": "简体中文",
            "temperature": 0.2,
            "top_p": 0.9,
        }
    )
    raw_config = dict(DEFAULT_PROFILE)
    raw_config.update(
        {
            "api_base": base,
            "model": "milmmt",
            "api_mode": API_MODE_COMPLETIONS,
            "target_language": "简体中文",
        }
    )

    toggle_text = "The reaction is complete.\r\nKeep this selected text byte-exact."
    toggle_prompt = "USER_PROMPT_BYTES：{text}\n第二行保持原样"
    thinking_on_config = dict(
        chat_config,
        enable_thinking=True,
        prompt=toggle_prompt,
    )
    thinking_off_config = dict(
        chat_config,
        enable_thinking=False,
        prompt=toggle_prompt,
    )
    legacy_chat_config = dict(chat_config, prompt=toggle_prompt)
    legacy_chat_config.pop("enable_thinking", None)
    thinking_on_prompt = build_user_prompt(thinking_on_config, toggle_text)
    thinking_off_prompt = build_user_prompt(thinking_off_config, toggle_text)
    if thinking_on_prompt.encode("utf-8") != thinking_off_prompt.encode("utf-8"):
        raise RuntimeError("Thinking toggle changed user prompt bytes")

    expected_toggle_chat_payload = {
        "model": "hy-mt2",
        "messages": [{"role": "user", "content": thinking_on_prompt}],
        "temperature": 0.2,
        "top_p": 0.9,
        "stream": False,
    }
    thinking_on_payload = build_api_payload(thinking_on_config, toggle_text)
    legacy_chat_payload = build_api_payload(legacy_chat_config, toggle_text)
    if (
        thinking_on_payload != expected_toggle_chat_payload
        or legacy_chat_payload != expected_toggle_chat_payload
    ):
        raise RuntimeError("Enabled/legacy Chat payload gained thinking control fields")
    for payload_name, payload in (
        ("enabled", thinking_on_payload),
        ("legacy", legacy_chat_payload),
    ):
        if "reasoning_effort" in payload or "chat_template_kwargs" in payload:
            raise RuntimeError(
                f"{payload_name} Chat payload contains disable-thinking fields"
            )

    expected_thinking_off_payload = dict(
        expected_toggle_chat_payload,
        reasoning_effort="none",
        chat_template_kwargs={"enable_thinking": False},
    )
    thinking_off_payload = build_api_payload(thinking_off_config, toggle_text)
    if thinking_off_payload != expected_thinking_off_payload:
        raise RuntimeError("Disabled Chat payload does not match the exact requested fields")
    if (
        thinking_off_payload["model"] != thinking_on_payload["model"]
        or thinking_off_payload["messages"] != thinking_on_payload["messages"]
        or thinking_off_payload["temperature"] != thinking_on_payload["temperature"]
        or thinking_off_payload["top_p"] != thinking_on_payload["top_p"]
        or thinking_off_payload["stream"] != thinking_on_payload["stream"]
    ):
        raise RuntimeError("Disabling thinking changed existing Chat payload fields")

    if api_mode_path(chat_config) != "/chat/completions":
        raise RuntimeError("Chat mode selected the wrong path")
    if api_mode_path(raw_config) != "/completions":
        raise RuntimeError("Completions mode selected the wrong path")
    if api_endpoint(chat_config) != f"{base}/chat/completions":
        raise RuntimeError("Chat endpoint construction failed")
    if api_endpoint(raw_config) != f"{base}/completions":
        raise RuntimeError("Completions endpoint construction failed")

    ollama_chat_endpoint = endpoint(
        "http://127.0.0.1:11434", "/chat/completions"
    )
    ollama_completion_endpoint = endpoint(
        "http://127.0.0.1:11434", "/completions"
    )
    if ollama_chat_endpoint != "http://127.0.0.1:11434/v1/chat/completions":
        raise RuntimeError("Ollama Chat endpoint did not auto-append /v1")
    if ollama_completion_endpoint != "http://127.0.0.1:11434/v1/completions":
        raise RuntimeError("Ollama Completions endpoint did not auto-append /v1")
    if endpoint(base, "/chat/completions") != f"{base}/chat/completions":
        raise RuntimeError("Existing /v1 base was duplicated for Chat mode")
    if endpoint(base, "/completions") != f"{base}/completions":
        raise RuntimeError("Existing /v1 base was duplicated for Completions mode")

    for name in globals():
        if name.startswith("CONNECTION_PROBE_"):
            raise RuntimeError("Production code still defines a built-in CONNECTION_PROBE_* constant")

    for probe_config in (chat_config, raw_config):
        if connection_probe_text(probe_config) != build_user_prompt(probe_config, ""):
            raise RuntimeError(
                "Connection probe did not use build_user_prompt(config, \"\")"
            )

    if connection_probe_text(chat_config) != "" or connection_probe_text(raw_config) != "":
        raise RuntimeError("Blank user prompt did not produce an empty connection probe")

    probe_template = "USER_PROBE_TEMPLATE\n{text}"
    probe_template_config = dict(raw_config)
    probe_template_config["prompt"] = probe_template
    expected_empty_text_probe = "USER_PROBE_TEMPLATE\n"
    if connection_probe_text(probe_template_config) != expected_empty_text_probe:
        raise RuntimeError(
            "Connection probe did not substitute an empty selected text into {text}"
        )

    probe_append_config = dict(chat_config)
    probe_append_config["prompt"] = "USER_PROBE_ONLY"
    expected_append_probe = build_user_prompt(probe_append_config, "")
    prebuilt_chat_probe = build_chat_payload(
        probe_append_config,
        "",
        prebuilt_prompt=connection_probe_text(probe_append_config),
    )
    if prebuilt_chat_probe["messages"][0]["content"] != expected_append_probe:
        raise RuntimeError("Connection test rebuilt or appended the user prompt")

    prebuilt_completion_probe = build_completion_payload(
        probe_template_config,
        "",
        prebuilt_prompt=connection_probe_text(probe_template_config),
    )
    if prebuilt_completion_probe["prompt"] != expected_empty_text_probe:
        raise RuntimeError("Connection test rebuilt the {text} probe template")

    built_in_probe_fragments = (
        "这是一条连接测试消息",
        "This is a connection test message",
        "请只回复“连接成功”",
        "return only the translation",
        "HTTP 请求成功；模型未生成文本",
        "连接已建立",
    )
    for probe_config in (chat_config, raw_config, probe_template_config):
        probe = connection_probe_text(probe_config)
        if any(fragment in probe for fragment in built_in_probe_fragments):
            raise RuntimeError("Connection probe contains a built-in diagnostic sentence")

    probe_credential_config = dict(raw_config)
    probe_credential_config["api_key"] = "PROBE_SECRET_MUST_NOT_LEAK"
    completion_probe = connection_probe_text(probe_credential_config)
    if (
        "PROBE_SECRET_MUST_NOT_LEAK" in completion_probe
        or base in completion_probe
        or probe_credential_config["model"] in completion_probe
    ):
        raise RuntimeError("Connection probe leaked request credentials")

    chat_text = "The reaction is complete."
    chat_payload = build_chat_payload(chat_config, chat_text)
    if "messages" not in chat_payload or "prompt" in chat_payload:
        raise RuntimeError("Chat payload shape changed")
    if (
        len(chat_payload["messages"]) != 1
        or chat_payload["messages"][0]["role"] != "user"
        or chat_payload["messages"][0]["content"] != chat_text
    ):
        raise RuntimeError("Chat payload did not use one user message with the selected text")
    if any(item.get("role") == "system" for item in chat_payload["messages"]):
        raise RuntimeError("Chat payload contains a system message")
    if "[必须遵守的翻译要求]" in chat_payload["messages"][0]["content"]:
        raise RuntimeError("Chat payload contains the built-in reinforcement label")

    raw_text = "The reaction is complete."
    raw_payload = build_completion_payload(raw_config, raw_text)
    expected_raw_payload = {
        "model": "milmmt",
        "prompt": raw_text,
        "temperature": 0.0,
        "top_k": 1,
        "max_tokens": 512,
        "stream": False,
    }
    if raw_payload != expected_raw_payload:
        raise RuntimeError("Completions payload does not match the spec")
    thinking_off_raw_config = dict(raw_config, enable_thinking=False)
    thinking_off_raw_payload = build_api_payload(thinking_off_raw_config, raw_text)
    if thinking_off_raw_payload != expected_raw_payload:
        raise RuntimeError("Thinking toggle changed the six-field Completions payload")
    if "messages" in raw_payload or "system" in raw_payload:
        raise RuntimeError("Completions payload leaked chat fields")
    if raw_payload["prompt"] != chat_payload["messages"][0]["content"]:
        raise RuntimeError("Completions prompt differs from the Chat user message")
    if "Translate this from" in raw_payload["prompt"] or "English:" in raw_payload["prompt"]:
        raise RuntimeError("Completions generated the removed official template")

    japanese_config = dict(raw_config)
    japanese_config["target_language"] = "日语"
    japanese_prompt = build_completion_payload(japanese_config, "Hello")["prompt"]
    if japanese_prompt != "Hello":
        raise RuntimeError("Completions generated a template or injected target language")

    marker = "CUSTOM_USER_PROMPT_MARKER"
    marker_config = dict(raw_config)
    marker_config["prompt"] = marker
    marker_payload = build_completion_payload(marker_config, raw_text)
    expected_marker_prompt = f"{marker}\n{raw_text}"
    if marker_payload["prompt"] != expected_marker_prompt:
        raise RuntimeError("Completions did not use the user-entered prompt")

    normal_marker_dispatch = build_api_payload(marker_config, raw_text)
    if (
        "prompt" not in normal_marker_dispatch
        or normal_marker_dispatch["prompt"] != expected_marker_prompt
    ):
        raise RuntimeError("Normal Completions dispatch lost the user-entered prompt")

    marker_before = dict(marker_config)
    marker_wordbook_config = build_wordbook_request_config(marker_config)
    if marker_wordbook_config is marker_config:
        raise RuntimeError("Wordbook request did not copy the saved profile")
    if marker_wordbook_config != marker_before:
        raise RuntimeError("Wordbook request injected settings beyond the saved profile")
    if marker_config != marker_before:
        raise RuntimeError("Wordbook request mutated the saved profile")
    wordbook_payload = build_api_payload(marker_wordbook_config, "volatility")
    if (
        "prompt" not in wordbook_payload
        or "messages" in wordbook_payload
        or "system" in wordbook_payload
        or wordbook_payload["prompt"] != expected_marker_prompt.replace(raw_text, "volatility")
        or "英汉词典" in wordbook_payload["prompt"]
    ):
        raise RuntimeError("Wordbook request lost the user prompt or injected dictionary prose")

    thinking_wordbook_source = dict(
        chat_config,
        enable_thinking=False,
        prompt="USER_WORDBOOK_THINKING_PROMPT {text}",
    )
    thinking_wordbook_before = dict(thinking_wordbook_source)
    thinking_wordbook_config = build_wordbook_request_config(
        thinking_wordbook_source
    )
    if (
        thinking_wordbook_config is thinking_wordbook_source
        or thinking_wordbook_config["enable_thinking"] is not False
        or thinking_wordbook_config != thinking_wordbook_before
    ):
        raise RuntimeError("Wordbook copy did not preserve disabled thinking")
    thinking_wordbook_payload = build_api_payload(
        thinking_wordbook_config, "volatility"
    )
    if (
        thinking_wordbook_payload.get("reasoning_effort") != "none"
        or thinking_wordbook_payload.get("chat_template_kwargs")
        != {"enable_thinking": False}
    ):
        raise RuntimeError("Wordbook Chat payload lost disabled-thinking fields")
    if thinking_wordbook_source != thinking_wordbook_before:
        raise RuntimeError("Wordbook thinking request mutated the source profile")
    thinking_wordbook_config["enable_thinking"] = True
    if thinking_wordbook_source["enable_thinking"] is not False:
        raise RuntimeError("Wordbook thinking config was not an independent copy")

    if build_api_payload(chat_config, raw_text) != chat_payload:
        raise RuntimeError("API payload dispatch did not preserve chat mode")
    invalid_mode_config = dict(raw_config)
    invalid_mode_config["api_mode"] = "invalid"
    invalid_mode_payload = build_api_payload(invalid_mode_config, raw_text)
    if "messages" not in invalid_mode_payload:
        raise RuntimeError("Invalid api_mode did not fall back to chat_completions")

    if extract_chat_text(
        {"choices": [{"message": {"content": "  你好  "}}]}
    ) != "你好":
        raise RuntimeError("Chat response extraction failed")
    if extract_completion_text(
        {"choices": [{"text": "  你好  "}]}
    ) != "你好":
        raise RuntimeError("Completions response extraction failed")
    if extract_api_text(
        raw_config,
        {"choices": [{"text": "译文"}]},
    ) != "译文":
        raise RuntimeError("Completions response dispatch failed")

    malformed_chat_responses = (
        {},
        {"choices": []},
        {"choices": [{}]},
        {"choices": [{"message": {}}]},
        {"choices": [{"message": {"content": ""}}]},
        {"choices": [{"message": {"content": "   "}}]},
        {"choices": [{"message": {"content": None}}]},
    )
    malformed_completion_responses = (
        {},
        {"choices": []},
        {"choices": [{}]},
        {"choices": [{"text": ""}]},
        {"choices": [{"text": "   "}]},
        {"choices": [{"text": None}]},
    )
    for extractor, malformed_responses in (
        (extract_chat_text, malformed_chat_responses),
        (extract_completion_text, malformed_completion_responses),
    ):
        for malformed in malformed_responses:
            try:
                extractor(malformed)
            except RuntimeError:
                continue
            raise RuntimeError("Empty/malformed response did not raise RuntimeError")

    screenshot_empty_completion = {
        "choices": [{"text": "", "finish_reason": "stop"}],
        "usage": {
            "completion_tokens": 1,
            "prompt_tokens": 1015,
            "prompt_tokens_details": {"cached_tokens": 989},
        },
    }
    try:
        extract_completion_text(screenshot_empty_completion)
    except RuntimeError:
        pass
    else:
        raise RuntimeError(
            "Screenshot-shaped empty completion did not raise RuntimeError "
            "for the default extractor"
        )

    empty_chat_response = {
        "choices": [{"message": {"content": ""}, "finish_reason": "stop"}]
    }
    if (
        extract_chat_text(empty_chat_response, allow_empty_response=True) != ""
        or extract_api_text(
            chat_config, empty_chat_response, allow_empty_response=True
        )
        != ""
    ):
        raise RuntimeError(
            "Chat connection test did not accept empty content as transport success"
        )

    if (
        extract_completion_text(
            screenshot_empty_completion, allow_empty_response=True
        )
        != ""
        or extract_api_text(
            raw_config,
            screenshot_empty_completion,
            allow_empty_response=True,
        )
        != ""
    ):
        raise RuntimeError(
            "Completions connection test did not accept the screenshot-shaped "
            "empty completion as transport success"
        )

    if (
        extract_chat_text(
            {"choices": [{"message": {"content": "  你好  "}}]},
            allow_empty_response=True,
        )
        != "你好"
        or extract_completion_text(
            {"choices": [{"text": "  你好  "}]},
            allow_empty_response=True,
        )
        != "你好"
        or extract_api_text(
            raw_config,
            {"choices": [{"text": "译文"}]},
            allow_empty_response=True,
        )
        != "译文"
    ):
        raise RuntimeError(
            "allow_empty_response changed non-empty response extraction"
        )

    original_urlopen = urllib.request.urlopen

    class EmptyApiResponse:
        def __init__(self, payload):
            self.payload = payload

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def read(self, _limit=-1):
            return json.dumps(self.payload, ensure_ascii=False).encode("utf-8")

    for request_config, empty_response in (
        (chat_config, empty_chat_response),
        (raw_config, screenshot_empty_completion),
    ):
        urllib.request.urlopen = (
            lambda request, timeout=None, _response=empty_response: EmptyApiResponse(
                _response
            )
        )
        try:
            try:
                api_request(request_config, "", timeout=1)
            except RuntimeError:
                pass
            else:
                raise RuntimeError(
                    "Default api_request accepted an empty model response"
                )
            if api_request(
                request_config,
                "",
                timeout=1,
                allow_empty_response=True,
            ) != "":
                raise RuntimeError(
                    "allow_empty_response api_request did not return empty text"
                )
        finally:
            urllib.request.urlopen = original_urlopen

    thinking_dialog = AdvancedSettingsDialog(
        dict(chat_config, enable_thinking=False)
    )
    try:
        initial_dialog_values = thinking_dialog.values()
        if initial_dialog_values.get("enable_thinking") is not False:
            raise RuntimeError("Advanced dialog did not return the initial False value")
        dialog_labels = [
            label.text() for label in thinking_dialog.findChildren(QLabel)
        ]
        if "开启思考" not in dialog_labels:
            raise RuntimeError("Advanced dialog is missing the thinking-toggle title")
        if not any(
            "跟随模型/服务默认" in label
            and "Chat Completions" in label
            and "服务端支持" in label
            for label in dialog_labels
        ):
            raise RuntimeError("Advanced dialog thinking-toggle explanation is incomplete")
        thinking_dialog.reset_defaults()
        if thinking_dialog.values().get("enable_thinking") is not True:
            raise RuntimeError("Advanced dialog reset did not restore thinking to True")
    finally:
        thinking_dialog.close()

    (PROGRAM_ROOT / "api-mode-selftest.log").write_text(
        "passed "
        "legacy_normalized=chat_completions "
        "per_profile_modes=chat_completions,completions,chat_completions "
        f"chat_endpoint={api_endpoint(chat_config)} "
        f"completions_endpoint={api_endpoint(raw_config)} "
        "chat_payload_messages=1 "
        f"completions_prompt_exact={raw_payload == expected_raw_payload} "
        "completions_uses_selected_text_only=true "
        "custom_user_prompt_included=true "
        "wordbook_request_copied_without_injection=true "
        "thinking_profiles=legacy_true,explicit_false,active_mirrored "
        "thinking_chat_payload=on_unchanged,legacy_unchanged,off_exact "
        "thinking_completions_payload=six_fields_unchanged "
        "thinking_prompt_bytes=unchanged "
        "thinking_wordbook=preserved_false,copied,no_mutation "
        "thinking_dialog=initial_false,reset_true "
        "ollama_v1_autoappend=chat,completions "
        "connection_probe=build_user_prompt_empty_text,no_builtin_probe,no_credentials "
        "response_extraction=chat,completions "
        "empty_connection_response=strict_default,chat_allow_empty,completions_allow_empty "
        "malformed_responses=RuntimeError",
        encoding="utf-8",
    )


def main():
    if not ensure_administrator():
        return
    app = QApplication([])
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("NoWr")
    app.setQuitOnLastWindowClosed(False)
    ui_font = QFont("Microsoft YaHei UI", 10, QFont.Normal)
    ui_font.setHintingPreference(QFont.PreferFullHinting)
    ui_font.setStyleStrategy(QFont.PreferAntialias)
    app.setFont(ui_font)
    app.setWindowIcon(application_icon())
    app.setStyleSheet(STYLE)
    if "--self-test-exports" in sys.argv:
        run_export_self_test()
        return
    if "--self-test-api-modes" in sys.argv:
        run_api_mode_self_test()
        return
    if "--self-test-prompt" in sys.argv:
        run_prompt_self_test()
        run_api_mode_self_test()
        return
    window = MainWindow()
    app.aboutToQuit.connect(window.unregister_global_hotkeys)
    if "--self-test-popup" in sys.argv:
        diagnostic_path = PROGRAM_ROOT / "popup-selftest.log"
        try:
            popup = TranslationPopup(
                window,
                "The catalyst significantly improved the selectivity of the reaction.",
            )
            window.track_popup(popup)
            popup.set_result("该催化剂显著提高了反应的选择性。")
            popup.show()
            def capture_popup_selftest():
                area = QApplication.primaryScreen().availableGeometry()
                geometry = popup.geometry()
                right_gap = (
                    area.x() + area.width()
                    - geometry.x()
                    - geometry.width()
                )
                bottom_gap = (
                    area.y() + area.height()
                    - geometry.y()
                    - geometry.height()
                )
                profiles = (
                    popup.profile_selector.count()
                    if popup.profile_selector
                    else 0
                )
                source_font_size = popup.source_font_selector.currentData()
                translation_font_size = (
                    popup.translation_font_selector.currentData()
                )
                selector_width = popup.source_font_selector.width()
                selector_required_width = (
                    popup.source_font_selector.fontMetrics()
                    .horizontalAdvance("24 pt")
                    + 42
                )
                popup.grab().save(
                    str(PROGRAM_ROOT / "popup-selftest.png"), "PNG"
                )
                previous_cursor_position = QCursor.pos()
                QCursor.setPos(geometry.center())
                window.close_popup_for_outside_click(QCursor.pos())
                inside_click_kept = window.popup is popup
                QCursor.setPos(previous_cursor_position)
                outside_point = (area.x(), area.y())
                window.close_popup_for_outside_click(outside_point)
                outside_click_closed = window.popup is None
                diagnostic_path.write_text(
                    "shown "
                    f"geometry={geometry.getRect()} "
                    f"right_gap={right_gap} bottom_gap={bottom_gap} "
                    f"profiles={profiles} "
                    "source_font="
                    f"{source_font_size} "
                    "translation_font="
                    f"{translation_font_size} "
                    f"selector_width={selector_width} "
                    f"selector_required_width={selector_required_width} "
                    "selector_text_fits="
                    f"{selector_width >= selector_required_width} "
                    f"inside_click_kept={inside_click_kept} "
                    f"outside_click_closed={outside_click_closed}",
                    encoding="utf-8",
                )

            QTimer.singleShot(700, capture_popup_selftest)
        except Exception:
            diagnostic_path.write_text(traceback.format_exc(), encoding="utf-8")
            return
    elif "--self-test-main-ui" in sys.argv:
        diagnostic_path = PROGRAM_ROOT / "main-ui-selftest.log"
        window.show()

        def capture_main_ui_selftest():
            screenshot_saved = window.grab().save(
                str(PROGRAM_ROOT / "main-ui-selftest.png"), "PNG"
            )
            diagnostic_path.write_text(
                f"window={window.geometry().getRect()} "
                f"translate_hotkey={window.config['hotkey']} "
                f"wordbook_hotkey={window.config['wordbook_hotkey']} "
                f"exit_hotkey={window.config['exit_hotkey']} "
                f"wordbook_label={window.word_hotkey_value.text()} "
                f"exit_label={window.exit_hotkey_value.text()} "
                f"wordbook_button_visible={window.word_hotkey_value.isVisible()} "
                f"exit_button_visible={window.exit_hotkey_value.isVisible()} "
                f"screenshot_saved={screenshot_saved}",
                encoding="utf-8",
            )
            app.quit()

        QTimer.singleShot(700, capture_main_ui_selftest)
    elif "--self-test-alt-esc" in sys.argv:
        diagnostic_path = PROGRAM_ROOT / "alt-esc-selftest.log"
        diagnostic_path.write_text("started", encoding="utf-8")

        def finish_alt_esc_selftest():
            diagnostic_path.write_text("passed", encoding="utf-8")

        def press_alt_esc_for_selftest():
            keyboard_data = KBDLLHOOKSTRUCT()
            modifiers, main_key = window.exit_hotkey_binding
            keyboard_data.vkCode = main_key
            keyboard_data.flags = (
                LLKHF_ALTDOWN if VK_MENU in modifiers else 0
            )
            callback_result = window.exit_keyboard_callback(
                0,
                WM_SYSKEYDOWN,
                ctypes.addressof(keyboard_data),
            )
            diagnostic_path.write_text(
                diagnostic_path.read_text(encoding="utf-8")
                + f" callback_result={callback_result}",
                encoding="utf-8",
            )

        app.aboutToQuit.connect(finish_alt_esc_selftest)
        window.show()
        QTimer.singleShot(700, press_alt_esc_for_selftest)
    elif AUTOSTART_ARGUMENT in sys.argv and QSystemTrayIcon.isSystemTrayAvailable():
        window.tray_notified = True
        window.tray.show()
    else:
        window.show()
    app.exec()


if __name__ == "__main__":
    main()
