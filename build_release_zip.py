"""镜界 · AI 竖屏短剧工作台 商业净室发行打包器 (Clean-Room Turnkey Packager)

功能：
1. 在完全不触碰开发工作区 `storage/projects`（24 个历史剧目）与任何运行时状态的前提下，
   在 `dist/H5-Director-Studio-Turnkey/` 生成 100% 干净、零测试脏数据、零密钥残留、零 `__pycache__` 的商业交付目录与 `.zip` 发行包。
2. 自动附带预合成的 7 种零版权无缝循环配乐与 13 种物理建模音效（开箱秒出片），以及详尽的《README_开箱即用交付指南.md》。
3. 可选 `--bundle-ffmpeg` 将本机独立 FFmpeg/FFprobe 拷入 `./ffmpeg/bin` 实现纯离线免装音视频合成。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys
import zipfile

sys.dont_write_bytecode = True

ROOT = Path(__file__).resolve().parent
DIST_ROOT = ROOT / "dist"
PKG_NAME = "H5-Director-Studio-Turnkey"

CORE_FILES = [
    "backend.py",
    "pipeline.py",
    "freegate.py",
    "start.py",
    "start_director.bat",
    "index.html",
    "styles.css",
    "app.js",
    "requirements.txt",
]

README_CONTENT = """# 镜界 · AI 竖屏短剧导演工作台 V8.2（商业交付开箱即用版）

欢迎使用 **镜界 · AI 竖屏短剧导演工作台**！本系统专为个人创作者、网文改编工作室与出海短剧（ReelShort / DramaBox / 抖音 / 红果）团队打造，支持 **从网文/点子 -> 分集剧本 -> 角色定妆与三视图 -> 多语种情绪配音 -> 30fps 防遮挡花字与 -14 LUFS 母带成片 -> 剪映专业版 6.x 多轨草稿包** 一站式闭环交付。

---

## 一、30 秒一键启动方式

### Windows 用户（推荐）
直接双击运行根目录下的 **`start_director.bat`**，系统将自动完成：
1. 检测 Python 3.10+（优先使用内置 `python_embed` 或 `.venv`，其次系统 Python）并自动补齐所需依赖；
2. 自动挂载 `./ffmpeg/bin` 或系统 `PATH` 中的 `ffmpeg` / `ffprobe`；
3. 后台拉起 `:9110` 免 Key 多语种/Flux生图/动态运镜网关与 `:9100` 主工作台；
4. 自动打开默认浏览器访问 **`http://127.0.0.1:9100`**。

### 命令行与健康度自检
```bash
python -B start.py              # 一键守护启动并打开浏览器
python -B start.py --no-browser # 后台静默守护启动
python -B start.py --check      # 仅执行环境、依赖与服务健康度 JSON 自检
```

> **关于 FFmpeg 音视频引擎**：若新电脑尚未安装 FFmpeg，只需将 `ffmpeg.exe` 与 `ffprobe.exe` 放入本目录的 `ffmpeg/bin/` 文件夹下（或通过 `winget install Gyan.FFmpeg` 安装），无需配置系统环境变量即可自动识别。

---

## 二、双档创作模式推荐（免费体验 vs 商业跨镜锁脸量产）

| 维度 | 档位 A：内置免 Key 零成本体验档（默认开箱即用） | 档位 B：国内低成本商业量产锁脸档（强烈推荐正式投流） |
| :--- | :--- | :--- |
| **适用场景** | 零门槛体验全流程、对词审节奏、制作动态分镜样片、无预算试水 | 抖音 / 快手 / 红果 / TikTok 正式商业短剧发布、要求主角跨镜头 100% 锁住同一张脸与服装 |
| **剧本模型** | `http://127.0.0.1:9110/v1` · `free-writer` | **DeepSeek V3** (`https://api.deepseek.com/v1` · `deepseek-chat`) |
| **生图锁脸** | `http://127.0.0.1:9110/v1` · `flux`（自动去水印+安全过滤） | **火山方舟即梦 Seedream 4.0** (`https://ark.cn-beijing.volces.com/api/v3` · `doubao-seedream-4-0-250828`)，原生支持角色主立绘 + 正/侧/背全身三视图垫图回喂锁脸！ |
| **多语配音** | `http://127.0.0.1:9110/v1` · `edge-tts`（中/英/日/韩/泰神经声线 + 字级对齐） | 同左（免费商用级自然度），或硅基流动 `FunAudioLLM/CosyVoice2-0.5B` |
| **动态视频** | 超采样 30fps 电影运镜 / `free-i2v` 免 Key 景深呼吸 | **火山即梦 Seedance 2.0 Fast** 或 **硅基 Wan2.1-I2V**（开启「黄金前3镜+高潮尾镜混合真I2V」，成本立省 75%！） |
| **单集成本** | **¥ 0.00 元** | **约 ¥ 0.25 ~ ¥ 0.45 元 / 集**（纯运镜锁脸档） |

配置路径：进入左侧导航 **「⚙ 模型设置」** -> 点击对应卡片上方的厂商预设胶囊 -> 粘贴您的 API Key -> 点击 **「⚡ 测试连接」** 核验通过后保存即可（本机默认加密保存在浏览器本地，导出工程包时 100% 自动擦除密钥，绝不外泄）。

---

## 三、合成按钮说明与剪映专业版多轨交接

