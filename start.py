"""镜界 · AI 竖屏短剧工作台 V8.2 一键自检与双守护启动器 (Turnkey Launcher)。

用法：
  python start.py              # 自检环境 -> 幂等守护 :9110 免费网关与 :9100 主工作台 -> 自动打开浏览器
  python start.py --check      # 仅执行环境、依赖、FFmpeg 与端口健康度自检（零副作用退出）
  python start.py --no-browser # 后台静默启动或守护，不自动弹出浏览器窗口
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode = True
import urllib.error
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parent
LOGS_DIR = ROOT / "storage" / "logs"


def _prepend_portable_ffmpeg() -> str | None:
    for rel in ("ffmpeg/bin", "ffmpeg", "bin", "tools/ffmpeg/bin"):
        cand = ROOT / rel
        exe = cand / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
        if exe.is_file():
            cur = os.environ.get("PATH", "")
            if str(cand) not in cur:
                os.environ["PATH"] = f"{cand}{os.pathsep}{cur}"
            return str(exe)
    return shutil.which("ffmpeg")


def _check_python_deps() -> list[str]:
    missing: list[str] = []
    checks = [
        ("fastapi", "fastapi"),
        ("uvicorn", "uvicorn"),
        ("pydantic", "pydantic"),
        ("multipart", "python-multipart"),
        ("PIL", "Pillow"),
        ("edge_tts", "edge-tts"),
    ]
    for mod_name, pkg_name in checks:
        try:
            __import__(mod_name)
        except ImportError:
            missing.append(pkg_name)
    return missing


def _probe_json(url: str, timeout: float = 2.5) -> dict | None:
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                return json.loads(resp.read(65536).decode("utf-8", "ignore"))
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return None
    return None


def _open_rotating_log(log_path: Path):
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    if log_path.exists():
        try:
            if log_path.stat().st_size > 5 * 1024 * 1024:
                bak = log_path.with_suffix(".log.1")
                bak.unlink(missing_ok=True)
                log_path.rename(bak)
        except OSError:
            pass
    return log_path.open("a", encoding="utf-8", buffering=1)


def run_self_check(host: str, backend_port: int, freegate_port: int) -> int:
    ffmpeg_bin = _prepend_portable_ffmpeg()
    missing_pkgs = _check_python_deps()
    py_ok = sys.version_info >= (3, 10)
    fg_health = _probe_json(f"http://{host}:{freegate_port}/health")
    be_health = _probe_json(f"http://{host}:{backend_port}/api/health")

    report = {
        "ok": bool(py_ok and not missing_pkgs and ffmpeg_bin),
        "python": sys.version.split()[0],
        "pythonOk": py_ok,
        "missingPackages": missing_pkgs,
        "ffmpeg": ffmpeg_bin or "",
        "ffmpegOk": bool(ffmpeg_bin),
        "freegateLive": bool(fg_health and fg_health.get("ok")),
        "freegateVersion": (fg_health or {}).get("version"),
        "backendLive": bool(be_health and be_health.get("ok")),
        "backendVersion": (be_health or {}).get("version"),
        "projectsCount": (be_health or {}).get("projects"),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="镜界 · AI 竖屏短剧工作台一键启动器")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址（默认 127.0.0.1）")
    parser.add_argument("--port", type=int, default=9100, help="主工作台端口（默认 9100）")
    parser.add_argument("--freegate-port", type=int, default=9110, help="内置免费网关端口（默认 9110）")
    parser.add_argument("--no-browser", action="store_true", help="启动后不自动打开默认浏览器")
    parser.add_argument("--auto-install", action="store_true", help="缺少 Python 依赖时自动调用 pip 安装")
    parser.add_argument("--check", action="store_true", help="仅执行环境与服务自检并退出")
    args = parser.parse_args()

    if args.check:
        return run_self_check(args.host, args.port, args.freegate_port)

    print("=" * 62)
    print("  镜界 · AI 竖屏短剧工作台 V8.2 (Commercial Turnkey Edition)")
    print("=" * 62)

    if sys.version_info < (3, 10):
        print(f"[错误] 当前 Python 版本为 {sys.version.split()[0]}，请使用 Python 3.10 或更高版本。")
        return 1

    missing = _check_python_deps()
    if missing:
        print(f"[提示] 检测到缺少依赖包：{', '.join(missing)}")
        if args.auto_install:
            print("[安装] 正在自动安装 requirements.txt 依赖…")
            rc = subprocess.call([sys.executable, "-m", "pip", "install", "-r", str(ROOT / "requirements.txt")])
            if rc != 0:
                print("[错误] 自动安装依赖失败，请手动执行：python -m pip install -r requirements.txt")
                return 1
        else:
            print("请先运行以下命令安装依赖后再启动：")
            print(f"  {sys.executable} -m pip install -r requirements.txt")
            return 1

    ffmpeg_bin = _prepend_portable_ffmpeg()
    if ffmpeg_bin:
        print(f"[就绪] FFmpeg 音视频引擎：{ffmpeg_bin}")
    else:
        print("[警告] 未检测到 FFmpeg！剧本改编与选角可用，但合成 MP4 成片需安装 FFmpeg（或解压至 ./ffmpeg/bin）。")

    fg_url = f"http://{args.host}:{args.freegate_port}/health"
    be_url = f"http://{args.host}:{args.port}/api/health"
    app_url = f"http://{args.host}:{args.port}"

    children: list[tuple[str, subprocess.Popen, object]] = []
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    if _probe_json(fg_url):
        print(f"[复用] 内置免费多语种/生图/动态网关已在线 (:{args.freegate_port})")
    else:
        fg_log = _open_rotating_log(LOGS_DIR / "freegate.log")
        fg_proc = subprocess.Popen(
            [sys.executable, "-B", str(ROOT / "freegate.py"), "--host", args.host, "--port", str(args.freegate_port)],
            cwd=str(ROOT),
            env=env,
            stdout=fg_log,
            stderr=subprocess.STDOUT,
        )
        children.append(("freegate", fg_proc, fg_log))
        print(f"[启动] 正在拉起内置免费网关 (:{args.freegate_port})…")

    if _probe_json(be_url):
        print(f"[复用] 镜界主工作台后端已在线 (:{args.port})")
    else:
        be_log = _open_rotating_log(LOGS_DIR / "backend.log")
        be_proc = subprocess.Popen(
            [sys.executable, "-B", str(ROOT / "backend.py"), "--host", args.host, "--port", str(args.port)],
            cwd=str(ROOT),
            env=env,
            stdout=be_log,
            stderr=subprocess.STDOUT,
        )
        children.append(("backend", be_proc, be_log))
        print(f"[启动] 正在拉起镜界主工作台服务 (:{args.port})…")

    deadline = time.time() + 22.0
    fg_ok = False
    be_ok = False
    while time.time() < deadline:
        fg_ok = fg_ok or bool(_probe_json(fg_url, timeout=1.5))
        be_ok = be_ok or bool(_probe_json(be_url, timeout=1.5))
        if fg_ok and be_ok:
            break
        for name, proc, _ in children:
            if proc.poll() is not None:
                print(f"[错误] 子服务 {name} 启动异常退出（返回码 {proc.returncode}），请查看 storage/logs/{name}.log")
                return 1
        time.sleep(0.45)

    if not be_ok:
        print("[错误] 主工作台服务未能在 22 秒内就绪，请检查端口占用或查看 storage/logs/backend.log")
        return 1

    print("-" * 62)
    print(f"  工作台访问地址 : {app_url}")
    print(f"  免费网关状态   : {'在线' if fg_ok else '启动中'} (http://{args.host}:{args.freegate_port}/v1)")
    print("  操作提示       : 保持本窗口开启即可正常创作；按 Ctrl+C 安全保存并退出")
    print("-" * 62)

    if not args.no_browser:
        try:
            webbrowser.open(app_url)
        except Exception:
            pass

    if not children:
        print("[完成] 双服务均已在后台运行中，已为您打开浏览器工作台。")
        return 0

    try:
        while True:
            for name, proc, _ in children:
                rc = proc.poll()
                if rc is not None:
                    print(f"[警告] 服务 {name} 已退出 (code={rc})，正在安全停止关联进程…")
                    raise KeyboardInterrupt
            time.sleep(1.2)
    except KeyboardInterrupt:
        print("\n[退出] 正在安全同步 SQLite WAL 索引并关闭服务…")
        for _, proc, fh in children:
            if proc.poll() is None:
                proc.terminate()
        for _, proc, fh in children:
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
            try:
                fh.close()
            except Exception:
                pass
        print("[已关闭] 感谢使用镜界 · AI 竖屏短剧工作台！")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
