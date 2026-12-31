"""Atalho na área de trabalho — abrir sem PowerShell/terminal.

Na primeira abertura pelo launcher (MaoNaMira.bat no Windows,
installer/instalar-linux.sh no Linux), cria UMA vez o atalho
"Mão na Mira" na área de trabalho, com ícone próprio (mira),
apontando para o launcher. Depois é só dois cliques no atalho.

- Windows: .lnk via WScript.Shell (PowerShell só por dentro,
  o usuário não vê), pasta Desktop real (vale OneDrive redirecionado).
- Linux: .desktop na área de trabalho + menu de aplicativos.
- Ícone gerado aqui mesmo (PNG/ICO com a mira), só biblioteca padrão:
  nenhum arquivo binário no repositório, nada p/ baixar.
- Marcador .atalho-criado: cria uma vez; se o usuário apagar o
  atalho, não recria sozinho.
"""
from __future__ import annotations

import struct
import subprocess
import sys
import zlib
from pathlib import Path

APP_NAME = "Mão na Mira"
MARKER = ".atalho-criado"


def _png_rgba(width: int, height: int, pixels: bytes) -> bytes:
    """PNG RGBA mínimo (só zlib/struct da biblioteca padrão)."""
    def chunk(tag: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
    raw = b"".join(b"\x00" + pixels[y * width * 4:(y + 1) * width * 4]
                   for y in range(height))
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height,
                                         8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw))
            + chunk(b"IEND", b""))


def icon_png(size: int = 64) -> bytes:
    """Ícone próprio: mira verde/vermelha em fundo escuro."""
    px = bytearray()
    c = (size - 1) / 2
    for y in range(size):
        for x in range(size):
            dx, dy = x - c, y - c
            d = (dx * dx + dy * dy) ** 0.5
            r, g, b, a = 18, 22, 30, 255          # fundo escuro
            if d > size * 0.48:
                a = 0                              # cantos transparentes
            if abs(d - size * 0.34) < size * 0.045:
                r, g, b = 40, 230, 90              # anel da mira
            if (abs(dx) < size * 0.03 and size * 0.14 < abs(dy) < size * 0.46) or \
               (abs(dy) < size * 0.03 and size * 0.14 < abs(dx) < size * 0.46):
                r, g, b = 40, 230, 90              # cruz da mira
            if d < size * 0.09:
                r, g, b = 255, 60, 60              # centro vermelho
            px += bytes((r, g, b, a))
    return _png_rgba(size, size, bytes(px))


def icon_ico(size: int = 64) -> bytes:
    """ICO com o PNG embutido (Windows Vista+ aceita)."""
    png = icon_png(size)
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0,
                        1, 32, len(png), len(header) + 16)
    return header + entry + png


def write_icons(base_dir: Path) -> tuple[Path, Path]:
    assets = base_dir / "assets"
    assets.mkdir(exist_ok=True)
    png = assets / "mao-na-mira.png"
    ico = assets / "mao-na-mira.ico"
    png.write_bytes(icon_png())
    ico.write_bytes(icon_ico())
    return png, ico


def windows_shortcut_command(base_dir: Path, ico: Path) -> list[str]:
    """PowerShell que cria o .lnk na área de trabalho real."""
    target = base_dir / "MaoNaMira.bat"
    script = (
        "$d=[Environment]::GetFolderPath('Desktop');"
        "$s=(New-Object -ComObject WScript.Shell)"
        f".CreateShortcut((Join-Path $d '{APP_NAME}.lnk'));"
        f"$s.TargetPath='{target}';"
        f"$s.WorkingDirectory='{base_dir}';"
        f"$s.IconLocation='{ico}';"
        f"$s.Description='{APP_NAME} - controle de gestos por camera';"
        "$s.Save()"
    )
    return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-Command", script]


def linux_desktop_entry(base_dir: Path, png: Path) -> str:
    return ("[Desktop Entry]\n"
            "Type=Application\n"
            f"Name={APP_NAME}\n"
            "Comment=Controle de gestos por câmera para jogos de tiro\n"
            f"Exec={base_dir}/.venv/bin/python -m gesture_lightgun\n"
            f"Path={base_dir}\n"
            f"Icon={png}\n"
            "Terminal=false\n"
            "Categories=Game;\n")


def ensure_desktop_shortcut(base_dir: Path | None = None,
                            home: Path | None = None,
                            platform: str | None = None,
                            runner=subprocess.run) -> Path | None:
    """Cria o atalho uma vez. Devolve o caminho criado (ou None)."""
    base = (base_dir or Path(__file__).resolve().parents[1]).resolve()
    marker = base / MARKER
    if marker.exists():
        return None
    home = home or Path.home()
    platform = platform or sys.platform
    png, ico = write_icons(base)
    created: Path | None = None
    if platform.startswith("win"):
        runner(windows_shortcut_command(base, ico), check=True,
               capture_output=True)
        created = home / "Desktop" / f"{APP_NAME}.lnk"
    else:
        entry = linux_desktop_entry(base, png)
        for folder in (home / "Desktop",
                       home / ".local" / "share" / "applications"):
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / "mao-na-mira.desktop"
            path.write_text(entry, encoding="utf-8")
            path.chmod(0o755)
            created = created or path
    marker.write_text("atalho criado\n", encoding="utf-8")
    return created


def main() -> int:
    try:
        created = ensure_desktop_shortcut()
    except Exception as exc:  # atalho é conveniência, nunca trava o jogo
        print(f"Aviso: não consegui criar o atalho na área de "
              f"trabalho ({exc}). O programa abre normalmente.")
        return 0
    if created:
        print(f"Atalho '{APP_NAME}' criado na área de trabalho: "
              "depois é só dois cliques nele.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