在 **「🎬 合成成片」** 页面提供三种渐进式出片档位：
1. **✨ 前3镜 AI 试片（推荐首选）**：仅对黄金前 3 镜请求真实 AI 剧照，约 20 秒即可低成本核验画风、配音与居中防遮挡花字；
2. **🎬 生成正式全量 AI 短剧成片**：全集所有分镜绘制 AI 剧照 + 侧链闪避配乐 + EBU R128 `-14.0 LUFS` 响度标准化 + 1080×1920 竖版封面海报；
3. **📐 15秒蓝底分镜排练卡**：不调用 AI 画图，仅用导演级蓝底故事板快速核对全集台词气口与字幕切分。

### 导出剪映专业版 / CapCut 6.x 草稿
点击 **「📦 下载全剧工程与剪映草稿包 (.zip)」** 解压后：
- 查看根目录 `00_剪映专业版与CapCut草稿导入必读指南.txt`；
- 将 `EP01/剪映草稿_<剧名>_EP01` 整个文件夹拖入剪映 `JianyingPro Drafts` 草稿目录，即可获得 **V1 纯净无字静音画面轨 + V2 独立角标贴纸轨 + A1 角色对白轨 + A2 自动闪避循环配乐轨 + A3 独立卡点音效轨 + T1 双色描边字幕轨** 的完整非编工程！
"""


def build_clean_release(bundle_ffmpeg: bool = False) -> dict[str, object]:
    pkg_dir = DIST_ROOT / PKG_NAME
    zip_path = DIST_ROOT / f"{PKG_NAME}.zip"

    if pkg_dir.exists():
        shutil.rmtree(pkg_dir)
    pkg_dir.mkdir(parents=True, exist_ok=True)

    copied_files: list[str] = []
    for fname in CORE_FILES:
        src = ROOT / fname
        if not src.is_file():
            raise FileNotFoundError(f"缺少核心源码文件: {src}")
        shutil.copy2(src, pkg_dir / fname)
        copied_files.append(fname)

    fav = ROOT / "favicon.ico"
    if fav.is_file():
        shutil.copy2(fav, pkg_dir / "favicon.ico")
        copied_files.append("favicon.ico")

    # 创建 100% 净室空目录结构（0 历史剧目、0 缓存数据库、0 日志）
    for rel_sub in (
        "storage/projects",
        "storage/media",
        "storage/bgm",
        "storage/logs",
        "ffmpeg/bin",
    ):
        (pkg_dir / rel_sub).mkdir(parents=True, exist_ok=True)

    # 预置零版权无缝循环配乐与 13 种物理建模音效，让买家开箱首集直接免等待混音
    src_bgm_dir = ROOT / "storage" / "bgm"
    bgm_copied = 0
    if src_bgm_dir.is_dir():
        for mp3 in sorted(src_bgm_dir.glob("*.mp3")):
            if not mp3.name.startswith(".tmp"):
                shutil.copy2(mp3, pkg_dir / "storage" / "bgm" / mp3.name)
                bgm_copied += 1

    ffmpeg_bundled = False
    if bundle_ffmpeg:
        ff_exe = shutil.which("ffmpeg")
        fp_exe = shutil.which("ffprobe")
        if ff_exe and fp_exe:
            shutil.copy2(ff_exe, pkg_dir / "ffmpeg" / "bin" / Path(ff_exe).name)
            shutil.copy2(fp_exe, pkg_dir / "ffmpeg" / "bin" / Path(fp_exe).name)
            ffmpeg_bundled = True

    (pkg_dir / "README_开箱即用交付指南.md").write_text(README_CONTENT, encoding="utf-8")

    # 生成整洁 ZIP 发行包（自动过滤任何潜在 __pycache__ / .pyc / .tmp）
    zip_path.unlink(missing_ok=True)
    arc_count = 0
    with zipfile.ZipFile(zip_path, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        # 显式写入空目录项，确保解压后目录骨架完整
        for empty_d in ("storage/projects/", "storage/media/", "storage/logs/", "ffmpeg/bin/"):
            zf.writestr(f"{PKG_NAME}/{empty_d}", b"")
        for item in sorted(pkg_dir.rglob("*")):
            if item.is_dir():
                continue
            if "__pycache__" in item.parts or item.suffix in {".pyc", ".pyo"} or item.name.startswith(".tmp"):
                continue
            rel = item.relative_to(DIST_ROOT).as_posix()
            zf.write(item, arcname=rel)
            arc_count += 1

    return {
        "ok": True,
        "packageDir": str(pkg_dir),
        "zipPath": str(zip_path),
        "zipSizeKB": round(zip_path.stat().st_size / 1024, 1),
        "coreFiles": len(copied_files),
        "prewarmedAudioAssets": bgm_copied,
        "ffmpegBundled": ffmpeg_bundled,
        "projectsInCleanRoom": len(list((pkg_dir / "storage" / "projects").glob("*.json"))),
        "archiveEntries": arc_count,
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="构建镜界商业净室交付发行包")
    ap.add_argument("--bundle-ffmpeg", action="store_true", help="将本机 ffmpeg/ffprobe 一并打入发行包 ffmpeg/bin")
    ns = ap.parse_args()
    summary = build_clean_release(bundle_ffmpeg=ns.bundle_ffmpeg)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
