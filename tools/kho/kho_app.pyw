"""Kho Ti Ti — mở kho đăng như một ứng dụng: không cửa sổ terminal, cửa sổ riêng (Chrome/Edge chế độ app).

Nháy đúp lối tắt "Kho Ti Ti" trên Desktop (tạo bằng tools/kho/tao_loi_tat.bat). Kho đang chạy thì chỉ mở thêm cửa sổ.
Đóng cửa sổ kho quá 2 phút mà không còn việc đang chạy (đăng, gắn Video liên quan) thì kho tự tắt.
Nhật ký: .cache/kho/kho.log
"""
import os
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ["PYTHONIOENCODING"] = "utf-8"
os.environ["PATH"] = str(Path.home() / ".local" / "bin") + os.pathsep + os.environ.get("PATH", "")

LOG = ROOT / ".cache" / "kho" / "kho.log"
LOG.parent.mkdir(parents=True, exist_ok=True)
# pythonw không có stdout/stderr: ghi ra file (giữ 1 bản cũ)
if LOG.exists() and LOG.stat().st_size > 2_000_000:
    LOG.replace(LOG.with_suffix(".old.log"))
sys.stdout = sys.stderr = open(LOG, "a", encoding="utf-8", buffering=1)


def _port() -> int:
    try:
        from titi import config as C
        from titi.publish import pcfg
        return int(pcfg(C.load())["kho_port"])
    except Exception:  # noqa: BLE001
        return 8765


def _alive(url: str) -> bool:
    try:
        with urllib.request.urlopen(url + "/api/ping", timeout=2) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def _app_window(url: str) -> None:
    """Cửa sổ riêng không thanh địa chỉ: Chrome, không có thì Edge, cuối cùng trình duyệt mặc định."""
    pf, pf86, local = os.environ.get("ProgramFiles", ""), os.environ.get("ProgramFiles(x86)", ""), os.environ.get("LOCALAPPDATA", "")
    for exe in (rf"{pf}\Google\Chrome\Application\chrome.exe", rf"{pf86}\Google\Chrome\Application\chrome.exe",
                rf"{local}\Google\Chrome\Application\chrome.exe", rf"{pf86}\Microsoft\Edge\Application\msedge.exe",
                rf"{pf}\Microsoft\Edge\Application\msedge.exe"):
        if exe and Path(exe).is_file():
            subprocess.Popen([exe, f"--app={url}", "--window-size=1280,900"], close_fds=True)
            return
    webbrowser.open(url)


def main() -> None:
    port = _port()
    url = f"http://127.0.0.1:{port}"
    if _alive(url):                      # kho đang chạy: chỉ mở thêm cửa sổ
        _app_window(url)
        return
    print(f"\n===== Kho Ti Ti mở lúc {time.strftime('%Y-%m-%d %H:%M:%S')} =====")

    def open_when_ready():
        for _ in range(60):
            if _alive(url):
                _app_window(url)
                return
            time.sleep(0.5)
        print("✘ kho không lên sau 30 giây — xem lỗi phía trên")

    threading.Thread(target=open_when_ready, daemon=True).start()
    try:
        from titi import config as C
        from titi import kho
        kho.serve(C.load(), open_browser=False, port=port, idle_exit=True)
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, f"Kho Ti Ti không mở được:\n{e}\n\nNhật ký: {LOG}", "Kho Ti Ti", 0x10)
        except Exception:  # noqa: BLE001
            pass


if __name__ == "__main__":
    main()
