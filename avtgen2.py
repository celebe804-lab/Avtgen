#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
╔══════════════════════════════════════════╗
║         AVATAR NUMBER GENERATOR          ║
║         Tạo Avatar Số Thứ Tự             ║
╚══════════════════════════════════════════╝
"""

import os
import io
import sys
import json
import math
import glob
import shutil
import time
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

# ─── Rich / Questionary / Requests ──────────────────────────────────────────
try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.text import Text
    from rich.table import Table
    from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn
    from rich.prompt import Prompt, IntPrompt, Confirm
    from rich.columns import Columns
    from rich.align import Align
    from rich.rule import Rule
    from rich import box
    import questionary
    from questionary import Style as QStyle
    import requests
except ImportError:
    print("Cài thư viện cần thiết...")
    os.system(f"{sys.executable} -m pip install rich questionary requests --break-system-packages -q")
    from rich.console import Console
    from rich.panel import Panel
    from rich.text import Text
    from rich.table import Table
    from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn
    from rich.prompt import Prompt, IntPrompt, Confirm
    from rich.columns import Columns
    from rich.align import Align
    from rich.rule import Rule
    from rich import box
    import questionary
    from questionary import Style as QStyle
    import requests

console = Console()

# ─── Màu sắc theme (giao diện mới) ──────────────────────────────────────────
THEME = QStyle([
    ("qmark",        "fg:#00e5ff bold"),
    ("question",     "fg:#ffffff bold"),
    ("answer",       "fg:#00e5ff bold"),
    ("pointer",      "fg:#ff6ec7 bold"),
    ("highlighted",  "fg:#00e5ff bold"),
    ("selected",     "fg:#00e5ff"),
    ("separator",    "fg:#555555"),
    ("instruction",  "fg:#999999"),
    ("text",         "fg:#dddddd"),
    ("disabled",     "fg:#666666"),
])

ACCENT = "#00e5ff"
ACCENT2 = "#ff6ec7"


def select_menu(message: str, choices: list, default_index: int = 0):
    """
    Menu chọn 'lai': hỗ trợ CẢ HAI cách chọn để dùng tốt trên mọi thiết bị.

    - Điện thoại / không có phím mũi tên: gõ SỐ thứ tự (vd 1, 2, 3...) rồi Enter.
    - Máy tính / có phím mũi tên: để trống, nhấn Enter để mở menu mũi tên
      (↑ ↓ để di chuyển, Enter để chọn) như bình thường.

    Trả về chuỗi đã chọn (giống hệt questionary.select().ask()), hoặc None nếu
    người dùng thoát (Ctrl+C / Ctrl+D).
    """
    console.print(f"[bold {ACCENT}]{message}[/bold {ACCENT}]")
    for i, choice in enumerate(choices, start=1):
        console.print(f"  [bold {ACCENT2}]{i:>2}.[/bold {ACCENT2}] {choice}")
    console.print(f"[dim]   Gõ số rồi Enter để chọn nhanh, hoặc để trống + Enter để mở menu mũi tên (↑ ↓).[/dim]")

    while True:
        raw = questionary.text("Lựa chọn (số) ›", style=THEME).ask()

        if raw is None:  # Ctrl+C / Ctrl+D
            return None

        raw = raw.strip()

        if raw == "":
            # Mở menu mũi tên truyền thống
            return questionary.select(
                message,
                choices=choices,
                default=choices[default_index] if 0 <= default_index < len(choices) else None,
                style=THEME,
            ).ask()

        if raw.isdigit():
            idx = int(raw)
            if 1 <= idx <= len(choices):
                selected = choices[idx - 1]
                console.print(f"[dim]→ Đã chọn:[/dim] [bold {ACCENT}]{selected}[/bold {ACCENT}]")
                return selected
            else:
                console.print(f"[red]⚠️  Nhập số từ 1 đến {len(choices)}.[/red]")
                continue

        console.print(f"[red]⚠️  Vui lòng gõ đúng số thứ tự (1–{len(choices)}), hoặc để trống để dùng phím mũi tên.[/red]")

# ─── Config file (lưu Bot Token / Chat ID Telegram) ─────────────────────────
CONFIG_PATH = Path.home() / ".avtgen_config.json"


def load_config():
    if CONFIG_PATH.is_file():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_config(data: dict):
    try:
        existing = load_config()
        existing.update(data)
        CONFIG_PATH.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception as e:
        console.print(f"[yellow]⚠️  Không lưu được config: {e}[/yellow]")


# ─── Font detection tự động theo môi trường ─────────────────────────────────

def _find_fonts_in_dirs(search_dirs):
    """Tìm tất cả file .ttf/.otf trong các thư mục cho trước."""
    found = {}
    for d in search_dirs:
        for ext in ("*.ttf", "*.TTF", "*.otf", "*.OTF"):
            for path in glob.glob(os.path.join(d, "**", ext), recursive=True):
                name = Path(path).stem
                # Thử load để xác nhận file hợp lệ
                try:
                    ImageFont.truetype(path, 20)
                    found[name] = path
                except Exception:
                    pass
    return found


def _detect_font_dirs():
    """Trả về danh sách thư mục font theo hệ điều hành / môi trường."""
    dirs = []
    # Termux (Android)
    termux_prefix = os.environ.get("PREFIX", "/data/data/com.termux/files/usr")
    dirs += [
        os.path.join(termux_prefix, "share/fonts"),
        os.path.expanduser("~/.termux/font"),
        "/data/data/com.termux/files/usr/share/fonts",
    ]
    # Linux thông thường
    dirs += [
        "/usr/share/fonts",
        "/usr/local/share/fonts",
        os.path.expanduser("~/.fonts"),
        os.path.expanduser("~/.local/share/fonts"),
    ]
    # macOS
    dirs += [
        "/Library/Fonts",
        "/System/Library/Fonts",
        os.path.expanduser("~/Library/Fonts"),
    ]
    # Windows
    import platform
    if platform.system() == "Windows":
        windir = os.environ.get("WINDIR", "C:\\Windows")
        dirs.append(os.path.join(windir, "Fonts"))
    return [d for d in dirs if os.path.isdir(d)]


def _build_system_fonts():
    """Quét font thực tế trên máy, ưu tiên các font phổ biến."""
    PRIORITY_KEYWORDS = [
        "bold", "heavy", "black", "semibold", "medium",
    ]
    SKIP_KEYWORDS = [
        "italic", "oblique", "light", "thin", "condensed",
    ]

    font_dirs = _detect_font_dirs()
    all_fonts = _find_fonts_in_dirs(font_dirs)

    if not all_fonts:
        return {}

    priority = {}
    normal = {}
    for name, path in all_fonts.items():
        name_lower = name.lower()
        skip = any(k in name_lower for k in SKIP_KEYWORDS)
        if skip:
            continue
        has_priority = any(k in name_lower for k in PRIORITY_KEYWORDS)
        if has_priority:
            priority[name] = path
        else:
            normal[name] = path

    merged = {}
    for d in (priority, normal):
        for k, v in sorted(d.items()):
            if len(merged) >= 20:
                break
            merged[k] = v
    return merged


SYSTEM_FONTS = _build_system_fonts()

# ─── Màu nền có sẵn ─────────────────────────────────────────────────────────
PRESET_COLORS = {
    "🔴 Đỏ tươi":         "#E53E3E",
    "🟠 Cam ấm":          "#ED8936",
    "🟡 Vàng rực":        "#ECC94B",
    "🟢 Xanh lá":         "#38A169",
    "🔵 Xanh dương":      "#3182CE",
    "🟣 Tím grape":       "#805AD5",
    "🌸 Hồng sakura":     "#D53F8C",
    "⚫ Đen huyền":       "#1A1A2E",
    "⬜ Trắng tinh":      "#F7FAFC",
    "🌊 Xanh đại dương":  "#0BC5EA",
    "🌿 Xanh mint":       "#81E6D9",
    "🍊 Cam cháy":        "#C05621",
    "🌙 Xanh đêm":        "#2D3748",
    "🎨 Gradient Sunset": "gradient_sunset",
    "🌈 Gradient Ocean":  "gradient_ocean",
    "💜 Gradient Purple": "gradient_purple",
    "🌅 Gradient Gold":   "gradient_gold",
    "✏️  Màu tùy chỉnh":  "custom",
    "🖼️  Ảnh riêng":      "image",
}

# ─── Màu chữ có sẵn ─────────────────────────────────────────────────────────
TEXT_COLORS = {
    "⬜ Trắng":          "#FFFFFF",
    "⬛ Đen":            "#000000",
    "🟡 Vàng neon":      "#FFD700",
    "🔵 Xanh sáng":      "#63B3ED",
    "🟢 Xanh lá sáng":   "#68D391",
    "🟠 Cam sáng":       "#FBD38D",
    "🩷 Hồng sáng":      "#FED7E2",
    "🔴 Đỏ sáng":        "#FC8181",
    "🌸 Hồng pastel":    "#F687B3",
    "✏️  Màu tùy chỉnh": "custom",
}

# ─── Định dạng ảnh hỗ trợ ────────────────────────────────────────────────────
IMAGE_FORMATS = {
    "PNG   — chất lượng cao, nền trong suốt": "png",
    "JPG   — nhỏ file, nhanh, phổ biến":      "jpg",
    "WEBP  — nhỏ & đẹp, web-friendly":        "webp",
    "BMP   — không nén, tương thích cao":     "bmp",
    "TIFF  — chất lượng gốc, chuyên nghiệp":  "tiff",
    "GIF   — hỗ trợ palette, nhẹ":            "gif",
}

OUTPUT_DIR = Path("genavt")


# ─── Helpers ─────────────────────────────────────────────────────────────────

def hex_to_rgb(hex_color: str):
    h = hex_color.lstrip("#")
    return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))


def make_gradient(size, color1, color2, direction="diagonal"):
    w, h = size
    img = Image.new("RGB", size)
    r1, g1, b1 = hex_to_rgb(color1)
    r2, g2, b2 = hex_to_rgb(color2)
    for y in range(h):
        for x in range(w):
            if direction == "diagonal":
                t = (x + y) / (w + h)
            elif direction == "horizontal":
                t = x / w
            else:
                t = y / h
            r = int(r1 + (r2 - r1) * t)
            g = int(g1 + (g2 - g1) * t)
            b = int(b1 + (b2 - b1) * t)
            img.putpixel((x, y), (r, g, b))
    return img


GRADIENTS = {
    "gradient_sunset": ("#FF6B6B", "#FFE66D", "horizontal"),
    "gradient_ocean":  ("#1A1A2E", "#16213E", "diagonal"),
    "gradient_purple": ("#667EEA", "#764BA2", "horizontal"),
    "gradient_gold":   ("#F7971E", "#FFD200", "horizontal"),
}


def make_background(size, bg_value, image_path=None):
    """Tạo background cho avatar."""
    w, h = size
    if bg_value in GRADIENTS:
        c1, c2, direction = GRADIENTS[bg_value]
        return make_gradient(size, c1, c2, direction)
    elif bg_value == "image" and image_path:
        try:
            img = Image.open(image_path).convert("RGB")
            img = img.resize(size, Image.LANCZOS)
            return img
        except Exception as e:
            console.print(f"[red]Lỗi ảnh nền: {e}. Dùng màu xanh mặc định.[/red]")
            img = Image.new("RGB", size, (30, 100, 180))
            return img
    else:
        try:
            color = hex_to_rgb(bg_value)
        except Exception:
            color = (30, 100, 180)
        return Image.new("RGB", size, color)


def get_optimal_font_size(text: str, font_path: str, canvas_size):
    """Tự động tính font size để text nằm đẹp giữa canvas."""
    w, h = canvas_size
    max_w = w * 0.50
    max_h = h * 0.50
    lo, hi = 8, min(w, h)
    best = lo
    while lo <= hi:
        mid = (lo + hi) // 2
        try:
            font = ImageFont.truetype(font_path, mid)
            bbox = font.getbbox(text)
            tw = bbox[2] - bbox[0]
            th = bbox[3] - bbox[1]
            if tw <= max_w and th <= max_h:
                best = mid
                lo = mid + 1
            else:
                hi = mid - 1
        except Exception:
            break
    return best


def draw_text_with_shadow(draw, text, font, position, text_color, shadow=True):
    """Vẽ text với shadow để nổi bật."""
    x, y = position
    if shadow:
        shadow_color = (0, 0, 0, 120)
        for dx, dy in [(2, 2), (3, 3), (-1, -1)]:
            draw.text((x + dx, y + dy), text, font=font, fill=(0, 0, 0, 100))
    draw.text((x, y), text, font=font, fill=text_color)


def _save_with_format(bg: Image.Image, ext: str, quality: int, dest) -> None:
    """Lưu ảnh `bg` vào `dest` (path hoặc file-like buffer) theo định dạng `ext`."""
    ext = ext.lower()
    save_kwargs = {}

    if ext in ("jpg", "jpeg"):
        bg = bg.convert("RGB")
        save_kwargs["quality"] = quality
        save_kwargs["format"] = "JPEG"
    elif ext == "png":
        save_kwargs["optimize"] = True
        save_kwargs["format"] = "PNG"
    elif ext == "webp":
        save_kwargs["quality"] = quality
        save_kwargs["format"] = "WEBP"
    elif ext == "bmp":
        bg = bg.convert("RGB")
        save_kwargs["format"] = "BMP"
    elif ext == "tiff":
        save_kwargs["format"] = "TIFF"
    elif ext == "gif":
        bg = bg.convert("P", palette=Image.ADAPTIVE)
        save_kwargs["format"] = "GIF"
    else:
        save_kwargs["format"] = "PNG"

    bg.save(dest, **save_kwargs)


def render_avatar(number: int, config: dict) -> Image.Image:
    """Vẽ và trả về đối tượng ảnh (không lưu file)."""
    size = (config["width"], config["height"])
    text = str(number)

    # Background
    bg = make_background(size, config["bg_value"], config.get("bg_image_path"))

    # Overlay để số nổi bật hơn nếu dùng ảnh nền
    if config["bg_value"] == "image":
        overlay = Image.new("RGBA", size, (0, 0, 0, 80))
        bg = bg.convert("RGBA")
        bg = Image.alpha_composite(bg, overlay).convert("RGB")

    draw = ImageDraw.Draw(bg, "RGBA")

    # Font & size
    font_path = config["font_path"]
    font_size = get_optimal_font_size(text, font_path, size)
    font = ImageFont.truetype(font_path, font_size)

    # Canh giữa
    bbox = font.getbbox(text)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    x = (size[0] - tw) // 2 - bbox[0]
    y = (size[1] - th) // 2 - bbox[1]

    # Màu text
    text_color = hex_to_rgb(config["text_color"])

    # Glow mượt (nhiều lớp, alpha nhẹ dần từ trong ra ngoài)
    if config.get("glow", True):
        glow_layers = [
            (12, 18),
            (8,  35),
            (5,  55),
            (3,  80),
        ]
        for radius, alpha in glow_layers:
            gc = (*text_color, alpha)
            for angle_step in range(0, 360, 20):
                rad = math.radians(angle_step)
                dx = int(radius * math.cos(rad))
                dy = int(radius * math.sin(rad))
                draw.text((x + dx, y + dy), text, font=font, fill=gc)

    # Shadow mềm (offset nhẹ, nhiều lớp)
    for (dx, dy, alpha) in [(4, 4, 80), (3, 3, 110), (2, 2, 140)]:
        draw.text((x + dx, y + dy), text, font=font, fill=(0, 0, 0, alpha))

    # Stroke / viền chữ
    stroke_color = (0, 0, 0, 200)
    stroke_w = max(1, font_size // 30)
    for sdx in range(-stroke_w, stroke_w + 1):
        for sdy in range(-stroke_w, stroke_w + 1):
            if sdx == 0 and sdy == 0:
                continue
            draw.text((x + sdx, y + sdy), text, font=font, fill=stroke_color)

    # Text chính
    draw.text((x, y), text, font=font, fill=(*text_color, 255))

    return bg


def build_filename(number: int, config: dict) -> str:
    ext = config["extension"].lstrip(".")
    digits = len(str(config["end"]))
    return config.get("prefix", "avatar") + f"_{number:0{digits}d}.{ext}"


def generate_avatar(number: int, config: dict) -> Path:
    """Tạo một ảnh avatar và lưu ra file trên máy. Trả về đường dẫn."""
    bg = render_avatar(number, config)
    filename = build_filename(number, config)
    output_path = OUTPUT_DIR / filename
    _save_with_format(bg, config["extension"], config.get("quality", 95), str(output_path))
    return output_path


def generate_avatar_bytes(number: int, config: dict) -> (bytes, str):
    """Tạo một ảnh avatar và trả về bytes trong bộ nhớ (không lưu file) + tên file."""
    bg = render_avatar(number, config)
    filename = build_filename(number, config)
    buf = io.BytesIO()
    _save_with_format(bg, config["extension"], config.get("quality", 95), buf)
    buf.seek(0)
    return buf.read(), filename


# ─── Telegram ────────────────────────────────────────────────────────────────

TELEGRAM_API = "https://api.telegram.org/bot{token}/{method}"


def telegram_test_connection(token: str, chat_id: str):
    """Kiểm tra token hợp lệ và bot có thể gửi tới chat_id không."""
    try:
        url = TELEGRAM_API.format(token=token, method="getMe")
        r = requests.get(url, timeout=10)
        data = r.json()
        if not data.get("ok"):
            return False, data.get("description", "Token không hợp lệ")
        return True, data["result"].get("username", "bot")
    except requests.exceptions.RequestException as e:
        return False, f"Lỗi kết nối mạng: {e}"
    except (ValueError, KeyError) as e:
        return False, f"Phản hồi không hợp lệ từ Telegram: {e}"


def telegram_send_photo(token: str, chat_id: str, photo_bytes: bytes, filename: str, caption: str = ""):
    """Gửi 1 ảnh (bytes) lên Telegram. GIF/BMP/TIFF gửi dạng document để giữ nguyên chất lượng/định dạng."""
    ext = filename.rsplit(".", 1)[-1].lower()
    use_document = ext in ("bmp", "tiff", "gif")
    method = "sendDocument" if use_document else "sendPhoto"
    field = "document" if use_document else "photo"

    url = TELEGRAM_API.format(token=token, method=method)
    files = {field: (filename, photo_bytes)}
    data = {"chat_id": chat_id}
    if caption:
        data["caption"] = caption

    try:
        r = requests.post(url, data=data, files=files, timeout=30)
        resp = r.json()
        if not resp.get("ok"):
            return False, resp.get("description", "Lỗi không xác định")
        return True, "OK"
    except requests.exceptions.RequestException as e:
        return False, f"Lỗi kết nối mạng: {e}"
    except (ValueError, KeyError) as e:
        return False, f"Phản hồi không hợp lệ từ Telegram: {e}"


def setup_telegram():
    """Thiết lập Bot Token & Chat ID — nhớ lần trước nếu có."""
    saved = load_config()
    saved_token = saved.get("tg_token")
    saved_chat_id = saved.get("tg_chat_id")

    token, chat_id = None, None

    if saved_token and saved_chat_id:
        masked = saved_token[:8] + "..." + saved_token[-4:] if len(saved_token) > 14 else saved_token
        console.print(Panel(
            f"[white]Bot Token đã lưu:[/white] [dim]{masked}[/dim]\n"
            f"[white]Chat ID đã lưu:[/white] [cyan]{saved_chat_id}[/cyan]",
            title=f"[bold {ACCENT}]💾 Thông tin Telegram đã lưu[/bold {ACCENT}]",
            border_style=ACCENT,
        ))
        use_saved = questionary.confirm(
            "Dùng lại thông tin Telegram đã lưu?",
            default=True,
            style=THEME,
        ).ask()
        if use_saved:
            token, chat_id = saved_token, saved_chat_id

    if not token or not chat_id:
        console.print(f"[{ACCENT}]🤖 Nhập thông tin Bot Telegram:[/{ACCENT}]")
        console.print("[dim]   (Lấy Bot Token từ @BotFather, Chat ID từ @userinfobot hoặc @getidsbot)[/dim]")
        token = questionary.text(
            "🔑 Bot Token:",
            default=saved_token or "",
            style=THEME,
        ).ask()
        if token is None:
            sys.exit(0)
        token = token.strip()

        chat_id = questionary.text(
            "💬 Chat ID (nhóm hoặc cá nhân, có thể bắt đầu bằng -100...):",
            default=saved_chat_id or "",
            style=THEME,
        ).ask()
        if chat_id is None:
            sys.exit(0)
        chat_id = chat_id.strip()

    # Test kết nối
    with console.status(f"[{ACCENT}]🔄 Đang kiểm tra kết nối Telegram...[/{ACCENT}]", spinner="dots"):
        ok, info = telegram_test_connection(token, chat_id)

    if not ok:
        console.print(Panel(
            f"[red]❌ Không kết nối được Bot Telegram:[/red]\n[dim]{info}[/dim]",
            border_style="red",
        ))
        retry = questionary.confirm("Thử nhập lại thông tin?", default=True, style=THEME).ask()
        if retry:
            return setup_telegram()
        else:
            return None, None

    console.print(Panel(
        f"[bold green]✅ Kết nối thành công với bot @{info}[/bold green]",
        border_style="green",
    ))

    remember = questionary.confirm(
        "💾 Lưu thông tin này để dùng lại lần sau?",
        default=True,
        style=THEME,
    ).ask()
    if remember:
        save_config({"tg_token": token, "tg_chat_id": chat_id})
        console.print(f"[dim]Đã lưu vào {CONFIG_PATH}[/dim]")

    return token, chat_id


# ─── UI Screens ──────────────────────────────────────────────────────────────

def print_banner():
    console.clear()
    banner = Text()
    banner.append("\n")
    banner.append("   ✦  ", style=f"bold {ACCENT}")
    banner.append("A V A T A R   N U M B E R   G E N E R A T O R", style=f"bold white")
    banner.append("  ✦\n", style=f"bold {ACCENT}")
    banner.append("        Tạo avatar số thứ tự hàng loạt · Gửi thẳng lên Telegram\n", style="dim white")
    console.print(banner)
    console.print(Rule(style=ACCENT))
    console.print()


def choose_save_mode():
    """Chọn nơi xuất ảnh: lưu máy hay gửi Telegram."""
    choices = [
        "💾 Lưu vào máy (thư mục genavt/)",
        "📨 Gửi thẳng lên Telegram (không lưu máy)",
    ]
    answer = select_menu("📤 Chọn cách xử lý ảnh sau khi tạo:", choices)
    if answer is None:
        sys.exit(0)
    return "telegram" if "Telegram" in answer else "local"


def choose_background():
    """Người dùng chọn kiểu background."""
    choices = list(PRESET_COLORS.keys())
    answer = select_menu("🖼️  Chọn nền avatar:", choices)

    if answer is None:
        sys.exit(0)

    bg_value = PRESET_COLORS[answer]
    bg_image_path = None

    if bg_value == "custom":
        hex_val = questionary.text(
            "🎨 Nhập mã màu HEX (vd: #FF5733):",
            style=THEME,
            validate=lambda v: v.startswith("#") and len(v) == 7 or "Nhập đúng định dạng #RRGGBB"
        ).ask()
        bg_value = hex_val or "#3182CE"

    elif bg_value == "image":
        img_path = questionary.path(
            "📁 Đường dẫn ảnh nền (jpg/png):",
            style=THEME,
        ).ask()
        if img_path and os.path.isfile(img_path):
            bg_image_path = img_path
            bg_value = "image"
        else:
            console.print("[yellow]Không tìm thấy ảnh, dùng màu mặc định.[/yellow]")
            bg_value = "#3182CE"

    return bg_value, bg_image_path


def choose_text_color():
    choices = list(TEXT_COLORS.keys())
    answer = select_menu("✍️  Chọn màu số:", choices)
    if answer is None:
        sys.exit(0)

    val = TEXT_COLORS[answer]
    if val == "custom":
        hex_val = questionary.text(
            "🎨 Nhập mã màu HEX cho số:",
            style=THEME,
            validate=lambda v: v.startswith("#") and len(v) == 7 or "Nhập đúng #RRGGBB"
        ).ask()
        val = hex_val or "#FFFFFF"
    return val


def choose_font():
    """Chọn font - tự động detect theo môi trường."""
    custom_opt = "📂 Nhập đường dẫn font tùy chỉnh (.ttf/.otf)"

    if SYSTEM_FONTS:
        font_names = list(SYSTEM_FONTS.keys()) + [custom_opt]
        answer = select_menu(f"🔤 Chọn font chữ (tìm thấy {len(SYSTEM_FONTS)} font):", font_names)
    else:
        console.print("[yellow]⚠️  Không tìm thấy font hệ thống. Hãy nhập đường dẫn font.[/yellow]")
        answer = custom_opt

    if answer is None:
        sys.exit(0)

    if answer == custom_opt:
        path = questionary.text(
            "📁 Đường dẫn file .ttf/.otf (vd: /sdcard/fonts/myfont.ttf):",
            style=THEME,
        ).ask()
        path = (path or "").strip()
        if path and os.path.isfile(path):
            try:
                ImageFont.truetype(path, 20)
                return path
            except Exception:
                console.print("[red]File font không hợp lệ.[/red]")
        console.print("[yellow]⚠️  Dùng font mặc định (số sẽ đơn giản hơn).[/yellow]")
        return None
    else:
        return SYSTEM_FONTS[answer]


def choose_size():
    """Nhập kích thước ảnh."""
    console.print(f"[bold {ACCENT}]📐 Kích thước ảnh:[/bold {ACCENT}]")

    presets = {
        "300×300  (nhỏ gọn)":    (300, 300),
        "500×500  (tiêu chuẩn)": (500, 500),
        "800×800  (lớn)":        (800, 800),
        "1080×1080 (HD)":        (1080, 1080),
        "✏️  Tùy chỉnh":         None,
    }

    answer = select_menu("Chọn kích thước:", list(presets.keys()))

    if answer is None:
        sys.exit(0)

    if presets[answer] is None:
        w = questionary.text(
            "Chiều rộng (px):",
            default="400",
            style=THEME,
            validate=lambda v: v.isdigit() and 50 <= int(v) <= 5000 or "50–5000"
        ).ask()
        h = questionary.text(
            "Chiều cao (px):",
            default="400",
            style=THEME,
            validate=lambda v: v.isdigit() and 50 <= int(v) <= 5000 or "50–5000"
        ).ask()
        return int(w or 400), int(h or 400)
    else:
        return presets[answer]


def choose_extension():
    answer = select_menu("💾 Định dạng ảnh:", list(IMAGE_FORMATS.keys()))
    if answer is None:
        sys.exit(0)
    return IMAGE_FORMATS[answer]


def choose_range():
    """Chọn khoảng số avatar."""
    console.print(f"[bold {ACCENT}]🔢 Khoảng số thứ tự:[/bold {ACCENT}]")
    start = questionary.text(
        "Số bắt đầu (1–9999):",
        default="1",
        style=THEME,
        validate=lambda v: v.isdigit() and 1 <= int(v) <= 9999 or "Nhập số từ 1–9999"
    ).ask()
    end = questionary.text(
        "Số kết thúc (1–9999):",
        default="10",
        style=THEME,
        validate=lambda v: v.isdigit() and 1 <= int(v) <= 9999 or "Nhập số từ 1–9999"
    ).ask()
    start, end = int(start or 1), int(end or 10)
    if start > end:
        start, end = end, start
    return start, end


def choose_prefix():
    answer = questionary.text(
        "📝 Tên file prefix (vd: 'avatar', 'player', 'team'):",
        default="avatar",
        style=THEME,
    ).ask()
    return (answer or "avatar").strip().replace(" ", "_")


def show_summary(config):
    table = Table(box=box.ROUNDED, border_style=ACCENT, header_style=f"bold {ACCENT}", show_header=True)
    table.add_column("Cài đặt", style="bold white", min_width=20)
    table.add_column("Giá trị", style="green")

    bg_label = config["bg_value"]
    for k, v in PRESET_COLORS.items():
        if v == config["bg_value"]:
            bg_label = k
            break

    table.add_row("🖼️  Nền", bg_label)
    table.add_row("✍️  Màu số", config["text_color"])
    table.add_row("🔤 Font", Path(config["font_path"]).stem if config["font_path"] else "Mặc định")
    table.add_row("📐 Kích thước", f"{config['width']}×{config['height']} px")
    table.add_row("💾 Định dạng", f".{config['extension']}")
    table.add_row("🔢 Khoảng số", f"{config['start']} → {config['end']}")
    table.add_row("📝 Tên file", f"{config['prefix']}_XXX.{config['extension']}")

    if config["save_mode"] == "telegram":
        table.add_row("📤 Đầu ra", "[bold magenta]Gửi thẳng lên Telegram[/bold magenta] (không lưu máy)")
        table.add_row("💬 Chat ID", str(config.get("tg_chat_id", "")))
    else:
        table.add_row("📤 Đầu ra", "[bold cyan]Lưu vào máy[/bold cyan]")
        table.add_row("📂 Thư mục", str(OUTPUT_DIR.resolve()))

    total = config["end"] - config["start"] + 1
    table.add_row("🎯 Tổng ảnh", f"[bold yellow]{total}[/bold yellow]")

    console.print()
    console.print(Panel(table, title=f"[bold {ACCENT}]📋 XEM LẠI CẤU HÌNH[/bold {ACCENT}]", border_style=ACCENT))


def run_generation_local(config):
    OUTPUT_DIR.mkdir(exist_ok=True)
    total = config["end"] - config["start"] + 1
    generated = []

    console.print()
    with Progress(
        SpinnerColumn(spinner_name="dots", style=ACCENT),
        f"[bold {ACCENT}]{{task.description}}[/bold {ACCENT}]",
        BarColumn(bar_width=35, style=ACCENT, complete_style="bold green"),
        "[green]{task.completed}/{task.total}[/green]",
        TimeElapsedColumn(),
        console=console,
        transient=False,
    ) as progress:
        task = progress.add_task("🎨 Đang tạo avatar...", total=total)
        for n in range(config["start"], config["end"] + 1):
            path = generate_avatar(n, config)
            generated.append(path)
            progress.advance(task)

    return generated, []


def run_generation_telegram(config):
    """Tạo ảnh trong bộ nhớ và gửi luôn từng ảnh lên Telegram, không lưu máy."""
    total = config["end"] - config["start"] + 1
    sent = []
    failed = []

    token = config["tg_token"]
    chat_id = config["tg_chat_id"]

    console.print()
    with Progress(
        SpinnerColumn(spinner_name="dots", style=ACCENT),
        f"[bold {ACCENT}]{{task.description}}[/bold {ACCENT}]",
        BarColumn(bar_width=35, style=ACCENT, complete_style="bold green"),
        "[green]{task.completed}/{task.total}[/green]",
        TimeElapsedColumn(),
        console=console,
        transient=False,
    ) as progress:
        task = progress.add_task("🎨 Tạo & gửi Telegram...", total=total)
        for n in range(config["start"], config["end"] + 1):
            photo_bytes, filename = generate_avatar_bytes(n, config)
            ok, info = telegram_send_photo(token, chat_id, photo_bytes, filename)
            if ok:
                sent.append(filename)
            else:
                failed.append((filename, info))
            progress.advance(task)
            # Tránh bị Telegram rate-limit khi gửi hàng loạt
            time.sleep(0.15)

    return sent, failed


def print_done_local(generated, config):
    console.print()
    console.print(Panel(
        f"[bold green]✅ Tạo xong [white]{len(generated)}[/white] avatar![/bold green]\n"
        f"[dim]📂 Lưu tại: [cyan]{OUTPUT_DIR.resolve()}[/cyan][/dim]\n"
        f"[dim]📄 Định dạng: [yellow].{config['extension']}[/yellow][/dim]",
        title="[bold green]🎉 HOÀN THÀNH[/bold green]",
        border_style="green",
    ))


def print_done_telegram(sent, failed, config):
    console.print()
    body = (
        f"[bold green]✅ Đã gửi [white]{len(sent)}[/white] avatar lên Telegram![/bold green]\n"
        f"[dim]💬 Chat ID: [cyan]{config.get('tg_chat_id', '')}[/cyan][/dim]\n"
        f"[dim]📄 Định dạng: [yellow].{config['extension']}[/yellow][/dim]"
    )
    if failed:
        body += f"\n[bold red]⚠️  Gửi lỗi {len(failed)} ảnh:[/bold red]"
        for fname, err in failed[:5]:
            body += f"\n[dim]  • {fname}: {err}[/dim]"
        if len(failed) > 5:
            body += f"\n[dim]  ... và {len(failed) - 5} lỗi khác[/dim]"

    console.print(Panel(
        body,
        title="[bold green]🎉 HOÀN THÀNH[/bold green]" if not failed else "[bold yellow]⚠️  HOÀN THÀNH (có lỗi)[/bold yellow]",
        border_style="green" if not failed else "yellow",
    ))


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    print_banner()

    console.print(Panel(
        f"[bold white]Chào mừng bạn đến với[/bold white] [bold {ACCENT}]Avatar Number Generator[/bold {ACCENT}] ✦\n"
        "[dim]Tạo avatar số thứ tự đẹp, chuyên nghiệp, hàng loạt — lưu máy hoặc gửi thẳng Telegram![/dim]",
        border_style=ACCENT,
    ))
    console.print()

    while True:
        # Chế độ xuất ảnh trước tiên
        save_mode = choose_save_mode()
        console.print()

        tg_token, tg_chat_id = None, None
        if save_mode == "telegram":
            tg_token, tg_chat_id = setup_telegram()
            if not tg_token or not tg_chat_id:
                console.print("[yellow]⚠️  Không có thông tin Telegram hợp lệ, quay về menu.[/yellow]")
                continue
            console.print()

        # Thu thập cấu hình avatar
        bg_value, bg_image_path = choose_background()
        console.print()

        text_color = choose_text_color()
        console.print()

        font_path = choose_font()
        console.print()

        width, height = choose_size()
        console.print()

        extension = choose_extension()
        console.print()

        start, end = choose_range()
        console.print()

        prefix = choose_prefix()
        console.print()

        glow_on = questionary.confirm(
            "✨ Bật hiệu ứng glow cho số?",
            default=True,
            style=THEME,
        ).ask()
        console.print()

        config = {
            "bg_value":      bg_value,
            "bg_image_path": bg_image_path,
            "text_color":    text_color,
            "font_path":     font_path,
            "width":         width,
            "height":        height,
            "extension":     extension,
            "start":         start,
            "end":           end,
            "prefix":        prefix,
            "glow":          glow_on if glow_on is not None else True,
            "quality":       95,
            "save_mode":     save_mode,
            "tg_token":      tg_token,
            "tg_chat_id":    tg_chat_id,
        }

        show_summary(config)
        console.print()

        confirm = questionary.confirm(
            f"▶️  Bắt đầu tạo {end - start + 1} avatar?",
            default=True,
            style=THEME,
        ).ask()

        if confirm:
            if save_mode == "telegram":
                sent, failed = run_generation_telegram(config)
                print_done_telegram(sent, failed, config)
            else:
                generated, _ = run_generation_local(config)
                print_done_local(generated, config)
        else:
            console.print("[yellow]⚠️  Đã hủy.[/yellow]")

        console.print()
        again = questionary.confirm(
            "🔄 Tạo thêm bộ avatar khác?",
            default=False,
            style=THEME,
        ).ask()

        if not again:
            console.print()
            console.print(Panel(
                f"[bold {ACCENT}]Cảm ơn đã sử dụng Avatar Generator! ✦[/bold {ACCENT}]",
                border_style=ACCENT,
            ))
            break

        print_banner()


if __name__ == "__main__":
    main()
