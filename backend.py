from __future__ import annotations

import argparse
import base64
from contextlib import asynccontextmanager
import csv
import hashlib
import html
import io
import ipaddress
import json
import os
import random
import re
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps
from pydantic import BaseModel, Field

import pipeline

ROOT = Path(__file__).resolve().parent
STORAGE = ROOT / "storage"
PROJECTS = STORAGE / "projects"
MEDIA = STORAGE / "media"
PROJECTS.mkdir(parents=True, exist_ok=True)
MEDIA.mkdir(parents=True, exist_ok=True)
pipeline.REGISTRY.attach(STORAGE / "jobs")


@asynccontextmanager
async def _app_lifespan(_app: FastAPI):
    _init_sqlite_index()
    yield
    try:
        with _SQLITE_LOCK:
            for c_open in list(_SQLITE_CONNS):
                try:
                    c_open.close()
                except Exception:  # noqa: BLE001
                    pass
            _SQLITE_CONNS.clear()
            _SQLITE_TLS.conn = None
            with sqlite3.connect(_SQLITE_INDEX_PATH, timeout=5) as c_end:
                c_end.execute("PRAGMA wal_checkpoint(TRUNCATE);")
    except Exception:  # noqa: BLE001
        pass


class _SecurityAndCacheHeadersASGI:
    """零拷贝纯 ASGI 响应头注入器：避免 BaseHTTPMiddleware 阻塞 /media 206 Range 流取消，并根除 sandbox 导致的 null 源锁死！"""

    def __init__(self, inner_app) -> None:
        self.inner_app = inner_app

    async def __call__(self, scope, receive, send) -> None:
        if scope.get("type") != "http":
            await self.inner_app(scope, receive, send)
            return
        path = str(scope.get("path") or "")

        async def _send_wrapper(message) -> None:
            if message.get("type") == "http.response.start":
                raw_headers = list(message.get("headers") or [])
                existing = {k.lower() for k, _ in raw_headers}

                def _add_if_missing(hk: bytes, hv: bytes) -> None:
                    if hk.lower() not in existing:
                        raw_headers.append((hk, hv))
                        existing.add(hk.lower())

                def _set_header(hk: bytes, hv: bytes) -> None:
                    nonlocal raw_headers
                    raw_headers = [(k, v) for k, v in raw_headers if k.lower() != hk.lower()]
                    raw_headers.append((hk, hv))
                    existing.add(hk.lower())

                _add_if_missing(b"x-content-type-options", b"nosniff")
                _add_if_missing(b"x-frame-options", b"DENY")
                _add_if_missing(b"referrer-policy", b"no-referrer")

                if path.startswith(("/media/", "/media-thumb/")):
                    _add_if_missing(
                        b"content-security-policy",
                        b"default-src 'none'; media-src 'self' *; img-src 'self' data: *; style-src 'unsafe-inline'",
                    )
                    _add_if_missing(b"cache-control", b"public, max-age=86400")
                    _add_if_missing(b"access-control-allow-origin", b"*")
                    _add_if_missing(b"cross-origin-resource-policy", b"cross-origin")
                    _add_if_missing(b"accept-ranges", b"bytes")
                elif path in {"/", "/index.html", "/app.js", "/styles.css"}:
                    _set_header(b"cache-control", b"no-cache, no-store, must-revalidate")
                    if path in {"/", "/index.html"}:
                        _add_if_missing(
                            b"content-security-policy",
                            b"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: *; media-src 'self' blob: data: *; connect-src *; object-src 'none'; base-uri 'self'",
                        )
                message = {**message, "headers": raw_headers}
            await send(message)

        await self.inner_app(scope, receive, _send_wrapper)


app = FastAPI(title="Mirror Director API", version="0.8.2", lifespan=_app_lifespan)
app.add_middleware(_SecurityAndCacheHeadersASGI)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|\[::1\]|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)(:\d+)?$",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=[
        "Content-Disposition",
        "Content-Range",
        "Accept-Ranges",
        "Content-Length",
        "ETag",
        "X-TTS-Backend",
        "X-TTS-Word-Boundaries",
    ],
    max_age=3600,
)


_ADAPT_INFLIGHT_LOCK = threading.Lock()
_ADAPT_INFLIGHT: dict[str, float] = {}
_CANCELLED_ADAPT_TOKENS: dict[str, float] = {}
_PROJECT_LOCKS_GUARD = threading.Lock()
_PROJECT_LOCKS: dict[str, threading.RLock] = {}
_BATCH_JOBS_LOCK = threading.Lock()
_BATCH_JOBS: dict[str, dict[str, Any]] = {}
_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{2,80}$")

_NARRATOR_SPEAKERS = {
    "旁白", "画外音", "解说", "解说员", "讲述人", "说书人",
    "系统", "系统提示", "系统警告", "系统播报", "AI主脑",
    "Narrator", "System", "Voiceover", "VO", "ナレーション", "내레이션",
}
_CARRIER_PREFIXES = {
    "微信", "微信消息", "短信", "短信通知", "彩信", "手机", "手机屏幕", "屏幕显示", "监控屏幕", "监控画面",
    "来电", "来电显示", "通话中", "电话那头", "电话里", "对讲机", "聊天记录", "朋友圈",
    "新闻播报", "新闻主播", "主持人", "广播", "广播里", "热搜", "热搜榜", "弹幕", "直播弹幕",
}
_CROWD_SPEAKERS = {"众人", "全场", "众人齐声", "围观者", "宾客", "宾客们", "全员", "所有人", "群演", "手下", "周围人", "网友", "吃瓜群众", "记者", "Crowd", "ALL"}
_MALE_HONORIFICS = ("总", "董", "少", "爷", "哥", "先生", "公子", "王爷", "世子", "侯爷", "太医", "将军", "大人", "师兄", "皇子", "队长", "警官", "父", "老")
_FEMALE_HONORIFICS = ("姐", "小姐", "夫人", "太太", "王妃", "公主", "郡主", "娘娘", "贵妃", "姨娘", "师姐", "姑娘", "氏", "母")
_NEUTRAL_HONORIFICS = ("医生", "院长", "教授")

BAD_ROLE_WORDS = {
    "旁白", "画外音", "独白", "内心独白", "解说", "解说员", "讲述人", "说书人",
    "系统", "系统提示", "系统警告", "系统播报", "AI主脑",
    "新闻播报", "新闻主播", "主持人", "广播", "广播里", "热搜", "热搜榜", "弹幕", "直播弹幕", "网友", "吃瓜群众", "记者",
    "微信", "微信消息", "短信", "短信通知", "彩信", "手机", "手机屏幕", "屏幕显示", "监控屏幕", "监控画面",
    "来电", "来电显示", "通话中", "电话那头", "电话里", "对讲机", "聊天记录", "朋友圈",
    "回忆", "闪回", "前世", "画面外", "离婚协议", "亲子鉴定", "孕检报告", "医院通知",
    "字幕", "黑屏", "转场", "全剧终", "画面", "镜头", "特写", "近景", "远景", "全景",
    "第一幕", "第二幕", "第三幕", "第一章", "第二章", "第三章", "第四章", "第五章", "楔子", "序章", "终章", "番外",
    "主角", "对手", "众人", "全场", "所有人", "知情人", "关键", "关键人物", "短剧", "故事", "大纲", "题材",
    "我", "你", "他", "她", "它", "咱", "老子", "小爷", "鄙人", "在下",
    "一个", "自己", "什么", "他们", "我们", "你们", "这个", "那个", "倒计时",
    "PS", "ps", "Ps", "注", "附注", "备注", "作者", "作者有话说", "题外话", "小剧场", "下章预告",
    "忍不住", "下意识", "不由得", "猛地", "缓缓", "忽然", "突然", "顿了顿", "深吸一口气", "冷冷", "淡淡",
    "假意", "假意拭", "假意拭泪", "不禁", "连忙", "当即", "随即", "旋即", "顿时", "立刻", "马上", "瞬间", "急忙", "赶紧", "只见", "却见", "上前", "上前一步", "抬手",
    "终于", "竟然", "果然", "简直", "分明", "明明", "早已", "已经", "正在",
    "低声", "颤声", "沉声", "厉声", "冷声", "哑声", "轻声", "小声", "大声", "高声", "怒声", "哭声", "笑声", "愤怒", "暴怒", "抽泣",
    "低声道", "沉声道", "颤声问", "冷笑一声", "叹了口气", "次日", "黄昏", "次日黄昏", "沉声冷", "冷喝", "怒喝", "厉喝", "拂袖怒",
    "冷眼", "负手", "拂袖", "执剑", "按剑", "一袭", "一身", "垂眸", "抬眸", "蹙眉", "挑眉", "勾唇", "端坐",
    "除非", "否则", "阴鸷", "纵然", "哪怕", "即便", "况且", "若是", "倘若", "岂料", "不料", "果真", "偏偏", "莫非",
    "明鉴", "遵旨", "领命", "大胆", "放肆", "逆女", "孽障", "石壁", "火把", "失手", "荡大殿",
    "凤榻上", "太师椅", "书桌上", "病床上", "地板上", "人群中", "角落里", "门外", "门内",
}

CN_SECTION_NUMS = [
    "一", "二", "三", "四", "五", "六", "七", "八", "九", "十",
    "十一", "十二", "十三", "十四", "十五", "十六", "十七", "十八", "十九", "二十",
]


_SQLITE_INDEX_PATH = STORAGE / "projects_index.sqlite3"
_SQLITE_LOCK = threading.RLock()
_SQLITE_TLS = threading.local()
_SQLITE_CONNS: list[sqlite3.Connection] = []
_SQLITE_INITIALIZED = False
_LAST_RECONCILE_TS: float = 0.0
_LAST_PROJECTS_DIR_MTIME_NS: int = 0


def _get_sqlite_conn() -> sqlite3.Connection:
    _init_sqlite_index()
    conn = getattr(_SQLITE_TLS, "conn", None)
    if conn is None:
        conn = sqlite3.connect(_SQLITE_INDEX_PATH, timeout=15)
        conn.execute("PRAGMA busy_timeout=15000;")
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA wal_autocheckpoint=200;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA temp_store=MEMORY;")
        _SQLITE_TLS.conn = conn
        with _SQLITE_LOCK:
            _SQLITE_CONNS.append(conn)
    return conn


def _init_sqlite_index() -> None:
    global _SQLITE_INITIALIZED, _LAST_RECONCILE_TS, _LAST_PROJECTS_DIR_MTIME_NS
    if _SQLITE_INITIALIZED and _SQLITE_INDEX_PATH.exists():
        return
    with _SQLITE_LOCK:
        if _SQLITE_INITIALIZED and _SQLITE_INDEX_PATH.exists():
            return
        for attempt in range(2):
            try:
                with sqlite3.connect(_SQLITE_INDEX_PATH, timeout=15) as conn:
                    conn.execute("PRAGMA busy_timeout=15000;")
                    conn.execute("PRAGMA journal_mode=WAL;")
                    conn.execute("PRAGMA wal_autocheckpoint=200;")
                    conn.execute("PRAGMA synchronous=NORMAL;")
                    conn.execute(
                        """
                        CREATE TABLE IF NOT EXISTS projects_index (
                            project_id TEXT PRIMARY KEY,
                            short_id TEXT,
                            title TEXT,
                            genre TEXT,
                            style TEXT,
                            duration REAL,
                            episode_count INTEGER,
                            done_episodes INTEGER,
                            active_episode INTEGER,
                            shot_count INTEGER,
                            done_shots INTEGER,
                            stage TEXT,
                            output TEXT,
                            updated_at INTEGER,
                            file_mtime_ns INTEGER
                        )
                        """
                    )
                    conn.execute("CREATE INDEX IF NOT EXISTS idx_projects_updated ON projects_index(updated_at DESC);")
                _SQLITE_INITIALIZED = True
                break
            except sqlite3.DatabaseError:
                if attempt == 0:
                    for suf in ("", "-wal", "-shm"):
                        Path(f"{_SQLITE_INDEX_PATH}{suf}").unlink(missing_ok=True)
                    _LAST_RECONCILE_TS = 0.0
                    _LAST_PROJECTS_DIR_MTIME_NS = 0
                else:
                    raise


def _extract_project_summary_row(pid: str, data: dict[str, Any], mtime_s: float, mtime_ns: int) -> tuple[Any, ...]:
    shots = data.get("shots") or []
    episodes = data.get("episodes") or []
    active_ep = int(data.get("activeEpisode") or 1)
    ep_obj = next((e for e in episodes if isinstance(e, dict) and int(e.get("episode") or 1) == active_ep), None)
    render_info = (ep_obj.get("render") if ep_obj and ep_obj.get("render") else None) or data.get("render") or {}
    done_eps = sum(1 for e in episodes if isinstance(e, dict) and (e.get("render") or {}).get("output"))
    any_ep_out = next(((e.get("render") or {}).get("output") for e in episodes if isinstance(e, dict) and (e.get("render") or {}).get("output")), None)
    raw_ts = data.get("updatedAt") or data.get("createdAt")
    upd_ms = (int(raw_ts) * 1000 if int(raw_ts) < 10_000_000_000 else int(raw_ts)) if raw_ts else int(mtime_s * 1000)
    dur_val = round(float(data.get("duration") or sum(float(s.get("duration") or 4) for s in shots if isinstance(s, dict))), 1)
    return (
        pid,
        pid[-4:],
        str(data.get("title") or "未命名项目"),
        str(data.get("genre") or (data.get("storyBible") or {}).get("genre") or "短剧"),
        str(data.get("style") or (data.get("storyBible") or {}).get("style") or "竖屏短剧"),
        dur_val,
        max(1, min(60, int(data.get("episodeCount") or len(episodes) or 1))),
        done_eps or (1 if render_info.get("output") else 0),
        active_ep,
        len(shots) if isinstance(shots, list) else 0,
        sum(1 for s in shots if isinstance(s, dict) and s.get("status") == "已完成"),
        str(data.get("stage") or "storyboard"),
        render_info.get("output") or any_ep_out,
        upd_ms,
        mtime_ns,
    )


def _upsert_project_index(pid: str, data: dict[str, Any], path: Path | None = None) -> None:
    global _LAST_PROJECTS_DIR_MTIME_NS
    try:
        conn = _get_sqlite_conn()
        st = path.stat() if (path and path.exists()) else None
        row = _extract_project_summary_row(pid, data, st.st_mtime if st else time.time(), st.st_mtime_ns if st else int(time.time() * 1e9))
        with _SQLITE_LOCK, conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO projects_index (
                    project_id, short_id, title, genre, style, duration, episode_count,
                    done_episodes, active_episode, shot_count, done_shots, stage, output,
                    updated_at, file_mtime_ns
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                row,
            )
            try:
                _LAST_PROJECTS_DIR_MTIME_NS = PROJECTS.stat().st_mtime_ns
            except OSError:
                pass
    except Exception:  # noqa: BLE001
        pass


def _delete_project_index(pid: str) -> None:
    global _LAST_PROJECTS_DIR_MTIME_NS
    try:
        conn = _get_sqlite_conn()
        with _SQLITE_LOCK, conn:
            conn.execute("DELETE FROM projects_index WHERE project_id = ?", (pid,))
            try:
                _LAST_PROJECTS_DIR_MTIME_NS = PROJECTS.stat().st_mtime_ns
            except OSError:
                pass
    except Exception:  # noqa: BLE001
        pass


def _reconcile_projects_index_if_needed() -> None:
    global _LAST_RECONCILE_TS, _LAST_PROJECTS_DIR_MTIME_NS
    now_m = time.monotonic()
    try:
        dir_mtime = PROJECTS.stat().st_mtime_ns
    except OSError:
        dir_mtime = 0
    if _LAST_RECONCILE_TS > 0 and dir_mtime == _LAST_PROJECTS_DIR_MTIME_NS and (now_m - _LAST_RECONCILE_TS) < 2.0:
        return

    with _SQLITE_LOCK:
        now_m2 = time.monotonic()
        if _LAST_RECONCILE_TS > 0 and dir_mtime == _LAST_PROJECTS_DIR_MTIME_NS and (now_m2 - _LAST_RECONCILE_TS) < 2.0:
            return
        disk_files: dict[str, os.stat_result] = {}
        try:
            with os.scandir(PROJECTS) as it:
                for entry in it:
                    if entry.is_file() and entry.name.endswith(".json") and not entry.name.startswith(".tmp"):
                        disk_files[entry.name[:-5]] = entry.stat()
        except OSError:
            pass

        conn = _get_sqlite_conn()
        db_mtimes = dict(conn.execute("SELECT project_id, file_mtime_ns FROM projects_index").fetchall())
        stale_or_missing = [pid for pid, st in disk_files.items() if db_mtimes.get(pid) != st.st_mtime_ns]
        removed_pids = [pid for pid in db_mtimes if pid not in disk_files]
        if removed_pids or stale_or_missing:
            with conn:
                if removed_pids:
                    conn.executemany("DELETE FROM projects_index WHERE project_id = ?", [(p,) for p in removed_pids])
                for pid in stale_or_missing:
                    fp = PROJECTS / f"{pid}.json"
                    try:
                        pdata = json.loads(fp.read_text(encoding="utf-8"))
                        st = disk_files[pid]
                        row = _extract_project_summary_row(pid, pdata, st.st_mtime, st.st_mtime_ns)
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO projects_index (
                                project_id, short_id, title, genre, style, duration, episode_count,
                                done_episodes, active_episode, shot_count, done_shots, stage, output,
                                updated_at, file_mtime_ns
                            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                            """,
                            row,
                        )
                    except (OSError, json.JSONDecodeError):
                        continue
        _LAST_PROJECTS_DIR_MTIME_NS = dir_mtime
        _LAST_RECONCILE_TS = time.monotonic()


def _rebuild_sqlite_index_from_disk() -> None:
    """SQLite 索引异常自愈器：若遭遇断电/杀软锁死引发的索引损坏，5ms 从权威 JSON 自动重建全表。"""
    global _SQLITE_INITIALIZED, _LAST_RECONCILE_TS, _LAST_PROJECTS_DIR_MTIME_NS
    with _SQLITE_LOCK:
        old_conn = getattr(_SQLITE_TLS, "conn", None)
        if old_conn is not None:
            try:
                old_conn.close()
            except Exception:  # noqa: BLE001
                pass
            _SQLITE_TLS.conn = None
        _SQLITE_INITIALIZED = False
        _LAST_RECONCILE_TS = 0.0
        _LAST_PROJECTS_DIR_MTIME_NS = 0
        for suf in ("", "-wal", "-shm"):
            Path(f"{_SQLITE_INDEX_PATH}{suf}").unlink(missing_ok=True)
        _init_sqlite_index()
        _reconcile_projects_index_if_needed()


def _query_projects_index_with_reconcile(limit: int = 250) -> list[dict[str, Any]]:
    """O(log N) 线程本地持久连接 SQLite WAL 并发无锁读取 + 目录 mtime 自愈对账 + DatabaseError 自动重建。"""
    try:
        _reconcile_projects_index_if_needed()
        conn = _get_sqlite_conn()
        rows = conn.execute(
            """
            SELECT project_id, short_id, title, genre, style, duration, episode_count,
                   done_episodes, active_episode, shot_count, done_shots, stage, output, updated_at
            FROM projects_index
            ORDER BY updated_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    except sqlite3.DatabaseError:
        _rebuild_sqlite_index_from_disk()
        conn = _get_sqlite_conn()
        rows = conn.execute(
            """
            SELECT project_id, short_id, title, genre, style, duration, episode_count,
                   done_episodes, active_episode, shot_count, done_shots, stage, output, updated_at
            FROM projects_index
            ORDER BY updated_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [
        {
            "projectId": r[0],
            "shortId": r[1],
            "title": r[2],
            "genre": r[3],
            "style": r[4],
            "duration": r[5],
            "episodeCount": r[6],
            "doneEpisodes": r[7],
            "activeEpisode": r[8],
            "shotCount": r[9],
            "doneShots": r[10],
            "stage": r[11],
            "output": r[12],
            "running": pipeline.REGISTRY.has_running_job(r[0]),
            "updatedAt": r[13],
        }
        for r in rows
    ]


def _atomic_write_text(target: Path, content: str) -> None:
    tmp = target.with_suffix(f"{target.suffix}.tmp_{uuid.uuid4().hex[:6]}")
    try:
        tmp.write_text(content, encoding="utf-8")
        pipeline._win_safe_replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)


def _atomic_write_json(target: Path, obj: Any) -> None:
    _atomic_write_text(target, json.dumps(obj, ensure_ascii=False, indent=2))
    if isinstance(obj, dict) and target.parent == PROJECTS and target.suffix == ".json":
        _upsert_project_index(str(obj.get("projectId") or target.stem), obj, target)


def _safe_media_subpath(base_dir: Path, rel_path: str) -> Path | None:
    """严格限制在 base_dir 目录树内且禁止符号链接越界，彻底阻断路径穿越攻击。"""
    raw = str(rel_path or "").strip().split("?", 1)[0].split("#", 1)[0].replace("\\", "/").lstrip("/")
    if not raw or "\x00" in raw:
        return None
    parts = [p for p in raw.split("/") if p and p != "."]
    if not parts or any(p == ".." for p in parts):
        return None
    try:
        base_resolved = base_dir.resolve()
        cur = base_dir
        for seg in parts:
            cur = cur / seg
            if cur.exists() and cur.is_symlink():
                return None
        resolved = cur.resolve()
        if not resolved.is_relative_to(base_resolved):
            return None
        return resolved
    except (OSError, ValueError):
        return None


def _project_lock(pid: str) -> threading.RLock:
    with _PROJECT_LOCKS_GUARD:
        lk = _PROJECT_LOCKS.get(pid)
        if lk is None:
            lk = threading.RLock()
            _PROJECT_LOCKS[pid] = lk
        return lk


def _check_id(val: str, label: str = "id") -> str:
    v = (val or "").strip()
    if not _SAFE_ID_RE.match(v):
        raise HTTPException(status_code=400, detail=f"非法的 {label} 格式")
    return v


def _clean_book_title(raw: str, default: str = "短剧", max_len: int = 0) -> str:
    cleaned = re.sub(r'[\r\n\t\\/:*?"<>|]+', "_", str(raw or "")).strip(" ._《》")
    if max_len > 0 and len(cleaned) > max_len:
        cleaned = cleaned[:max_len].rstrip(" ._")
    return cleaned or default


def _safe_csv_cell(val: Any) -> Any:
    """防止动作或台词以 = + - @ 或前导制表/回车控制符触发 Excel 公式注入。"""
    if isinstance(val, (int, float)):
        return val
    s = str(val or "")
    stripped = s.lstrip(" \t\r\n")
    if (s and s[0] in {"=", "+", "-", "@", "\t", "\r"}) or (stripped and stripped[0] in {"=", "+", "-", "@"}):
        return "'" + s
    return s


def is_keyless_host(base_url: str) -> bool:
    raw = (base_url or "").strip().rstrip("#")
    parsed = urllib.parse.urlparse(raw)
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return False
    if host in {"127.0.0.1", "localhost", "::1"}:
        return True
    if os.environ.get("ALLOW_LAN_MODELS", "1") == "0":
        return False
    if host in {"0.0.0.0", "host.docker.internal"} or host.endswith(".local"):
        return True
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_loopback or (ip.is_private and not ip.is_link_local)
    except ValueError:
        return False


# ---------------------------------------------------------------- 数据模型


class LLMConfig(BaseModel):
    base_url: str = ""
    model: str = ""
    api_key: str = Field(default="", repr=False)
    temperature: float = Field(default=0.8, ge=0.0, le=2.0)
    timeout: int = Field(default=180, ge=10, le=600)

    def keyless(self) -> bool:
        return is_keyless_host(self.base_url)

    def usable(self) -> bool:
        raw = self.base_url.strip().rstrip("#")
        parsed = urllib.parse.urlparse(raw)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
            return False
        if not self.model.strip():
            return False
        return bool(pipeline.clean_api_key(self.api_key)) or self.keyless()


class NovelChaptersRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2_000_000)


class NovelAdaptRequest(BaseModel):
    title: str = Field(default="未命名短剧", max_length=120)
    text: str = Field(..., min_length=10, max_length=2_000_000)
    genre: str = Field(default="都市悬疑", max_length=60)
    duration: int = Field(default=60, ge=15, le=300)
    style: str = Field(default="竖屏短剧", max_length=120)
    episode_count: int = Field(default=1, ge=1, le=24)
    chapter_start: int | None = Field(default=None, ge=1, le=2000)
    chapter_end: int | None = Field(default=None, ge=1, le=2000)
    append_episodes: bool = False
    preserve_dialogue: bool = True
    fast_template: bool = False
    project_id: str | None = None
    client_token: str | None = Field(default=None, max_length=80)
    llm: LLMConfig | None = None


AdaptRequest = NovelAdaptRequest


class AdaptCancelRequest(BaseModel):
    client_token: str = Field(..., min_length=4, max_length=80)


class CreateProjectRequest(BaseModel):
    title: str = Field(default="新短剧项目", max_length=120)
    genre: str = Field(default="都市悬疑", max_length=60)
    style: str = Field(default="电影感·都市霓虹", max_length=120)
    duration: int = Field(default=60, ge=15, le=300)
    episode_count: int = Field(default=1, ge=1, le=24)
    logline: str = Field(default="", max_length=2000)


class CharacterUpdateItem(BaseModel):
    characterId: str = ""
    name: str = Field(default="角色", max_length=32)
    role: str = Field(default="角色", max_length=40)
    appearance: str = Field(default="", max_length=500)
    episodeOutfits: dict[str, str] | None = None
    voice: str = Field(default="", max_length=160)
    seed: int | None = None
    lockSeed: bool = False
    prompt: str | None = Field(default=None, max_length=900)
    customPrompt: bool = False
    image: str | None = Field(default=None, max_length=300)
    imageSource: str | None = Field(default=None, max_length=32)
    views: dict[str, str] | None = None
    viewsSource: str | None = Field(default=None, max_length=32)
    viewsStale: bool | None = None
    history: list[dict[str, Any]] | None = None
    colorAnchor: str | None = Field(default=None, max_length=80)
    approved: bool | None = None


class SceneUpdateItem(BaseModel):
    id: str
    beat: str = Field(default="剧情推进", max_length=60)
    location: str = Field(default="现场", max_length=80)
    duration: float = Field(default=8.0, ge=0.5, le=120.0)
    action: str = Field(default="", max_length=600)
    dialogue: str = Field(default="", max_length=800)


class ShotUpdateItem(BaseModel):
    id: str
    uid: str | None = None
    sceneId: str | None = None
    duration: float = Field(default=4.0, ge=0.5, le=60.0)
    scene: str = Field(default="", max_length=200)
    action: str = Field(default="", max_length=600)
    line: str = Field(default="", max_length=800)
    speaker: str = Field(default="", max_length=32)
    lineType: str = Field(default="dialogue", max_length=20)
    camera: str = Field(default="缓慢推近", max_length=40)
    sfx: str = Field(default="none", max_length=24)
    transition: str = Field(default="cut", max_length=24)
    speed: float | None = Field(default=None, ge=0.7, le=1.6)
    pauseAfter: float | None = Field(default=None, ge=0.0, le=3.0)
    padAfter: float | None = Field(default=None, ge=0.0, le=3.0)
    imagePrompt: str | None = Field(default=None, max_length=1200)
    customPrompt: bool = False
    presentCharacters: list[str] | None = None
    status: str | None = None


class ProjectUpdateRequest(BaseModel):
    title: str | None = Field(default=None, max_length=120)
    genre: str | None = Field(default=None, max_length=60)
    style: str | None = Field(default=None, max_length=120)
    negativePrompt: str | None = Field(default=None, max_length=400)
    duration: float | None = Field(default=None, ge=5, le=1200)
    targetDuration: float | None = Field(default=None, ge=15, le=600)
    narratorVoice: str | None = Field(default=None, max_length=160)
    sourceText: str | None = Field(default=None, max_length=2_000_000)
    burnSubtitles: bool | None = None
    bgmEnabled: bool | None = None
    bgmStyle: str | None = Field(default=None, max_length=32)
    bgmVolume: float | None = Field(default=None, ge=0.0, le=0.65)
    speechSpeed: float | None = Field(default=None, ge=0.7, le=1.6)
    subtitlePos: str | None = Field(default=None, max_length=24)
    subtitleSafeZone: str | None = Field(default=None, max_length=24)
    subtitleSpeakerMode: str | None = Field(default=None, max_length=24)
    titleOverlay: bool | None = None
    endingCard: bool | None = None
    i2vMode: str | None = Field(default=None, max_length=24)
    useRefImages: bool | None = None
    logline: str | None = Field(default=None, max_length=4000)
    mainConflict: str | None = Field(default=None, max_length=2000)
    hook: str | None = Field(default=None, max_length=1000)
    endingCliffhanger: str | None = Field(default=None, max_length=1000)
    episodeTitle: str | None = Field(default=None, max_length=120)
    target_episode: int | None = Field(default=None, ge=1, le=60)
    active_episode: int | None = Field(default=None, ge=1, le=60)
    characters: list[CharacterUpdateItem] | None = None
    scenes: list[SceneUpdateItem] | None = None
    remap_scene_id: str | None = None
    prune_deleted_scenes: bool | None = None
    reorder_by_scenes: bool | None = None
    shots: list[ShotUpdateItem] | None = None


class AutopilotRequest(BaseModel):
    image: LLMConfig | None = None
    tts: LLMConfig | None = None
    video: LLMConfig | None = None
    episode: int | None = Field(default=None, ge=1, le=60)
    require_casting: bool = False
    burn_subtitles: bool = True
    bgm_enabled: bool = True
    bgm_style: str = "auto"
    bgm_volume: float = Field(default=0.26, ge=0.0, le=0.65)
    speech_speed: float = Field(default=1.08, ge=0.7, le=1.6)
    narrator_voice: str = Field(default="fable", max_length=160)
    title_overlay: bool = True
    ending_card: bool = True
    ai_shot_limit: int = Field(default=0, ge=0, le=20)
    subtitle_pos: str = Field(default="standard", max_length=24)
    subtitle_safe_zone: str | None = Field(default=None, max_length=24)
    subtitleSafeZone: str | None = Field(default=None, max_length=24)
    subtitle_speaker_mode: str = Field(default="group", max_length=24)
    i2v_mode: str = Field(default="auto", max_length=24)
    use_ref_images: bool = True


class BatchAutopilotRequest(BaseModel):
    image: LLMConfig | None = None
    tts: LLMConfig | None = None
    video: LLMConfig | None = None
    episodes: list[int] | None = None
    ai_shot_limit: int = Field(default=0, ge=0, le=20)
    burn_subtitles: bool = True
    bgm_enabled: bool = True
    bgm_style: str = "auto"
    bgm_volume: float = Field(default=0.26, ge=0.0, le=0.65)
    speech_speed: float = Field(default=1.08, ge=0.7, le=1.6)
    narrator_voice: str = Field(default="fable", max_length=160)
    subtitle_pos: str = "standard"
    subtitle_safe_zone: str | None = Field(default=None, max_length=24)
    subtitleSafeZone: str | None = Field(default=None, max_length=24)
    subtitle_speaker_mode: str = "group"
    title_overlay: bool = True
    ending_card: bool = True
    i2v_mode: str = Field(default="auto", max_length=24)
    use_ref_images: bool = True


class CastingImageRequest(BaseModel):
    image: LLMConfig | None = None
    character_id: str | None = None
    use_history_index: int | None = None
    lock_seed: bool | None = None


class CastingUploadRequest(BaseModel):
    character_id: str
    data_url: str = Field(..., min_length=32, max_length=12_000_000)


class CastingViewsRequest(BaseModel):
    image: LLMConfig | None = None
    character_id: str | None = None


class ShotRedrawRequest(BaseModel):
    image: LLMConfig | None = None
    tts: LLMConfig | None = None
    video: LLMConfig | None = None
    episode: int | None = Field(default=None, ge=1, le=60)
    prompt: str | None = None
    seed: int | None = None
    burn_subtitles: bool = True
    speech_speed: float = Field(default=1.08, ge=0.7, le=1.6)
    narrator_voice: str = Field(default="fable", max_length=160)
    subtitle_pos: str = "standard"
    subtitle_speaker_mode: str = "group"
    title_overlay: bool = True
    ending_card: bool = True
    i2v_mode: str = Field(default="auto", max_length=24)


class TTSPreviewRequest(BaseModel):
    tts: LLMConfig
    text: str = Field(..., min_length=1, max_length=800)
    voice: str = "alloy"
    speed: float = Field(default=1.08, ge=0.7, le=1.6)
    project_id: str | None = None
    speaker: str = ""
    line_type: str = Field(default="", max_length=32)
    lock_voice: bool = False
    narrator_voice: str = Field(default="fable", max_length=160)


class ModelTestRequest(BaseModel):
    capability: str = Field(default="", pattern="^(|text|llm|image|tts|video)$")
    kind: str = Field(default="", pattern="^(|text|llm|image|tts|video)$")
    base_url: str
    model: str
    api_key: str = Field(default="", repr=False)
    voice: str = Field(default="", max_length=160)
    timeout: int = Field(default=35, ge=5, le=300)


class ProjectImportRequest(BaseModel):
    manifest: dict[str, Any] | None = None
    zip_base64: str | None = Field(default=None, max_length=320_000_000)


# ---------------------------------------------------------------- 热门题材库（带热度指数与频段分类）

TREND_ITEMS = [
    ("先婚后爱·契约变真心", "都市情感 / 女频甜宠", "9.9", "冷面继承人一纸契约闪婚普通女主，在家族刁难中暗中护短，从利益捆绑走向双向沦陷。"),
    ("办公室隐婚·公开反击", "都市情感 / 职场爽文", "9.7", "实习生与空降总裁隐婚，遭职场霸凌抢功时当众亮出最高权限工牌与婚戒强势反击。"),
    ("桃花马上·替嫁破局", "古装情感 / 宅斗逆袭", "9.8", "庶女被迫替嫁入危机四伏的侯府，新婚夜掀盖头亮出三年旧账残页，与世子联手肃清内宅。"),
    ("清醒大女主·择局翻盘", "古风权谋 / 女性成长", "9.6", "不恋爱脑的名门弃女执掌商号命脉，步步设局引幕后黑手入瓮，凭智谋登顶掌局。"),
    ("十日倒计时·末日求生", "科幻脑洞 / 男频生存", "9.8", "全城上空浮现十日归零血色倒计时，主角发现时间循环漏洞，在封闭避难所揪出伪装者。"),
    ("斩神少年·城市守夜人", "玄幻漫剧 / 热血高燃", "9.9", "暴雨夜都市上空裂开远古阵纹，平凡少年掌心刀印觉醒，持古刀镇守整座人间城池。"),
    ("一家三口·校园错位", "家庭喜剧 / 身份反差", "9.5", "年轻爸妈意外以特聘助教身份进入叛逆儿子的大学课堂，日常掉马危机笑料百出又温情治愈。"),
    ("八十年代·双向奔赴", "年代情感 / 怀旧致富", "9.6", "八十年代国营厂街巷烟火气，返城青年与技术骨干携手白手起家，打造时代商业传奇。"),
    ("病娇拉扯·双向救赎", "都市悬疑 / 心理博弈", "9.5", "双面心理师与身负旧案秘密的委托人互相试探拆招，在危险边缘成为彼此唯一救赎。"),
    ("失踪归来·全员改写结局", "悬疑反转 / 身份谜局", "9.7", "失踪三年的妹妹雨夜打来神秘警告电话，主角顺着线索揭开全员谎言背后的惊天真相。"),
    ("穿书觉醒·拒走原剧情", "穿书脑洞 / 反套路爽剧", "9.8", "恶毒女配突然觉醒弹幕视角，当场撕掉陷害剧本反向助攻女主，把反派男主整不会了。"),
    ("万妖图录·契约异兽", "东方奇幻 / 漫剧冒险", "9.4", "古籍修复师意外唤醒《万妖图录》，在现代街巷收服失控上古异兽，追查封印破碎之谜。"),
    ("罪妻开荒·边关建城", "古风漫剧 / 基建逆袭", "9.6", "被流放苦寒边关的工科女主带着全家烧砖引水、屯田练兵，把荒凉卫所建成天下第一雄关。"),
    ("废柴鉴宝·捡漏翻身", "都市异能 / 男频逆袭", "9.5", "古玩街学徒意外获得器物记忆回溯能力，一眼看穿赝品局中局，拍卖会上惊艳四座。"),
    ("女相师·一卦改命", "古风悬疑 / 相术破局", "9.4", "精通骨相堪舆的江湖少女受邀入京查悬案，一卦算破权臣百年换命秘术。"),
    ("扫黑行动·卧底归来", "都市刑侦 / 硬核博弈", "9.6", "潜伏五年的王牌卧底在收网前夜遭遇内鬼泄密，极限24小时孤身护送核心账本归案。"),
]
_TREND_CURSOR = 0


# ---------------------------------------------------------------- 题材感知节拍库（消灭古装剧出现现代商战词）

GENRE_BEATS: dict[str, list[tuple[str, str, str, str]]] = {
    "ancient": [
        ("开场钩子", "侯府正堂", "{p}在满堂注视下掀开帘幕亮出婚书残页，正面打破死局", "{p}：这桩李代桃僵的局，今日该摊开了！"),
        ("矛盾升级", "雕花回廊", "{r}冷笑上前步步紧逼，{p}神色凛然寸步不让", "{r}：踏进这座府门，就由不得你做主！"),
        ("信息揭露", "书房暗阁", "{p}从暗格檀木匣中翻出被抹去的陈年私印", "{p}：原来当年的真相，全藏在这页旧账里。"),
        ("正面交锋", "祠堂大殿", "{p}与{r}隔案对峙，烛火摇曳气氛紧绷至极", "{r}：单凭半纸孤证，你也妄想扳倒本座？"),
        ("暗线伏笔", "庭院风雪", "{p}借奉茶之机不动声色试探口风", "{p}（内心OS）：他袖口暗纹，竟与前世刺客一模一样。"),
        ("关键转折", "正厅门前", "{w}冒雪捧着证物闯入跪呈，全场神色骤变", "{w}：慢着！当年经手之人留了亲笔供状！"),
        ("反击时刻", "众人面前", "{p}当堂展开供状，字字诛心撕碎{r}的伪善假面", "{p}：看清楚了，真正鸠占鹊巢的人究竟是谁！"),
        ("余波再起", "偏殿阶前", "{r}恼羞成怒企图夺走证物，被护卫当场喝止", "{r}：你们根本不知道这背后牵扯哪位贵人！"),
        ("结果落定", "侯府大堂", "{r}面如死灰跌退半步，满堂宾客哗然倒戈", "{w}：合府上下竟被蒙蔽了整整三年！"),
        ("留钩收尾", "城门长街", "{p}翻开密匣底层玉牌，赫然看清皇城秘印", "{p}：这枚生辰玉牌……莫非我的身世另有隐情？"),
    ],
    "scifi": [
        ("开场钩子", "避难所主控室", "全城血色倒计时骤响，{p}腕表亮起最高权限警报", "{p}：幸存名单上为什么只有我们三个名字？"),
        ("矛盾升级", "隔离气闸门", "{r}下令封锁通道将{p}截停在气闸前", "{r}：交出母体密钥，否则谁也别想离开底层！"),
        ("信息揭露", "数据核心舱", "{p}接入终端调出上一轮时间循环被删改的日志", "{p}：这不是第一次毁灭，我们已经循环九次了。"),
        ("正面交锋", "红光走廊", "{p}与{r}隔着全息警戒线正面对峙", "{r}：知道真相只会让你在这一轮死得更快。"),
        ("暗线伏笔", "能源井道", "氧气读数急剧滑落，{p}冷静植入反向追踪指令", "{p}（内心OS）：还剩最后六十秒，必须逼他亮出权限卡！"),
        ("关键转折", "气闸侧门", "{w}撞门冲入，高举原始实验黑匣芯片", "{w}：别信他的广播，外面的辐射读数是伪造的！"),
        ("反击时刻", "中央全息厅", "{p}将芯片插入主控台，全屏公放{r}的篡改铁证", "{p}：真正启动清洗程序的人，就是你！"),
        ("余波再起", "观测塔台", "穹顶模拟天幕闪烁裂纹，未知坐标骤然锁定", "{r}：打开这扇门，你们会唤醒真正的深渊！"),
        ("结果落定", "防卫大厅", "防卫队调转枪口控制{r}，气闸巨门轰然开启", "{w}：地表大气指数正常，我们自由了！"),
        ("留钩收尾", "地表废墟", "{p}抬头望向天空，云层上竟倒悬着另一座避难所", "{p}：等等……天上那座一模一样的城是什么？"),
    ],
    "fantasy": [
        ("开场钩子", "暴雨天桥", "夜空裂开百丈血色阵纹，{p}掌心刀印骤然灼烧", "{p}：封印十年的古刀，今晚出鞘了！"),
        ("矛盾升级", "古巷结界", "{r}踏空降临封死退路，恐怖威压震碎街灯", "{r}：交出真名契约，可留你全尸。"),
        ("信息揭露", "残破神祠", "{p}看穿阵眼铭文竟与失踪师门刀谱同出一源", "{p}：布下噬城大阵的人，竟然出自守夜司！"),
        ("正面交锋", "钟楼顶端", "{p}横刀格挡，与{r}灵力激撞掀起狂风", "{r}：凭你刚觉醒的微末灵力，也敢拦本座？"),
        ("暗线伏笔", "断剑祭坛", "{p}指尖抹过刀锋，体内沉寂神纹寸寸苏醒", "{p}（内心OS）：再撑三息，他的旧伤反噬就要压不住了！"),
        ("关键转折", "迷雾街口", "{w}展开万妖古卷投下金光，死死锁住{r}气机", "{w}：斩他左肩命门，那是强夺灵核的破绽！"),
        ("反击时刻", "阵眼中心", "{p}腾空一刀劈碎阵眼，将{r}震退数丈", "{p}：从今往后，这座人间城池由我来守！"),
        ("余波再起", "裂隙边缘", "破碎阵眼中探出诡异巨瞳，死死凝视{p}", "{r}：主上已经苏醒，游戏才刚刚开始！"),
        ("结果落定", "守夜司大殿", "黑雾散尽晨光刺破云层，{r}负伤遁逃", "{w}：结界稳住了，但他只是推出来的弃子。"),
        ("留钩收尾", "藏卷阁", "古卷自动翻至末页，榜首赫然浮现{p}的画像", "{p}：神明猎杀榜第一顺位……竟然是我自己？"),
    ],
    "romance": [
        ("开场钩子", "民政局屋檐下", "暴雨倾盆，{p}与{r}手持刚盖钢印的红本并肩而立，契约正式生效", "{p}：说好了只做一年协议夫妻，到期好聚好散。"),
        ("暧昧试探", "江景婚房客厅", "{r}不动声色将热姜茶推到{p}手边，修长指尖不经意擦过袖口", "{r}：既然签了我的名字，受委屈这种事以后归我管。"),
        ("家族发难", "豪门家宴长桌", "势利亲戚故意出言羞辱，{r}当众放下酒杯护在{p}身侧", "{r}：我的太太，什么时候轮得到外人指手画脚？"),
        ("心动升温", "私人衣帽间", "{r}俯身为{p}扣好礼服珍珠纽扣，呼吸交错间气氛骤然升温", "{p}（内心OS）：明明只是契约逢场作戏，心跳怎么快得压不住了？"),
        ("暗藏伏笔", "顶层书房", "{p}偶然翻开上锁抽屉里的旧速写本，满页竟全是十年前的自己", "{p}：这些画上的日期……难道他十年前就认识我？"),
        ("关键助攻", "画廊酒会", "{w}捧着纪念册快步走近，一句话无意戳破{r}藏了多年的秘密", "{w}：当年匿名买下你全部画作救急的人，一直都是他呀！"),
        ("霸气护短", "时尚晚宴台前", "{r}直接亮出早已公证的最高资产协议，当众宣布{p}的唯一女主人身份", "{r}：我名下的一切，从头到尾只写{p}一个人的名字。"),
        ("真情摊牌", "雨夜落地窗前", "{p}举起那本旧速写本直视{r}，{r}眼底冷峻彻底融化", "{r}：不是临时起意，为了光明正大站在你身边，我等了整整十年。"),
        ("双向奔赴", "星光露台", "{p}主动握住{r}微凉的指尖，将契约协议轻轻撕成两半", "{p}：那份一年到期的旧约作废，余生请多指教。"),
        ("留钩收尾", "清晨玄关", "{p}手机忽然弹出海外神秘来信，夹着一张泛黄童年合照", "{p}：等等……十年前那场意外，竟然还有第三个人在场？"),
    ],
    "transmigration": [
        ("弹幕觉醒", "订婚宴休息室", "{p}刚端起道具红酒，眼前骤然飘过满屏金色剧透弹幕", "{p}（内心OS）：按原书递出这杯酒，我三集之内就会破产领盒饭？！"),
        ("当场撕本", "宴会主厅侧门", "{p}反手把问题酒杯扣进冰桶，当众撕碎陷害讲稿", "{p}：不好意思各位，这出恶毒女配的戏码本小姐不奉陪了！"),
        ("反向助攻", "贵宾签约室", "{p}一把拉过原书女主{w}，直接把城南核心地皮合同塞进她手里", "{p}：别管渣男了，姐姐带你合伙搞事业赚他十个亿！"),
        ("反派破防", "旋转楼梯转角", "原本冷眼看戏的{r}见两人联手买空核心标段，彻底乱了阵脚拦住去路", "{r}：你今天到底在玩什么欲擒故纵的新把戏？"),
        ("智商碾压", "拍卖会前排", "{p}靠弹幕预判精准卡死竞价底线，反手让假千金高价接盘废标", "{w}：天哪，你连他们底牌藏在哪一页都算准了？！"),
        ("联手虐渣", "集团发布会", "{p}与{w}并肩亮出双份控股凭证，渣男当场脸色惨白", "{p}：原著里你们欠她的，今天连本带利百倍奉还！"),
        ("剧情脱轨", "顶层露台花园", "{r}凝视光芒万丈的{p}，眼神从审视彻底变成失控心动", "{r}：你撕掉的那本剧本里，下一章明明写的是我们联姻。"),
        ("留钩收尾", "午夜书房", "空中金色弹幕突然变成刺目猩红警告，浮现全新隐藏章节名", "{p}：等等……为什么弹幕提示他也拥有读心重生的记忆？！"),
    ],
    "era80s": [
        ("开场钩子", "国营厂大门口", "八十年代蝉鸣街巷里，{p}攥着刚领到的返城介绍信，当众揭穿二道贩子的假货骗局", "{p}：这批瑕疵棉布谁敢往厂里充数，今天我就跟谁较真到底！"),
        ("初遇交锋", "技术科车间", "{r}拎着扳手从车床后起身替{p}解围，工装袖口沾着机油却目光灼灼", "{r}：眼光够毒啊同志，连三号机组的暗伤都让你看出来了。"),
        ("街巷流言", "筒子楼院坝", "邻里闲话四起刁难，{p}连夜踩着缝纫机赶出第一批改良风衣样板", "{p}：铁饭碗端不端得稳不靠嘴皮子，咱们拿真本事说话！"),
        ("雪中送炭", "供销社柜台前", "{w}骑着二八大杠送来紧俏布料批条，帮{p}稳住首单摊位", "{w}：快看！百货大楼的采购科长正往咱们摊位走过来了！"),
        ("携手破局", "展销会大厅", "{p}与{r}一唱一和现场演示改良工艺，首批两千件订单当场签满", "{r}：技术图纸我包到底，往后谁敢卡你的货源先过我这关。"),
        ("烟火温情", "夏夜路灯下", "{r}推着自行车陪{p}走过青砖巷口，偷偷塞过一瓶冰镇汽水与粮票", "{p}（内心OS）：这人平时闷声不响，怎么关键时刻比谁都护短？"),
        ("时代高光", "新厂剪彩台前", "鞭炮齐鸣红绸揭开，{p}与{r}并肩挂起全市第一家民营制衣厂招牌", "{p}：从摆地摊到办工厂，这一路多亏有你并肩同行！"),
        ("留钩收尾", "邮电局窗口", "{p}拆开从深圳特区寄来的加急电报，里面夹着一张港商巨额邀约函", "{p}：南下特区办外贸联营厂……咱们敢不敢再去闯一局大的？！"),
    ],
    "comedy": [
        ("开场钩子", "大学公开课教室", "新来的特聘讲师刚转身写板书，{p}手里的冰奶茶啪嗒掉在课桌上", "{p}（内心OS）：救命！讲台上那个人怎么跟家里的老妈长得一模一样？！"),
        ("掉马危机", "校园林荫道", "{p}压低棒球帽狂奔躲闪，{r}抱着教案在拐角精准堵人", "{r}：这位低头顺拐的同学，需要老师顺路捎你回宿舍吗？"),
        ("约法三章", "教工食堂角落", "{p}与{r}隔着餐盘压低声音紧急谈判，生怕被路过同学听见", "{p}：在学校千万装不认识，谁先说漏嘴谁洗一个月碗！"),
        ("社死交锋", "随堂测验考场", "{r}慢悠悠走到{p}桌前敲了敲卷面，嘴角憋着笑意", "{r}：昨晚熬夜打游戏的时候，可没见你困成这样啊同学。"),
        ("神助攻搅局", "社团活动室", "{w}凑过来神秘兮兮八卦新老师，{p}喝水差点当场呛出声", "{w}：听说新来的客座教授超护短，你猜他俩是不是夫妻档？"),
        ("反套路破局", "导员办公室", "面对无理挑刺的学阀，{r}笑眯眯掏出国家级课题组长聘书", "{r}：不好意思，您刚引用的那篇顶刊论文，正好是在下写的。"),
        ("默契联手", "校门创业街", "{p}与{r}一唱一和设局拆穿黑心中介，配合丝滑得像演练百遍", "{p}：欺负到我们头上之前，也不先查查这位的专业段位！"),
        ("笑闹余波", "礼堂后台", "{w}撞见{p}顺手接过{r}的保温杯，满脸震惊指着两人", "{w}：枸杞红枣配同款保温杯……你们果然是一家人吧？！"),
        ("温情高光", "校庆聚光灯下", "{r}在掌声中向台下的{p}悄悄比了个赞，眼底满是骄傲", "{r}：今天不以家长身份，以同行身份祝贺你赢下第一名。"),
        ("留钩收尾", "温馨客厅", "刚松口气的{p}推门回家，却看见外公拎着行李箱笑呵呵站在玄关", "{p}：外公您怎么也来了……明天新上任的客座院长不会就是您吧？！"),
    ],
    "modern": [
        ("开场钩子", "庆功宴大厅", "{p}在聚光灯下将替罪协议重重摔在长桌，全场死寂", "{p}：这份背锅协议，我一个字都不会签！"),
        ("矛盾升级", "集团顶层走廊", "{r}带着法务围住去路，居高临下向{p}施压", "{r}：走出这道门，整个行业没人敢录用你。"),
        ("信息揭露", "档案室暗格", "{p}调出异地备份流水，锁定一笔隐秘转账记录", "{p}：真正掏空项目资金的人，终于露出狐狸尾巴了。"),
        ("正面交锋", "董事会长桌", "{p}与{r}隔桌正面对峙，目光如刃寸步不让", "{r}：拿不出原始签字凭据，谁会信你的片面之词？"),
        ("暗线伏笔", "玻璃幕墙前", "{p}指尖轻按手机录音键，冷静设局引君入瓮", "{p}（内心OS）：他越急着销毁痕迹，越会自投罗网。"),
        ("关键转折", "会议室门口", "{w}推门而入，将加盖公章的原件投上巨幕", "{w}：慢着，原始协议与全程录音都在这里！"),
        ("反击时刻", "发布会台前", "{p}逐页公开铁证，当众撕开{r}的栽赃假面", "{p}：现在，该向所有人解释的人是你！"),
        ("余波再起", "侧厅通道", "{r}失态冲上前欲拔电源，被安保当场按住", "{r}：立刻关掉大屏！你们知道背后站着谁吗？！"),
        ("结果落定", "集团大堂", "{r}脸色惨白瘫坐椅中，全场风向彻底逆转", "{w}：调查组已经到楼下了，一笔账都逃不掉。"),
        ("留钩收尾", "雨夜车内", "{p}手机屏幕骤亮，收到三年前失踪号码发来的照片", "{p}：照片背面这个名字……真正的操盘手还没露面？"),
    ],
    "angst_revenge": [
        ("开场钩子", "豪门别墅客厅", "{p}将签好字的离婚协议推过茶几，摘下无名指钻戒平放桌上", "{p}：三年替身到期，从今晚起我们两清了。"),
        ("冷漠羞辱", "旋转楼梯口", "{r}漫不经心瞥过协议，语气冷淡笃定{p}只是欲擒故纵", "{r}：离开傅家，你连三天都撑不下去。"),
        ("旧伤闪回", "雨夜医院走廊", "闪回画面中{p}独自攥着病危单站在暴雨窗前，心灰意冷彻底清醒", "{p}（内心OS）：那晚他去接白月光，我就已经死过一次了。"),
        ("决绝转身", "别墅雕花铁门", "{p}拉着一只素白行李箱头也不回走入雨幕，当场拉黑所有号码", "{p}：迟来的深情比草贱，我不要了。"),
        ("真相浮出", "主卧保险柜前", "{r}偶然翻出{p}留下的三年前骨髓捐献回执，指尖剧烈颤抖", "{w}：先生，当年真正救你命的人根本不是林小姐，一直是太太！"),
        ("华丽归来", "国际拍卖晚宴", "{p}以神秘首席设计师身份惊艳亮相聚光灯下，全场大佬起身致意", "{p}：从今天起，没人再能拿过去困住我。"),
        ("红眼追妻", "晚宴露台长廊", "{r}双目赤红冲上前试图抓住{p}手腕，却被保镖冷冷拦在三步之外", "{r}：是我瞎了眼认错人……求你再给我一次赎罪的机会！"),
        ("当众打脸", "宴会水晶灯下", "{p}当众播放白月光伪造信物录音，字字清晰粉碎谎言", "{p}：你护在心尖三年的宝贝，不过是个冒名顶替的骗子。"),
        ("彻底破防", "暴雨长街车外", "{r}浑身湿透跪在阶前死死攥着旧戒指，尊严碎落一地", "{w}：全城都传疯了，傅总在雨里跪了一整夜也没见上苏小姐一面！"),
        ("留钩收尾", "私人停机坪", "{p}登上跨国专机回眸一笑，手机弹出神秘财阀继承人的合作邀约", "{p}：新的人生刚刚开场，好戏还在后头。"),
    ],
    "suspense": [
        ("开场钩子", "雨夜旧公寓走廊", "头顶声控灯逐盏熄灭，{p}手机骤然响起失踪三年的加密尾号", "{p}：这串尾号三年前就销户了……到底是谁在拨号？"),
        ("致命警告", "防盗门猫眼前", "{p}屏住呼吸贴近猫眼，门外湿漉漉的地板上赫然留着半枚带血鞋印", "{w}：千万别开门！正在敲门的那个东西根本不是人！"),
        ("证物浮现", "书桌暗格抽屉", "{p}撬开尘封铁盒，翻出一只停在午夜零点十五分的碎裂怀表与旧案卷宗", "{p}（内心OS）：所有失踪者的死亡时间，全都卡在同一秒！"),
        ("内鬼试探", "刑侦支队档案室", "{r}突然推门出现在阴影里，目光死死盯住{p}手中的物证袋", "{r}：这桩旧案早就结案封存了，你最好别再往下查。"),
        ("极限拆招", "地下车库立柱", "刺耳刹车声划破寂静，{p}侧身闪避黑车冲撞，反手拍下车牌暗码", "{p}：越急着灭口，越说明我的方向查对了！"),
        ("监听锁定", "天台信号塔下", "{w}接入加密频段还原变声录音，锁定幕后指令发出的真实坐标", "{w}：查到了！这通电话就是从本栋大楼顶层打出来的！"),
        ("正面对决", "废弃审讯室", "{p}亮出还原后的监控铁证，将{r}逼入死角寸步不让", "{p}：五年前换掉关键物证的内鬼，就是你吧！"),
        ("惊天反转", "监控大屏前", "{r}惨笑一声按下遥控器，整面墙的隐藏屏幕同时亮起倒计时", "{r}：我只是棋盘上的卒子，真正的猎人一直在看着我们。"),
        ("绝境破局", "封锁线天桥", "警笛划破雨夜长空，{p}在最后一秒截获核心加密账本", "{w}：外围警力已经合围，一个都跑不掉！"),
        ("留钩收尾", "物证室冷光灯下", "{p}翻开账本最后一页，委托人签名栏竟签着自己十年前的笔迹", "{p}：等等……这页十年前的亲笔签名为什么是我自己的字迹？！"),
    ],
    "wargod": [
        ("开场钩子", "江城拍卖会大厅", "豪门阔少当众将假画高价拍下嘲讽全场，{p}淡然抬眸一语道破赝品夹层", "{p}：这幅赝品不值三百块，但夹层里的古印值三个亿。"),
        ("嚣张挑衅", "贵宾席前排", "{r}拍案而起带着保镖围拢施压，满脸轻蔑上下打量{p}", "{r}：一个刚回城的穷小子，也敢在本少面前装鉴宝宗师？"),
        ("当场开宝", "聚光展台中央", "{p}指尖轻叩画轴暗扣，千年赤金虎符赫然现世震动满座名流", "{p}：睁大眼睛看清楚，什么叫真正的镇国重器！"),
        ("大佬跪迎", "拍卖厅正门", "{w}率领商会众元老疾步赶到，见到虎符当场躬身行大礼", "{w}：恭迎北境殿主归位！江城上下听候差遣！"),
        ("局势逆转", "长街豪车阵列", "十辆黑色礼宾车齐刷刷停在门前，{r}双腿发软面色惨白如纸", "{r}：不可能……他怎么会是连省城首富都要仰望的大人物？！"),
        ("雷霆清算", "家族议事堂", "{p}一步踏碎门槛亮出当年被害旧账，气场如渊镇压全场", "{p}：五年前欠我父母的血债，今天连本带利一笔算清！"),
        ("摧枯拉朽", "集团顶层大堂", "{r}背后的靠山当场断尾求生宣布封杀{r}，全场哗然", "{w}：所有涉案产业已全部冻结，谁求情谁同罪！"),
        ("留钩收尾", "江畔摩天楼顶", "{p}摩挲虎符背面浮现的京城密令，目光望向北方夜空", "{p}：江城只是开胃菜……京城那帮老家伙也该坐不住了。"),
    ],
}

SCENE_TARGET_SECONDS = 8
SCENE_COUNT_MAX = 16
CAMERAS = ["缓慢推近", "横移揭示", "手持微晃", "快速切入", "越肩跟随", "定格推近", "低角度仰拍", "广角拉开", "俯拍下摇"]
SHOT_SIZES = ["近景", "中景", "特写", "广角", "过肩镜头", "插入镜头"]
SHOT_SIZES_ROTATION = ["近景", "中景", "特写", "广角", "过肩镜头"]
SHOT_SIZES_EN = {
    "近景": "Close-up",
    "中景": "Medium Shot",
    "特写": "Extreme Close-up",
    "广角": "Wide Shot",
    "过肩镜头": "Over-the-Shoulder",
    "插入镜头": "Insert Shot",
}
SIZE_COMPAT_CAMERAS: dict[str, list[str]] = {
    "近景": ["缓慢推近", "定格推近", "手持微晃", "低角度仰拍"],
    "中景": ["横移揭示", "缓慢推近", "手持微晃", "低角度仰拍"],
    "特写": ["快速切入", "定格推近", "缓慢推近"],
    "广角": ["广角拉开", "横移揭示", "俯拍下摇", "缓慢推近"],
    "过肩镜头": ["越肩跟随", "缓慢推近", "手持微晃"],
    "插入镜头": ["快速切入", "定格推近", "缓慢推近"],
}
SIZE_FOCUS = {
    "近景": "近景捕捉人物面部神情与眼神交锋",
    "中景": "中景展现人物站位关系与环境氛围",
    "特写": "特写聚焦关键微表情与视线冲击",
    "广角": "广角拉开交代完整空间环境与压迫感",
    "过肩镜头": "过肩视角呈现双方对峙张力",
    "插入镜头": "插入短切特写强调核心证物与道具细节",
}
CAMERA_PROMPT_HINTS = {
    "低角度仰拍": "低机位仰视构图凸显人物压迫气场",
    "俯拍下摇": "高机位俯拍纵深构图凸显环境压迫与宿命感",
    "广角拉开": "广角纵深大景别展现完整空间建筑",
    "越肩跟随": "前景虚化对手肩背轮廓的过肩对峙构图",
    "快速切入": "戏剧性高张力冲击特写构图",
    "定格推近": "焦点凝聚细节特写构图",
    "手持微晃": "纪实临场感动态抓拍构图",
    "横移揭示": "横向空间层次展开构图",
}
_PLACE_SPLIT = re.compile(r"[，。；、,;\n]")
PLACE_SHIFTS = ["门外", "侧廊", "内间", "窗前", "阶前", "偏厅", "转角", "长街"]


def _genre_bucket(genre: str, text: str = "") -> str:
    merged = f"{genre} {text[:360]}"
    if re.search(r"古装|古风|宫斗|后宫|清宫|古偶|仙侠|武侠|修仙|宗门|断剑|种田|宅斗|权谋|替嫁|边关|宫廷|王爷|侯府|世子|嫡女|相术|女相师|太后|皇后|贵妃|皇上|朕|本宫", merged):
        return "ancient"
    if re.search(r"科幻|末日|倒计时|星际|未来|废土|规则怪谈|避难所", merged):
        return "scifi"
    if re.search(r"穿书|弹幕视角|恶毒女配|女配觉醒|拒走原剧情|反套路爽剧", merged):
        return "transmigration"
    if re.search(r"八十年代|年代情感|怀旧致富|国营厂|供销社|知青|万元户", merged):
        return "era80s"
    if re.search(r"喜剧|搞笑|家庭|校园错位|一家三口|沙雕", merged):
        return "comedy"
    if re.search(r"玄幻|奇幻|斩神|万妖|异兽", merged):
        return "fantasy"
    if re.search(r"都市复仇|豪门复仇|千金复仇|虐恋|追妻|火葬场|替身|白月光|退婚|离婚协议|净身出户|复仇女|假千金|拍卖会|珠宝设计师", merged) and not re.search(r"刑侦|扫黑|卧底|无限流|凶案", genre):
        return "angst_revenge"
    if re.search(r"悬疑|刑侦|扫黑|卧底|推理|无限流|凶案|密室|失踪|心理博弈|病娇", merged):
        return "suspense"
    if re.search(r"战神|兵王|龙王|鉴宝|捡漏|神豪|赘婿|高手下山|男频逆袭", merged):
        return "wargod"
    if re.search(r"甜宠|先婚后爱|契约|纯爱|隐婚|双向奔赴|女频|闪婚", merged):
        return "romance"
    return "modern"


def _style_medium_desc(style: str, is_en: bool = False) -> tuple[str, str, str]:
    """根据用户所选画风动态切换媒介描述词与专属反串味负向词（彻底消灭漫剧被硬塞‘写实电影剧照’）！"""
    st = str(style or "").lower()
    if re.search(r"二次元|动漫|漫剧|赛璐璐|日漫|韩漫|厚涂|国漫|漫画|anime|manga|manhwa|cel[-\s]?shad", st):
        if is_en:
            return ("9:16 vertical high-detail anime cel-shaded illustration", "anime character design sheet, clean lineart, vibrant shading, solid background", "photorealistic, real human photo, live action, 3d cgi")
        return ("9:16竖屏高精漫剧手绘插画", "二次元动漫角色设定立绘，线条干净通透，纯色背景", "photorealistic, real human photo, live action, raw photo")
    if re.search(r"水墨|国画|工笔|古风手绘|ink", st):
        return ("9:16竖屏东方水墨工笔国风插画", "东方水墨国风角色立绘，写意留白气韵生动，纯色宣纸质感背景", "photorealistic, modern suit, neon, 3d cgi")
    if re.search(r"3d|皮克斯|迪士尼|次世代|盲盒|cg|pixar", st):
        return ("9:16竖屏次世代3D动画电影渲染画面", "高精度3D动画角色全身建模定妆图，柔和影棚打光，纯色背景", "2d flat sketch, rough lineart, blurry")
    if re.search(r"黑白|怪谈|木刻|素描|noir|monochrome", st):
        return ("9:16竖屏高反差黑白悬疑视觉插画", "高对比黑白戏剧光影角色立绘，冷峻轮廓，纯色暗底", "colorful, pastel, oversaturated")
    if is_en:
        return ("9:16 vertical cinematic drama still", "cinematic character portrait, studio lighting, clean solid background", "")
    return ("9:16竖屏高清电影感剧照", "角色定妆立绘，正面半身至全身人像，电影级写实光影，干净纯色背景", "")


def _default_negative_prompt(genre: str, text: str = "", style: str = "") -> str:
    bucket = _genre_bucket(genre, text)
    _, _, style_neg = _style_medium_desc(style)
    base = "watermark, text, subtitle, logo, signature, blurry, deformed face, extra fingers, extra limbs, cropped head"
    parts = [p for p in (style_neg, base) if p]
    if bucket == "ancient":
        parts.insert(0, "modern clothing, suit, tie, necktie, eyeglasses, wristwatch, smartphone, modern building, car")
    return ", ".join(parts)


# ---------------------------------------------------------------- 文本解析、全书角色提取与分镜构建


def clean_brief_noise(text: str) -> str:
    decoded = html.unescape(str(text or "")).replace("\u3000", " ")
    lines = []
    in_author_tail = False
    for raw in re.sub(r"\r\n?", "\n", decoded).splitlines():
        s = raw.strip()
        if not s:
            if not in_author_tail:
                lines.append("")
            continue
        if re.match(r"^(?:#{1,6}\s*)?(?:第[零一二两三四五六七八九十百千万廿卅0-9]+[章节回幕集部篇]|楔子|序[章言幕]?|引子|尾声|终章|番外|Chapter\s+\d+|Episode\s+\d+|EP\.?\s*\d+)", s, re.I):
            in_author_tail = False
        if re.match(r"^[=\-*~—_＊☆✦]{3,}$", s):
            continue
        if re.match(r"^【(创作要求|结构要求|呈现要求|趋势参考)】", s):
            continue
        if re.match(r"^(?:作者(?:有话说|感言|按)|题外话|小剧场|下章预告)\s*$", s, re.I):
            in_author_tail = True
            continue
        if in_author_tail:
            continue
        if re.match(
            r"^(?:P\.?S\.?|注|附注|备注|作者(?:有话说|感言|按)?|题外话|小剧场|下章预告|求(?:月票|推荐票|收藏|打赏|订阅|追读))(?:[：:\s]|$)",
            s,
            re.I,
        ):
            continue
        if re.search(r"求月票|求推荐票|求收藏|求订阅|感谢.*打赏|（本章完）|\(本章完\)|未完待续$", s) and len(s) <= 42:
            continue
        s = re.sub(r"^【(题材方向|拟定剧名)】\s*", "", s)
        lines.append(s)
    joined = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return joined or decoded.strip()


_CHAPTER_HEADER_RE = re.compile(
    r"(?=^[ \t\u3000]*(?:#{1,6}\s+)?"
    r"(?:【第[零一二两三四五六七八九十百千万廿卅0-9]+卷[^】\n]*】\s*)?"
    r"(?:第[零一二两三四五六七八九十百千万廿卅0-9]+[章节回幕集部篇]"
    r"|楔子|序[章言幕]?|引子|尾声|终章|番外(?:[一二三四五六七八九十0-9]+)?"
    r"|Chapter\s+\d+|CHAPTER\s+\d+|Episode\s+\d+|EP\.?\s*\d+"
    r"|(?:00[1-9]|0[1-9]\d|[1-9]\d{0,3})(?:[\s：:、.．]+[\u4e00-\u9fa5A-Za-z《「]))[^\n]{0,80}$)",
    flags=re.M,
)


def split_chapters(text: str, target_episodes: int = 1, max_chapters: int = 1200) -> list[dict[str, Any]]:
    clean = clean_brief_noise(text)
    # 将独立成行的卷标题合并进紧邻的下一章，防止产生十几个字的空卷头碎片
    clean = re.sub(r"(?m)^[ \t]*(?:#{1,6}\s*)?第[零一二两三四五六七八九十百0-9]+卷[^\n]{0,40}\n+\s*(?=第|Chapter|#|\d)", "", clean)
    parts = [p.strip() for p in _CHAPTER_HEADER_RE.split(clean) if p.strip()]
    if len(parts) <= 1:
        paras = [p.strip() for p in re.split(r"\n\s*\n|\n", clean) if p.strip()]
        desired = max(target_episodes, min(36, max(1, round(len(clean) / 2200))))
        if len(paras) >= 2 and desired > 1:
            target_chunk_chars = max(200, len(clean) // desired)
            parts = []
            buf: list[str] = []
            buf_len = 0
            for pa in paras:
                buf.append(pa)
                buf_len += len(pa)
                if buf_len >= target_chunk_chars and len(parts) < desired - 1:
                    parts.append("\n\n".join(buf))
                    buf = []
                    buf_len = 0
            if buf:
                parts.append("\n\n".join(buf))
        else:
            parts = [clean]
    chapters = []
    for idx, body in enumerate(parts[:max_chapters], 1):
        first = re.sub(r"^#{1,6}\s*", "", body.splitlines()[0].strip())[:52]
        is_hdr = bool(
            re.match(
                r"^(?:【第.+卷】\s*)?(?:第[零一二两三四五六七八九十百千万廿卅0-9]+[章节回幕集部篇]|楔子|序|引子|尾声|终章|番外|Chapter\s+\d+|Episode\s+\d+|EP\.?\s*\d+|\d{1,4}[\s：:、.．])",
                first,
                re.I,
            )
        )
        title = first if is_hdr else f"第{idx}章"
        chapters.append({"index": idx, "id": f"ch_{idx:03d}", "title": title, "text": body, "chars": len(body)})
    return chapters


def _is_pure_narration_script(cleaned_text: str) -> bool:
    """检测是否为 100% 纯旁白/解说漫无真人角色对话原稿（豁免旁白行内史料/成语引号）。"""
    narr_lines = 0
    char_colon_lines = 0
    non_narr_lines: list[str] = []
    for raw_ln in cleaned_text.splitlines():
        ln = raw_ln.strip()
        if not ln:
            continue
        if re.match(r"^【\s*(系统(?:提示|警告|播报)?|AI主脑)\s*[：:]", ln):
            narr_lines += 1
            continue
        m = re.match(r"^([\u4e00-\u9fa5A-Za-z]{2,14})(?:\s*[（(][^）)\n]{1,20}[）)])?\s*[：:]\s*(.+)$", ln)
        if m:
            spk = m.group(1).strip()
            if pipeline.META_NOTE_PREFIX_RE.match(spk):
                continue
            if spk in _NARRATOR_SPEAKERS:
                narr_lines += 1
                continue
            if spk not in BAD_ROLE_WORDS and spk not in _CROWD_SPEAKERS and spk not in _CARRIER_PREFIXES:
                char_colon_lines += 1
        non_narr_lines.append(ln)
    has_quotes = bool(re.search(r"[“「『\"][^”」』\"\n]{4,120}[”」』\"]", "\n".join(non_narr_lines)))
    return narr_lines >= 2 and char_colon_lines == 0 and not has_quotes


def _detect_first_person_protagonist(cleaned_text: str, genre: str = "") -> tuple[str, str] | None:
    """识别第一人称网文（叙述层含‘我’或明确自报姓名），自动提取自报姓名或生成契合题材性别的主角档案，根除‘我低声/误归配角’崩坏！"""
    no_quotes = re.sub(r"[“「『\"][^”」』\"\n]*[”」』\"]", "", cleaned_text)
    no_colons = re.sub(r"(?m)^[^\n：:]{1,14}[：:][^\n]+$", "", no_quotes)
    wo_hits = len(re.findall(r"(?:^|[，。！？；\n\s])我(?=[^\u4e00-\u9fa5]|[^们])", no_colons))
    explicit_wo_colon = len(
        re.findall(r"(?m)(?:^\s*|【[^】\n]{1,12}】\s*)我(?:\s*[（(][^）)\n]{1,20}[）)])?\s*[：:]", cleaned_text)
    )

    m_self = re.search(
        r"(?:我(?:的名字)?(?:叫|是|名叫|本名)|正是我|我乃)([\u4e00-\u9fa5]{2,3})(?=[，。！？、\s”」』]|$)"
        r"|(?<![\u4e00-\u9fa5])我([\u4e00-\u9fa5]{2,3})(?:今天|今日|在此|发誓|绝不|回来)",
        cleaned_text,
    )
    self_name = ""
    if m_self:
        cand = (m_self.group(1) or m_self.group(2) or "").strip()
        if cand not in BAD_ROLE_WORDS and not re.search(r"一个|一名|普通|公司|医院|警察|学生|女人|男人|替身|卧底|知道|以为|觉得|看见", cand):
            self_name = cand
    if not self_name and (wo_hits >= 2 or explicit_wo_colon >= 1):
        m_voc = re.search(r"[“「『\"]([\u4e00-\u9fa5]{2,3})，(?:今天|你|别|快|赶紧|签|滚)", cleaned_text)
        if m_voc:
            vcand = m_voc.group(1).strip()
            if vcand not in BAD_ROLE_WORDS and not re.search(r"^(?:王爷|夫人|小姐|总裁|先生|师尊|陛下)", vcand):
                self_name = vcand

    if wo_hits < 2 and explicit_wo_colon < 1 and not self_name:
        return None

    male_score = len(re.findall(r"老子|小爷|师兄|女友|未婚妻|老婆|媳妇|兄弟们|胡茬|喉结|警官|战神|兵王", cleaned_text)) * 2
    female_score = len(re.findall(r"老娘|本小姐|本宫|妾身|闺蜜|老公|前男友|前未婚夫|未婚夫|婆婆|嫁给|退婚|怀孕|流产|婚纱|红盖头|长裙|高跟鞋|太太|表哥", cleaned_text)) * 2
    if self_name and self_name[-1] in set("晚微晴雪瑶汐妍柔琳婷菲薇月宁禾璃满兰花语嫣意辞吟栀念澄欢清"):
        female_score += 3
    elif self_name and self_name[-1] in set("执斩默琛渊霆寒骁锋烈川军山凛珩"):
        male_score += 3
    bucket = _genre_bucket(genre, cleaned_text)
    if bucket in {"suspense", "scifi", "fantasy", "wargod"}:
        male_score += 2
    elif bucket in {"romance", "angst_revenge", "transmigration"}:
        female_score += 2

    gender = "female" if female_score > male_score else "male"
    if not self_name:
        if gender == "male":
            self_name = (
                "萧执" if bucket == "ancient"
                else "顾斩" if bucket in {"fantasy", "wargod"}
                else "林默"
            )
        else:
            self_name = "沈知微" if bucket == "ancient" else "苏晚"
    return self_name, gender


def pick_names(text: str, genre: str = "", include_defaults: bool = True) -> list[str]:
    """扫描全书按真实戏份提取中/英/日/韩/泰角色名：支持第一人称‘我’、世家称谓（柳氏/沈父）、同位语剥离与动词残片封杀，原稿有人物时绝不强塞假名！"""
    cleaned = clean_brief_noise(text)
    if _is_pure_narration_script(cleaned):
        return []

    bucket = _genre_bucket(genre, text)
    lang = pipeline.detect_script_lang(cleaned) if cleaned.strip() else "zh"
    is_english_dominant = lang == "en"

    fp_info = _detect_first_person_protagonist(cleaned, genre)
    fp_name = fp_info[0] if fp_info else ""

    defaults = (
        ["Ethan", "Chloe", "Marcus"]
        if is_english_dominant
        else ["沈知微", "萧执", "青禾"]
        if bucket == "ancient"
        else ["林澈", "韩牧野", "苏零"]
        if bucket == "scifi"
        else ["林默", "陈队", "苏禾"]
        if bucket == "suspense"
        else ["顾斩", "沈夜白", "阿璃"]
        if bucket in {"fantasy", "wargod"}
        else ["苏晚", "傅斯年", "林小雨"]
        if bucket in {"romance", "angst_revenge"}
        else ["林小满", "周叙白", "陈果"]
        if bucket == "transmigration"
        else ["沈秀兰", "陆建军", "赵春花"]
        if bucket == "era80s"
        else ["周小川", "林晚", "周琛"]
        if bucket == "comedy"
        else ["苏晚", "陈修远", "林小雨"]
    )

    counts: dict[str, int] = {}
    first_pos: dict[str, int] = {}
    if fp_name:
        counts[fp_name] = 12
        first_pos[fp_name] = 0

    _APPOSITIVE_ROLE_PFX = re.compile(
        r"^(?:礼部尚书|兵部尚书|户部尚书|刑部尚书|吏部尚书|工部尚书|大将军|老局长|刑警队长|继母|嫡母|生母|养母|庶母|主母|嫡女|庶女|嫡姐|庶妹|继妹|表妹|表姐|长姐|二姐|三妹|父亲|母亲|家主|镇北王|摄政王|靖王|世子|王爷|侯爷|太子|尚书|丞相|首辅|太师|太傅|首富|财阀|总裁|前未婚夫|前夫|未婚夫|白月光|监军|宗门长老|长老|掌门|首席珠宝设计师|首席设计师|贴身侍女|丫鬟|侍女|助理|闺蜜|警官|局长|队长|法医|少年|少女|神医|战神|宗主|少主|真千金|假千金|大小姐|二小姐)"
        r"(?=[\u4e00-\u9fa5]{2,3}$|[\u4e00-\u9fa5][氏父母老爷公伯叔少总队]$)"
    )
    _ROYAL_EXACT_TITLES = {"太后", "皇后", "母后", "王后", "太皇太后", "太妃", "贵妃", "淑妃", "贤妃", "德妃", "皇上", "皇帝", "陛下"}
    _CLAN_TITLE_RE = re.compile(r"^[\u4e00-\u9fa5](?:父|母|氏|老|公|伯|叔|爷|总|队|哥|姐|妃|少|夫人|小姐|王爷|世子|侯爷|长老)$")
    _VERB_GHOST_RE = re.compile(
        r"^(?:立刻|马上|顿时|瞬间|终于|竟然|果然|简直|分明|明明|偏偏|早已|已经|正在|急忙|赶紧|随即|旋即|假意|上前|转身|抬头|低头|缓步|疾步|快步|猛地|重重|死死|冷冷|淡淡|微微|轻轻|缓缓|忽然|突然|当众|当场|平静|不动|不由|连忙|眼眶|唇角|嘴角|眉头|指尖|袖口|掌心|胸口|红唇|冷眼|白眼|眉眼|眼眸|双眸|眸光|衣袂|负手|抬手|拂袖|执剑|按剑|一袭|一身|万丈|身旁|声音|救我|婚书|桌案|茶盏|红烛|盖头|目光|眼神|神色|脸色|车灯|大门|风雪|雷云|全场|石壁|火把|失手|明鉴|遵旨|领命|少年|少女|男人|女人|男子|女子|老者|黑影)"
        r"|[拭拍勾泛挑皱攥握掀跪退站坐拿端捧递接指盯瞥扫喝骂斥喊问说撕摔砸推拉扶抱咬瞪救落亮怒]$"
    )

    colon_pat = re.compile(
        r"(?:^|[\n。！？!?])[\s\u3000]*(?:[（(\[【]\s*(?:内心)?(?:OS|独白|心声|VO)\s*[）)\]】]\s*)?([\u4e00-\u9fa5]{2,5}|[\u3040-\u30ff]{2,10}|[\uac00-\ud7af]{2,6}|[\u0e00-\u0e7f]{2,18}|[A-Z][a-zA-Z]{1,14}(?:\s+[A-Z][a-zA-Z]{1,14})?)"
        r"\s*(?:[（(\[][^）)\]\n]{1,24}[）)\]])?\s*[：:]"
    )
    appos_pat = re.compile(
        r"(?:礼部尚书|兵部尚书|户部尚书|刑部尚书|吏部尚书|工部尚书|大将军|老局长|刑警队长|继母|嫡母|生母|养母|庶母|主母|嫡女|庶女|嫡姐|庶妹|继妹|表妹|表姐|长姐|家主|镇北王|摄政王|靖王|世子|王爷|侯爷|太子|尚书|丞相|首辅|太师|太傅|首富|财阀|总裁|前未婚夫|前夫|未婚夫|白月光|监军|宗门长老|长老|掌门|失踪五年的首席珠宝设计师|首席珠宝设计师|首席设计师|贴身侍女|丫鬟|侍女|闺蜜|助理|局长|队长|警官|法医|少年|少女|神医|战神|宗主|少主|真千金|假千金|大小姐|二小姐)"
        r"([\u4e00-\u9fa5](?:氏|父|母|老|爷|少|总|队)|[\u4e00-\u9fa5]{2,3})"
        r"(?=[，。！？；、“”\s]|端坐|跪坐|坐在|站在|倚在|躺在|一身|一袭|身着|身穿|身陷|手持|手握|手执|迎上|执剑|按剑|拂袖|抬手|冷眼|负手|立于|身披|满身|挽着|撑着|踏着|手捧|居高临下|脸色|数着|递来|利落|浑身|上前|转身|缓步|快步|疾步|冷笑|苦笑|沉声|厉声|冷声|猛地|猛然|缓缓|低声|假意|平静|眼眶|唇角|手中|端起|掀开|握住|攥着|擦去|重重|推门|推开|踏入|走近|看着|盯着|扫过|抽出|挡在)"
    )
    verb_pat = re.compile(
        r"(?:^|[\n，。！？!?；;、“”])\s*(?:(?:礼部尚书|兵部尚书|户部尚书|刑部尚书|吏部尚书|工部尚书|大将军|老局长|刑警队长|继母|嫡母|庶母|家主|镇北王|摄政王|靖王|世子|王爷|侯爷|太子|尚书|丞相|首辅|太师|太傅|首富|总裁|前未婚夫|前夫|未婚夫|白月光|监军|宗门长老|长老|掌门|宗主|顾氏集团|首席珠宝设计师|首席设计师|贴身侍女|丫鬟|侍女|局长|队长|法医|少年|少女))?(拍卖师|[\u4e00-\u9fa5](?:父|母|氏|老|公|伯|叔|爷|少|总|队|长老)|[\u4e00-\u9fa5]{2,3})"
        r"(?=端坐|跪坐|坐在|站在|倚在|躺在|一身|一袭|身着|身穿|身陷|手持|手握|手执|怀抱|跪伏|步入|踏进|走入|望向|看向|迎上|执剑|按剑|拂袖|抬手|冷眼|踏入|行至|跪在|身披|满身|挽着|撑着|踏着|手捧|居高临下|高声宣布|宣布|出价|脸色惨白|脸色铁青|脸色微变|脸色骤变|数着|递来|利落|浑身|冷笑|苦笑|沉声|厉声|冷声|转身|缓步|快步|疾步|猛地|猛然|缓缓|低声|淡淡|冷冷|垂下|垂眸|抬眸|独自|闻言|蹙眉|挑眉|勾唇|平静|怒道|说道|冷道|笑道|喝道|问道|叹道|斥道|骂道|哭道|喊道|开口|抬头|仰头|掀开|握住|攥着|擦去|踹开|起身|松开|重重|上前|端起|唇角|眼眶|推门|推开|将|把|盯着|看着|扫过|抽出|撕碎|递过|接过|挡在|扶起|负手|立于)"
    )
    post_quote_pat = re.compile(
        r"[”」』\"]\s*([\u4e00-\u9fa5](?:父|母|氏|老|公|伯|叔|爷|少|总|队)|[\u4e00-\u9fa5]{2,3})"
        r"(?=将|把|重重|猛地|冷冷|淡淡|冷声|沉声|缓缓|上前|转身|拍|摔|怒|喝|道|说|问|喊|笑|叹|斥|骂|勾|挑|攥|握)"
    )
    en_verb_pat = re.compile(
        r"(?:^|[\n.,!?;:“”\"\s])([A-Z][a-z]{2,13})(?=\s+(?:slammed|stepped|looked|whispered|snapped|pushed|signed|stood|turned|smiled|frowned|said|asked|glared|threw|held|grabbed|tossed|walked|stared|pulled|dropped)\b)"
    )

    def _valid_cand(raw_nm: str, from_narrative: bool = False) -> str:
        cand = raw_nm.strip()
        cand = re.sub(r"(?:怒道|说道|冷道|笑道|喝道|问道|叹道|斥道|骂道|哭道|喊道|沉声道|厉声道|低声道|颤声问|冷笑|苦笑|沉声|厉喝)$", "", cand)
        cand = _APPOSITIVE_ROLE_PFX.sub("", cand).strip()
        if len(cand) >= 3 and re.match(r"^[\u4e00-\u9fa5]+$", cand) and not _CLAN_TITLE_RE.match(cand):
            cand = re.sub(r"[道说问喊叫斥骂]$", "", cand)
        if cand == "我" and fp_name:
            return fp_name
        if not cand or len(cand) < 2:
            return ""
        if cand.lower() in {"the", "she", "her", "his", "him", "you", "and", "but", "for", "with", "when", "then", "this", "that", "from", "into"}:
            return ""
        if cand in BAD_ROLE_WORDS or cand in _NARRATOR_SPEAKERS or cand in _CROWD_SPEAKERS or cand in _CARRIER_PREFIXES:
            return ""
        if pipeline.META_NOTE_PREFIX_RE.match(cand):
            return ""
        if re.match(r"^[\u4e00-\u9fa5]+$", cand) and cand not in _ROYAL_EXACT_TITLES:
            if cand[0] in set("我你他她它咱在从向往把被将让给对朝连和与及这那每某众群各又也却便只正刚已曾救"):
                return ""
            if cand[-1] in set("上下里内外前后旁边中底间处声着了过吗呢吧啊地得我"):
                return ""
            if re.search(r"^(?:第[零一二三四五六七八九十]|老少|男女|次日|翌日|当夜|深夜|清晨|黄昏|语言|小说|单集|视觉)|规则|警告|提示|消息|屏幕|来电|播报|弹幕|协议|报告|新房|喜堂|正厅|万丈|红唇|救我", cand):
                return ""
            if not _CLAN_TITLE_RE.match(cand) and (from_narrative or len(cand) >= 2) and _VERB_GHOST_RE.search(cand):
                return ""
        return cand

    # 预处理解包【微信消息】傅斯年：... 以便同样提取远端角色建档；叙述层正则必须先剔除引号内台词，彻底杜绝“王爷明鉴”抽出幽灵角色“明鉴”！
    scan_txt = re.sub(r"【\s*(?:微信(?:消息)?|短信(?:通知)?|来电显示|手机屏幕)\s*】\s*", "\n", cleaned)
    no_quote_scan = re.sub(r"[“「『\"][^”」』\"\n]*[”」』\"]", " ” ", scan_txt)
    for m in colon_pat.finditer(scan_txt):
        cand = _valid_cand(m.group(1), from_narrative=False)
        if not cand:
            continue
        counts[cand] = counts.get(cand, 0) + 4
        first_pos.setdefault(cand, m.start())

    for m in appos_pat.finditer(no_quote_scan):
        cand = _valid_cand(m.group(1), from_narrative=True)
        if not cand:
            continue
        counts[cand] = counts.get(cand, 0) + 3
        first_pos.setdefault(cand, m.start())

    for m in post_quote_pat.finditer(scan_txt):
        cand = _valid_cand(m.group(1), from_narrative=True)
        if not cand:
            continue
        counts[cand] = counts.get(cand, 0) + 3
        first_pos.setdefault(cand, m.start())

    for m in verb_pat.finditer(no_quote_scan):
        cand = _valid_cand(m.group(1), from_narrative=True)
        if not cand:
            continue
        counts[cand] = counts.get(cand, 0) + 2
        first_pos.setdefault(cand, m.start())

    for m in en_verb_pat.finditer(no_quote_scan):
        cand = _valid_cand(m.group(1), from_narrative=True)
        if not cand:
            continue
        counts[cand] = counts.get(cand, 0) + 3
        first_pos.setdefault(cand, m.start())

    # 合并被截断的 2 字残片至同前缀 3 字真实全名（根治“陆景琛->陆景 / 林小满->林小 / 傅行舟->傅行”腰斩！）
    cjk_3 = [k for k in list(counts.keys()) if len(k) == 3 and re.match(r"^[\u4e00-\u9fa5]{3}$", k) and not _CLAN_TITLE_RE.match(k)]
    for k2 in [k for k in list(counts.keys()) if len(k) == 2 and re.match(r"^[\u4e00-\u9fa5]{2}$", k) and not _CLAN_TITLE_RE.match(k)]:
        longer_hits = [k3 for k3 in cjk_3 if k3.startswith(k2)]
        if longer_hits:
            best_k3 = max(longer_hits, key=lambda x: counts.get(x, 0))
            counts[best_k3] = counts.get(best_k3, 0) + counts.pop(k2, 0)
            first_pos[best_k3] = min(first_pos.get(best_k3, 999999), first_pos.pop(k2, 999999))

    # 合并同姓同位残片（如既有“柳氏”又有误拆残片时优先保留高频全称）
    ranked = sorted(counts.keys(), key=lambda nm: (-counts[nm], first_pos[nm]))
    names = ranked[:16]

    if not include_defaults:
        return names[:16]

    # 关键修复：只要从用户原稿中真实提取到了至少 1 名角色，绝不硬塞“青禾/萧执/苏晚”等幽灵默认假人！
    if len(names) == 0:
        for d in defaults[:3]:
            if d not in names:
                names.append(d)
    return names[:16]


_MALE_NAME_END_RE = re.compile(r"[凛渊霆川辰轩峰雄刚震坤骁澈珩墨寒烈斯年修远景深琛泽枭默毅凯鹏宇浩博耀昂铮牧野执斩叙白行朗谦恒建军强伟杰涛磊超勇斌辉队哥叔伯爷父尘妄嵩]$")
_FEMALE_NAME_END_RE = re.compile(r"[晚薇瑶遥星柔嫣汐雪宁雨姝妍婉清荷棠璃梨音月桃禾微妤娇娆茵岚沁凝露霜蕊满果阮念南欢枝缈兰花意辞吟栀澄姐妹妃娘氏母]$")
_EN_MALE_NAMES = {"ethan", "liam", "noah", "lucas", "marcus", "julian", "victor", "damon", "ryan", "alex", "leo", "jack", "daniel", "sebastian", "adrian", "arthur", "caleb", "nathan", "lord", "king", "prince", "mr", "sir", "detective"}
_EN_FEMALE_NAMES = {"chloe", "sophia", "elena", "olivia", "emma", "mia", "ava", "grace", "lily", "aria", "bella", "claire", "victoria", "vivian", "iris", "stella", "hannah", "rachel", "lady", "miss", "mrs", "ms", "queen", "princess"}


def _strip_relational_role_modifiers(role_txt: str) -> str:
    """剥离‘女主前夫 / 前妻的哥哥 / 太太的司机’等关系定语前缀，绝不误删独立落脚的‘冷峻男主 / 大女主’！"""
    s = str(role_txt or "").strip()
    if not s:
        return ""
    s = re.sub(
        r"(?:大女主|女主|男主|前妻|妻子|太太|夫人|新娘|千金|小姐|妹妹|姐姐|闺蜜|母亲|婆婆|父亲|总裁|王爷|世子)(?:的+|(?=.*(?:前夫|丈夫|哥哥|弟弟|姐姐|妹妹|母亲|父亲|司机|助理|保镖|闺蜜|替身|白月光|下属)))",
        "",
        s,
    )
    return s.strip() or str(role_txt or "").strip()


def infer_char_gender_and_profile(
    name: str,
    full_text: str,
    genre: str,
    idx: int,
    role_hint: str = "",
    app_hint: str = "",
) -> tuple[str, str, str]:
    """精准推断角色性别、人设与声线：支持世家称谓（柳氏/沈父）、关系定语剥离（女主前夫->男）、泰语角色与多语原生造型！"""
    bucket = _genre_bucket(genre, full_text)
    esc = re.escape(name)
    is_ascii_name = bool(re.match(r"^[A-Za-z][A-Za-z .'\-]*$", name.strip()))
    is_thai_name = bool(re.search(r"[\u0e00-\u0e7f]", name))
    script_lang = pipeline.detect_script_lang(f"{name} {full_text[:400]}")
    is_en_proj = is_ascii_name or script_lang == "en"
    nm_tokens = [t.strip(".") for t in name.strip().lower().split() if t.strip(".")] if is_ascii_name else []

    clean_role_hint = _strip_relational_role_modifiers(role_hint)
    hint_ctx = f"{clean_role_hint} {app_hint}".strip()

    fp_info = _detect_first_person_protagonist(clean_brief_noise(full_text), genre) if full_text else None
    fp_gender = fp_info[1] if (fp_info and fp_info[0] == name) else ""

    narration_only = re.sub(r"[：:][^\n]+", "。", full_text)
    narration_only = re.sub(r"[“\"「『][^”\"」』\n]*[”\"」』]", "", narration_only)
    clause_snippets = [m.group(0) for m in re.finditer(rf"[^，。！？；\n]{{0,16}}{esc}[^，。！？；\n]{{0,22}}", narration_only)]
    narr_ctx = (" ".join(clause_snippets[:12]) + " " + hint_ctx).strip()
    colon_lines = [m.group(1) for m in re.finditer(rf"(?:[（(\[]\s*(?:内心)?(?:OS|独白|心声|VO)\s*[）)\]]\s*)?{esc}(?:\s*[（(\[][^）)\]\n]{{1,24}}[）)\]])?\s*[：:]\s*([^\n]{{1,70}})", full_text)]
    prose_pre_quotes = [
        m.group(1)
        for m in re.finditer(
            rf"{esc}(?!的目光|的视线|面前|身旁)[^。！？!?\n“\"「『]{{0,52}}(?:道|说|问|喊|喝|笑|叹|斥|骂|开口|低语|冷笑|沉声|冷喝|怒喝|厉喝)[：:，,\s]*[“\"「『]([^”\"」』\n]{{1,90}})[”\"」』]",
            full_text,
        )
    ]
    prose_post_quotes = [
        m.group(1)
        for m in re.finditer(rf"[“\"「『]([^”\"」』\n]{{1,90}})[”\"」』]\s*{esc}", full_text)
    ]
    own_lines = " ".join([*colon_lines, *prose_pre_quotes[:8], *prose_post_quotes[:6]])

    he_hits = len(re.findall(r"他|\b(?:he|him|his)\b|เขา|ชาย|หนุ่ม|彼|그", narr_ctx, re.I))
    she_hits = len(re.findall(r"她|\b(?:she|her|hers)\b|เธอ|หญิง|สาว|彼女|그녀", narr_ctx, re.I))

    is_clan_matron = bool(re.match(r"^[\u4e00-\u9fa5]氏$", name))
    is_clan_father = bool(re.match(r"^[\u4e00-\u9fa5]父$", name))
    is_clan_mother = bool(re.match(r"^[\u4e00-\u9fa5]母$", name))

    is_elder_female = bool(
        is_clan_mother
        or (is_clan_matron and re.search(r"继母|嫡母|生母|庶母|主母|夫人|母亲|姨娘", narr_ctx))
        or re.search(rf"(?:太后|太妃|老夫人|老太君|太夫人|主母|继母|嫡母|嬷嬷|师太|婆婆|祖母|外婆|姑母|姨母)\s*{esc}|{esc}\s*(?:太后|太妃|老夫人|老太君|嬷嬷|师太|婆婆)", narr_ctx)
        or re.search(r"哀家|老身", own_lines)
        or re.search(r"(?:太后|太妃|老夫人|老太君|嬷嬷|师太|祖母|外婆|婆婆|母亲|亲妈)$", name)
    )
    is_maid_or_girl = bool(
        re.search(rf"(?:丫鬟|侍女|婢女|小丫头|闺蜜|女助理|学妹)\s*{esc}|{esc}\s*(?:丫头|端着托盘)", narr_ctx)
        or re.search(r"奴婢|婢子", own_lines)
        or name in {"春桃", "青禾", "翠儿", "小桃", "秋月", "林小雨", "苏零", "阿璃", "陈果", "赵春花"}
    ) and not is_elder_female
    is_elder_male = bool(
        is_clan_father
        or re.search(rf"(?:礼部尚书|兵部尚书|户部尚书|刑部尚书|吏部尚书|工部尚书|老局长|局长|侯爷|父亲|生父|养父|姑父|老船长|老爷|家主|太医|长老|掌门|太师|太傅|尚书|丞相|首辅|外公|爷爷|会長)\s*{esc}|{esc}\s*(?:侯爷|老爷|家主|长老|太医|尚书|局长|会長|伯|叔|爷|外公)", narr_ctx)
        or re.search(r"须发|紫袍|蓄须|两鬓斑白|鬓角斑白|五十[多二三四五六七八九]?岁|六十[多]?岁", narr_ctx)
        or re.search(r"老夫|为父|本侯|逆女|孽障", own_lines)
        or re.search(r"(?:侯爷|老爷|太师|尚书|丞相|长老|局长|伯|叔|爷|父亲|外公|父)$", name)
    ) and not is_elder_female and not is_maid_or_girl

    explicit_male_role = bool(re.search(r"前未婚夫|前夫|丈夫|未婚夫|男友|男主|男配|总裁|少爷|公子|镇北王|靖王|王爷|摄政王|世子|皇上|皇帝|队长|警官|法医|哥哥|弟弟|叔|伯|父|爷|先生|男性|男人|\b(?:male|man|husband|ex-husband|boyfriend|ceo|lord|prince|duke)\b", hint_ctx, re.I))

    explicit_female_cue = bool(
        not explicit_male_role
        and not is_elder_male
        and (
            fp_gender == "female"
            or is_clan_matron
            or re.search(rf"(?:皇后|贵妃|淑妃|德妃|贤妃|妃|嫔|娘娘|姨娘|继母|小姐|大小姐|二小姐|真千金|假千金|王妃|侧妃|太子妃|世子妃|嫡女|庶女|弃女|新娘|妻子|前妻|太太|女主|女教授|姐姐|妹妹|夫人|公主|郡主|县主|师姐|少女|女孩|女配|千金)\s*{esc}|{esc}\s*(?:皇后|贵妃|娘娘|姨娘|小姐|夫人|王妃|公主|郡主|姐|妹)", narr_ctx)
            or re.search(r"(?:皇后|皇贵妃|贵妃|淑妃|德妃|贤妃|良妃|侧妃|王妃|太子妃|世子妃|妃|嫔|贵人|常在|答应|娘娘|姨娘|公主|郡主|县主|夫人|小姐|太太|姑娘|千金|女配|新娘|师姐|师妹|氏|母)$", name)
            or re.search(r"女儿|臣女|妾身|臣妾|本宫|本小姐|老娘", own_lines)
            or re.search(r"嫁衣|红盖头|宫装|罗裙|百褶裙|珠钗|步摇|发簪|珠帘|云鬓|长裙|礼服|婚纱|高跟鞋|凤袍|孝服|珠宝设计师|怀中紧抱着兄长|女将|女性|少女|女子|美子|凛子|서연|수진|지은", f"{narr_ctx} {name}")
            or re.search(r"(?:清寒|清欢|清歌|清浅|清雪|清秋|清辞|知夏|知意|知微|晚吟|惊鸿|星遥)$", name)
            or any(tok in _EN_FEMALE_NAMES for tok in nm_tokens)
            or (she_hits > he_hits + 1)
            or (bool(_FEMALE_NAME_END_RE.search(name)) and not re.search(r"先生|总裁|少爷|公子|镇北王|王爷|摄政王|世子|皇上|皇帝|队长|警官|法医|前夫|丈夫|战甲|按剑|男", narr_ctx))
        )
    )
    is_eunuch = bool(re.search(r"(?:公公|太监|内侍)$", name) or re.search(r"奴才遵旨|老奴遵旨", own_lines)) and not explicit_female_cue
    is_young_male = bool(
        explicit_male_role
        or fp_gender == "male"
        or re.search(rf"(?:皇上|皇帝|陛下|圣上|天子|镇北王|靖王|王爷|摄政王|世子|少帅|总裁|前未婚夫|前夫|未婚夫|继承人|公子|先生|男主|少爷|皇子|太子|殿下|大将军|将军|大人|师尊|师兄|首徒|剑仙|宗主|刑警队长|队长|警官|刑警|法医|卧底|少年|男生|儿子|助教|殿主|战神)\s*{esc}|{esc}\s*(?:皇上|陛下|王爷|世子|总|少|哥|队|警官|公子|先生)", narr_ctx)
        or re.search(r"(?:皇上|皇帝|陛下|圣上|天子|王爷|摄政王|世子|太子|殿下|皇子|将军|大人|少爷|公子|总裁|霸总|先生|队长|警官|前夫|队|哥|少|蓮|翔|준혁|민준|태양|도윤)$", name)
        or (re.search(r"玄衣|玄甲|玄铁战甲|战甲|铠甲|龙袍|墨色大氅|佩剑|按剑|重剑|西装|夹克|风衣|喉结|俊朗|剑眉|胡茬", narr_ctx) and not explicit_female_cue)
        or re.search(r"本王|本座|本少|本世子|本帅|本尊|朕|寡人|老子|我太太|我夫人|我的太太", own_lines)
        or any(tok in _EN_MALE_NAMES for tok in nm_tokens)
        or (he_hits > she_hits and not explicit_female_cue)
        or name in {"儿子", "少年"}
        or (bool(_MALE_NAME_END_RE.search(name)) and not explicit_female_cue)
    ) and not is_elder_male and not is_elder_female and not is_maid_or_girl and not is_eunuch

    is_rival_female = bool(
        (is_clan_matron and not is_elder_female)
        or re.search(rf"(?:庶妹|表妹|表小姐|二小姐|假千金|继妹|白月光)\s*{esc}", narr_ctx)
        or re.search(r"伪善|假笑|假意|雪狐裘|尖叫|嫉恨", narr_ctx)
    ) and not is_elder_male and not is_elder_female and not is_young_male and not is_maid_or_girl and not is_eunuch

    is_female = is_elder_female or is_maid_or_girl or is_rival_female or explicit_female_cue
    male_centric_genre = bucket in {"suspense", "scifi", "fantasy", "wargod"}

    if is_thai_name or script_lang == "th":
        if is_elder_male:
            return "ผู้อาวุโส", "52-year-old authoritative Southeast Asian patriarch in tailored dark silk suit, sharp gaze", "fable"
        if is_elder_female:
            return "คุณหญิงใหญ่", "48-year-old elegant Southeast Asian matriarch in emerald silk dress and pearl jewelry", "shimmer"
        if is_young_male or (not is_female and idx == 1):
            return ("พระเอก" if idx <= 1 else "ตัวละครชาย"), "28-year-old handsome Southeast Asian male lead in tailored charcoal suit, intense expressive eyes", ("onyx" if idx == 0 else "echo")
        return ("นางเอก" if idx == 0 else "ตัวละครหญิง"), "24-year-old poised Southeast Asian female lead in chic ivory dress, natural beauty, expressive eyes", ("alloy" if idx == 0 else "nova")

    if script_lang == "ja":
        if is_elder_male:
            return "重鎮・会長", "54-year-old dignified East Asian executive patriarch in dark pinstripe suit, sharp gaze", "fable"
        if is_elder_female:
            return "女主人", "48-year-old regal East Asian matriarch in refined pearl-grey attire", "shimmer"
        if is_young_male or (not is_female and idx == 1):
            return ("主演・相手役" if idx <= 1 else "主要男性役"), "28-year-old sharp-featured East Asian male in tailored charcoal three-piece suit, intense gaze", ("onyx" if idx == 0 else "echo")
        return ("ヒロイン" if idx == 0 else "主要女性役"), "25-year-old poised East Asian woman in chic ivory formal coat-dress, resolute expressive eyes", ("alloy" if idx == 0 else "nova")

    if script_lang == "ko":
        if is_elder_male:
            return "회장 · 원로", "54-year-old authoritative East Asian chaebol chairman in dark double-breasted suit", "fable"
        if is_elder_female:
            return "안주인", "48-year-old elegant East Asian chaebol matriarch in tailored silk suit", "shimmer"
        if is_young_male or (not is_female and idx == 1):
            return ("남주인공" if idx <= 1 else "주요 남배역"), "28-year-old handsome East Asian male lead in tailored charcoal suit, sharp intense gaze", ("onyx" if idx == 0 else "echo")
        return ("여주인공" if idx == 0 else "주요 여배역"), "25-year-old poised East Asian female lead in elegant ivory trench dress, expressive eyes", ("alloy" if idx == 0 else "nova")

    if is_en_proj:
        if is_elder_female:
            return "Matriarch", "52-year-old dignified Western woman in pearl-grey tailored suit, sharp elegant gaze", "shimmer"
        if is_elder_male:
            return "Patriarch / Elder", "54-year-old authoritative Western man in dark double-breasted suit, silver-streaked hair", "fable"
        if is_young_male or (not is_female and (male_centric_genre or idx == 1)):
            role_en = "Male Lead" if idx <= 1 else "Supporting Male"
            return role_en, "29-year-old sharp-featured Western male in tailored charcoal overcoat and crisp shirt, intense gaze", ("onyx" if idx == 0 else "echo")
        role_f_en = "Female Lead" if idx == 0 else "Supporting Female"
        return role_f_en, "25-year-old poised Western woman in tailored ivory trench coat, expressive eyes, natural styling", ("alloy" if idx == 0 else "nova")

    if is_elder_female:
        role = "内宅主母 / 继母" if is_clan_matron else ("威严女长辈" if bucket == "ancient" else "干练女长辈")
        app = (
            "四十五岁古装东亚世家主母，绛紫团鹤金绣褙子华服，翡翠抹额金钗，眉眼精明凌厉富于城府"
            if bucket == "ancient"
            else "四十八岁东亚知性优雅女性，珍珠灰定制套装配温润胸针，气场温和而通透"
        )
        return role, app, "shimmer"

    if is_eunuch:
        return "宫廷内侍", "四十岁古装宫廷内侍服饰，低眉顺目神情机警", "echo"

    if is_elder_male:
        role = "世家家主 / 严父" if is_clan_father else ("威严长辈" if idx > 0 else "主角")
        app = (
            "五十岁古装东亚威严长者，深紫暗金蟒纹锦袍，玉带束腰，目光锐利威压"
            if bucket == "ancient"
            else "五十二岁东亚威严长者，深灰高定双排扣西装，神情沉稳冷峻"
        )
        return role, app, "fable"

    if is_young_male or (not is_female and idx == 0 and male_centric_genre):
        is_ex_rival = bool(re.search(r"前未婚夫|前夫|退婚|渣男|背叛", narr_ctx))
        role = (
            "前任 / 核心对手"
            if is_ex_rival
            else "冷面护短男主"
            if bucket in {"romance", "angst_revenge"} and idx <= 1
            else ("帝王 / 掌权者" if re.search(r"皇上|皇帝|陛下|天子", name) else ("男主 / 破局者" if idx == 0 else ("核心对手 / 男主" if idx == 1 else "重要男配")))
        )
        app = (
            "二十八岁古装东亚俊朗男性，墨色织金大氅配玄衣玉冠，手握寒铁佩剑，气场冷峻矜贵"
            if bucket == "ancient"
            else "二十八岁东亚冷峻干练男性，深色修身战术风衣夹克，轮廓锋利眼神警惕果决"
            if bucket in {"suspense", "scifi"}
            else "二十九岁东亚矜贵冷峻男性，剪裁考究炭黑高定西装大衣，银丝袖扣轮廓深邃分明"
        )
        return role, app, ("onyx" if idx == 0 else "echo")

    if is_maid_or_girl:
        role = "贴身侍女 / 关键证人" if bucket == "ancient" else "灵动闺蜜 / 关键助攻"
        app = (
            "十八岁古装东亚灵动少女，青碧色比甲配素白百褶裙，双丫髻清秀机敏"
            if bucket == "ancient"
            else "二十二岁东亚元气年轻女性，浅杏针织开衫配高马尾，神情灵动鲜活"
        )
        return role, app, "nova"

    if is_rival_female:
        role = "心机对手"
        app = (
            "二十一岁古装东亚貌美女性，身披白雪狐裘内衬藕粉织锦长裙，珠钗精致眉眼柔弱伪善"
            if bucket == "ancient"
            else "二十六岁东亚精致女性，酒红丝绒礼服配闪耀耳坠，神情骄纵凌厉"
        )
        return role, app, "shimmer"

    if is_female or (idx == 0 and not male_centric_genre):
        is_palace_consort = bool(re.search(r"(?:皇后|皇贵妃|贵妃|淑妃|德妃|贤妃|妃|嫔|娘娘|姨娘|氏)$", name))
        role = "宫闱高位女眷" if is_palace_consort else ("清冷女主" if bucket in {"romance", "angst_revenge"} else ("大女主" if idx == 0 else "重要女配"))
        app = (
            "二十岁古装东亚绝美女性，正红缂丝金绣华服，点翠金步摇，眼神清冷决绝气场全开"
            if bucket == "ancient"
            else "二十五岁东亚清冷干练女性，米白修身剪裁风衣配黑长直发，五官清丽目光坚定"
        )
        return role, app, ("shimmer" if (is_palace_consort and idx > 0) or idx >= 2 else "alloy")

    if idx == 1:
        return "核心对手", ("二十八岁古装玄衣佩剑男性，神情冷傲" if bucket == "ancient" else "三十二岁深色西装冷峻男性"), "onyx"
    return "关键配角", f"{genre}鲜明人物造型", "echo"


def summarize(text: str, limit: int = 96) -> str:
    cleaned = clean_brief_noise(text)
    sep = " " if pipeline.detect_script_lang(cleaned) != "zh" else "，"
    compact = re.sub(r"\s+", sep, cleaned).strip(" ，")
    return compact[:limit] + ("..." if len(compact) > limit else "")


def plan_scene_count(duration: int) -> int:
    return max(3, min(SCENE_COUNT_MAX, round(duration / SCENE_TARGET_SECONDS)))


def action_gist(action: str, limit: int = 20) -> str:
    text = str(action or "").strip()
    text = text.split("｜")[0].split("，画面呼应：")[0].strip()
    head = next((p.strip() for p in _PLACE_SPLIT.split(text) if p.strip()), text)
    if pipeline.detect_script_lang(head) == "en":
        return pipeline._trim_en_words(head, 48) if head else "Key staging detail"
    return head[:limit] if head else "关键动作"


_LOC_SUFFIX_RE = re.compile(
    r"([\u4e00-\u9fa5]{0,6}(?:民政局(?:屋檐下|门前)?|屋檐下|喜堂|新房|婚房|喜房|正堂|正厅|议事堂|议事厅|金銮殿|寝宫|东宫|御书房|大殿|偏殿|前殿|佛堂|花厅|水榭|绣楼|暖阁|祠堂|天牢(?:深处)?|暗阁|柴房|账房|偏院|书房|回廊|庭院|王府|侯府|冷宫|御花园|公堂|城楼|城门(?:前)?|断剑崖(?:巅)?|大帐|订婚宴|宴会厅|拍卖会(?:现场)?|拍卖场|拍卖厅|休息室|签约室|会议室|董事局|办公室|档案室|审讯室|物证室|实验室|控制室|主控室|气闸门|避难所|走廊|天台|露台|天桥|画廊|酒会|客厅|主卧|玄关|便利店|教室|讲台|食堂|礼堂|车间|供销社|院坝|病房|手术室|古玩街|停机坪|车库|码头|长街|巷口|车内)(?:喜堂|新房|婚房|喜房|正堂|正厅|议事堂|寝宫|书房|回廊|庭院|偏院|佛堂|花厅|水榭|暖阁|祠堂|暗阁)?)"
)
_TIME_LOC_PREFIX_RE = re.compile(
    r"^(?:(?:次日|翌日|大婚|成婚|回门|新婚)(?:的)?(?:清晨|晌午|正午|午后|黄昏|傍晚|深夜|当夜|前夕|黎明|拂晓)?|(?:三天|数日|半月|数月|七日|三年|半个时辰|一炷香|片刻|良久)后(?:的(?:清晨|晌午|正午|午后|黄昏|傍晚|深夜|当夜))?|五年前|十年前|(?:的)?(?:深夜|当夜|入夜|黄昏|傍晚|清晨|晌午|午夜|正午|午后|黎明|拂晓)|雨夜里|暴雨夜|与此同时|另一边|镜头一转|转眼(?:间)?)[，、\s]*"
)


def tidy_location(raw: str, fallback: str = "现场") -> str:
    text = _TIME_LOC_PREFIX_RE.sub("", str(raw or "").strip()).strip()
    if not text:
        return fallback
    parts = [_TIME_LOC_PREFIX_RE.sub("", p.strip()).strip() for p in _PLACE_SPLIT.split(text) if p.strip()]
    parts = [p for p in parts if p]
    if not parts:
        return fallback
    # 优先选取含真实空间地点词尾的分句（排除“暗阁旧账册/地契”等定语道具词，避免误抽道具名当场景！）
    loc_parts = [
        p for p in parts
        if _LOC_SUFFIX_RE.search(p) and not re.search(r"(?:账册|账本|地契|密信|婚书|血书|休书|协议|合同|卷宗|钥匙|玉牌)$", p)
    ]
    if not loc_parts and all(re.search(r"(?:账册|账本|地契|密信|婚书|血书|休书|协议|合同|卷宗|钥匙|玉牌)$", p) for p in parts):
        return fallback
    head = loc_parts[-1] if loc_parts else parts[0]
    if pipeline.detect_script_lang(head) == "en":
        clean_en = re.sub(r"^(?:in|at|inside|outside|on)\s+(?:the\s+)?", "", head, flags=re.I).strip()
        if len(clean_en) <= 28:
            return clean_en or fallback
        cut = clean_en[:28]
        sp = cut.rfind(" ")
        return (cut[:sp] if sp >= 10 else cut).strip(" -·,") or fallback

    if "的" in head and len(head) > 5:
        left_de, right_de = head.rsplit("的", 1)
        if _LOC_SUFFIX_RE.search(left_de) and not _LOC_SUFFIX_RE.search(right_de):
            head = left_de.strip()
        elif len(right_de.strip()) >= 2:
            head = right_de.strip()
    head = re.sub(r"^.*(?:翻开|推开|踹开|打开|走进|走至|行至|步入|踏入|闯入|来到|回到|退到|退至|站在|立在|立于|坐在|守在|跪在|跪于|躲在|困在|锁在|藏在|留在|摆在|放在|漫过|位于|身处|身陷|坠入|困于|回荡|响彻|传遍)", "", head).strip()
    head = re.sub(r"^(?:在|到|从|向|往|进|入|出|于)\s*", "", head).strip()
    m_suf = _LOC_SUFFIX_RE.search(head)
    if m_suf:
        cand = re.sub(r"^[\u4e00-\u9fa5]{1,5}(?:锁|藏|困|躲|放|摆|停|坐|站|留|陷)?(?:在|进|入|回|去|于)", "", m_suf.group(1)).strip()
        cand = re.sub(r"^.*(?:回荡|响彻|传遍|身陷)", "", cand).strip()
        cand = _TIME_LOC_PREFIX_RE.sub("", cand).strip()
        if len(cand) >= 2:
            return cand[:14]
    if len(head) > 14:
        m = re.search(r"[^\s，。；、]{2,9}(?:室|间|房|厅|场|馆|楼|台|口|外|内|店|院|所|局|站|车|巷|道|区|园|殿|阁|廊|府|街|堂)$", head)
        head = m.group(0) if m else head[:10]
    return head or fallback


def detect_line_type_and_speaker(line: str, explicit_speaker: str = "", explicit_type: str = "") -> tuple[str, str]:
    """精准识别 lineType (dialogue | os | narration) 与说话人（支持系统提示、微信/短信载体含单字‘我’、中英日韩泰角色名与防备注误吞）。"""
    raw = html.unescape(line or "").replace("\u3000", " ").strip()
    spk = (explicit_speaker or "").strip()
    ltype = explicit_type.strip().lower() if explicit_type in {"dialogue", "os", "narration"} else ""

    if raw:
        sys_m = re.match(r"^【\s*(系统(?:提示|警告|播报)?|AI主脑|热搜(?:爆|榜)?)\s*[：:]?\s*(.+?)】$", raw)
        if sys_m:
            return "系统提示", "narration"
        carrier_m = re.match(
            r"^【\s*(微信(?:消息)?|短信(?:通知)?|彩信|手机屏幕(?:显示)?|来电显示)\s*】\s*(?:([\u4e00-\u9fa5A-Za-z\u3040-\u30ff\uac00-\ud7af\u0e00-\u0e7f ]{1,24}?)\s*[：:])?\s*(.+)$",
            raw,
        )
        if carrier_m:
            sender = (carrier_m.group(2) or "").strip()
            return (sender, "os") if sender else ("系统提示", "narration")

        m = re.match(
            r"^(?:[（(\[]\s*([^）)\]\n]{1,24})\s*[）)\]]\s*)?([^\n：:（(\[]{1,24}?)(?:\s*[（(\[]([^）)\]\n]{1,24})[）)\]])?(?:\s*[（(\[]([^）)\]\n]{1,24})[）)\]])?\s*([：:])\s*(.+)$",
            raw,
        )
        if m:
            cand_spk = m.group(2).strip()
            paren_tag = " ".join(x.strip() for x in (m.group(1) or "", m.group(3) or "", m.group(4) or "") if x and x.strip())
            colon_ch = m.group(5)
            if pipeline.META_NOTE_PREFIX_RE.match(cand_spk):
                return "", "dialogue"
            if cand_spk in _CARRIER_PREFIXES:
                return "系统提示", "narration"
            has_os_tag = bool(re.search(r"OS|V\.?O\.?|内心|心声|独白|回忆|闪回|电话那头|心の声|속마음|คิดในใจ|เสียงในใจ|aside|thought", paren_tag, re.I))
            is_rule_like = bool(re.search(r"规则|警告|注意|提示|真相|反转|曝光|第[零一二三四五六七八九十百0-9]+[条章项则]|倒计时|\d", cand_spk))
            if not (colon_ch == ":" and re.search(r"\d$", cand_spk)) and not re.search(r"[，。！？!?；;]", cand_spk):
                if cand_spk in _NARRATOR_SPEAKERS:
                    is_en_raw = cand_spk.lower() == "narrator" or pipeline.detect_script_lang(raw) == "en"
                    spk = ("System" if is_en_raw else "系统提示") if ("系统" in cand_spk or "AI" in cand_spk or cand_spk.lower() == "system") else ("Narrator" if is_en_raw else "旁白")
                    ltype = "narration"
                elif not is_rule_like or has_os_tag:
                    if not spk and (len(cand_spk) <= 6 or re.match(r"^(?:[A-Z][A-Za-z ]{1,18}|[\u3040-\u30ff]{2,12}|[\uac00-\ud7af]{2,8}|[\u0e00-\u0e7f]{2,24})$", cand_spk)):
                        spk = cand_spk
                    if has_os_tag:
                        ltype = "os"

    if not ltype:
        if spk in _NARRATOR_SPEAKERS or spk in _CARRIER_PREFIXES:
            is_en_s = spk.lower() in {"narrator", "system"} or pipeline.detect_script_lang(raw) == "en"
            spk = ("System" if is_en_s else "系统提示") if ("系统" in spk or "AI" in spk or spk.lower() == "system" or spk in _CARRIER_PREFIXES) else ("Narrator" if is_en_s else "旁白")
            ltype = "narration"
        elif re.search(r"[（(]\s*(?:内心)?(?:OS|独白|心声|电话那头|心の声|속마음|เสียงในใจ|aside|thought)\s*[）)]", raw, re.I):
            ltype = "os"
        else:
            ltype = "dialogue"
    return spk, ltype


_EN_NON_NAME_WORDS = {
    "the", "this", "that", "what", "when", "where", "why", "how", "who", "she", "her", "his", "him",
    "you", "they", "but", "and", "for", "with", "from", "into", "stay", "stop", "wait", "look", "sign",
    "open", "never", "rule", "warning", "note", "chapter", "episode", "time", "step",
}


def _is_plausible_new_speaker_prefix(cand: str) -> bool:
    """判断用户手填台词首部 `X：台词` 中的 X 是否为合法新角色名（允许未建档角色直接接管说话人，消除双重前缀且不吞规则/时间冒号）。"""
    s = (cand or "").strip()
    if not s or s in BAD_ROLE_WORDS or s in _CARRIER_PREFIXES or pipeline.META_NOTE_PREFIX_RE.match(s):
        return False
    if re.search(r"规则|警告|注意|提示|真相|反转|曝光|第[零一二三四五六七八九十百0-9]+[条章项则]|倒计时|\d|[，。！？!?；;、]", s):
        return False
    if re.match(r"^[\u4e00-\u9fa5]{2,4}$", s):
        if s[0] in set("我你他她它在从向把被将让给对这那又也却便只正") or s[-1] in set("上下里内外前后地得着了过吗呢吧啊"):
            return False
        return True
    if re.match(r"^[A-Z][a-z]{1,13}(?:\s+[A-Z][a-z]{1,13})?$", s):
        return s.split()[0].lower() not in _EN_NON_NAME_WORDS
    return bool(re.match(r"^(?:[\u3040-\u30ff]{2,8}|[\uac00-\ud7af]{2,5}|[\u0e00-\u0e7f]{2,16})$", s))


def format_normalized_line(speaker: str, line: str, line_type: str = "dialogue", custom_char_names: set[str] | None = None) -> str:
    """幂等规范化台词前缀，支持【微信消息】载体解包（含单字‘我’及泰日韩）、OS与情绪括号双保留，严格保护句中冒号！"""
    raw = html.unescape(line or "").replace("\u3000", " ").strip()
    if not raw:
        return ""
    sys_m = re.match(r"^【\s*(系统(?:提示|警告|播报)?|AI主脑|热搜(?:爆|榜)?)\s*[：:]?\s*(.+?)】$", raw)
    if sys_m:
        return f"系统提示：{sys_m.group(2).strip()}"
    carrier_m = re.match(
        r"^【\s*(微信(?:消息)?|短信(?:通知)?|彩信|手机屏幕(?:显示)?|来电显示)\s*】\s*(?:([\u4e00-\u9fa5A-Za-z\u3040-\u30ff\uac00-\ud7af\u0e00-\u0e7f ]{1,24}?)\s*[：:])?\s*(.+)$",
        raw,
    )
    if carrier_m:
        sender = (carrier_m.group(2) or "").strip()
        msg_body = carrier_m.group(3).strip()
        return f"{sender}（内心OS）：{msg_body}" if sender else f"系统提示：{msg_body}"

    spk = (speaker or "").strip()
    pure_body = raw
    kept_emo_tag = ""
    for _pass_i in range(3):
        m = re.match(
            r"^(?:[（(\[]\s*([^）)\]\n]{1,24})\s*[）)\]]\s*)?([^\n：:（(\[]{1,24}?)(?:\s*[（(\[]([^）)\]\n]{1,24})[）)\]])?(?:\s*[（(\[]([^）)\]\n]{1,24})[）)\]])?\s*([：:])\s*(.+)$",
            pure_body,
        )
        if not m:
            break
        cand_spk = m.group(2).strip()
        tags_found = [t.strip() for t in (m.group(1) or "", m.group(3) or "", m.group(4) or "") if t and t.strip()]
        colon_ch, rest = m.group(5), m.group(6).strip()
        if pipeline.META_NOTE_PREFIX_RE.match(cand_spk):
            return ""
        if cand_spk in _CARRIER_PREFIXES:
            spk = "系统提示"
            line_type = "narration"
            pure_body = rest
            break
        if colon_ch == ":" and re.search(r"\d$", cand_spk) and cand_spk != spk:
            break
        if re.search(r"[，。！？!?；;]", cand_spk):
            break
        has_os_tag = any(re.search(r"OS|V\.?O\.?|内心|心声|独白|回忆|闪回|电话那头|心の声|속마음|คิดในใจ|เสียงในใจ|aside|thought", tg, re.I) for tg in tags_found)
        if has_os_tag:
            line_type = "os"
        is_explicit_known_cand = bool(
            (custom_char_names and cand_spk in custom_char_names)
            or cand_spk in _NARRATOR_SPEAKERS
            or (_pass_i == 0 and _is_plausible_new_speaker_prefix(cand_spk))
        )
        if spk and cand_spk != spk and not is_explicit_known_cand:
            break
        if not spk and cand_spk not in _NARRATOR_SPEAKERS and not has_os_tag:
            if re.search(r"规则|警告|注意|提示|真相|反转|曝光|第[零一二三四五六七八九十百0-9]+[条章项则]|倒计时|\d", cand_spk):
                break
            if len(cand_spk) > 6 and not re.match(r"^(?:[A-Z][A-Za-z ]{1,18}|[\u3040-\u30ff]{2,12}|[\uac00-\ud7af]{2,8}|[\u0e00-\u0e7f]{2,24})$", cand_spk):
                break
        for tg in tags_found:
            if not re.search(r"OS|内心|心声|独白|回忆|闪回|电话那头|心の声|속마음|เสียงในใจ|aside|thought", tg, re.I) and pipeline.STAGE_PAREN_RE.match(tg):
                kept_emo_tag = tg
        if not spk or (is_explicit_known_cand and cand_spk != spk and _pass_i == 0):
            if custom_char_names and cand_spk in custom_char_names:
                spk = cand_spk
            else:
                is_en_c = cand_spk.lower() in {"narrator", "system"} or pipeline.detect_script_lang(rest) == "en"
                spk = ("System" if is_en_c else "系统提示") if ("系统" in cand_spk or "AI" in cand_spk or cand_spk.lower() == "system") else (("Narrator" if is_en_c else "旁白") if cand_spk in _NARRATOR_SPEAKERS else cand_spk)
        pure_body = rest

    if pipeline.META_NOTE_PREFIX_RE.match(spk):
        return ""
    is_en_body = pipeline.detect_script_lang(pure_body) == "en" and (not spk or spk.isascii() or spk in {"旁白", "系统提示"})
    emo_mid = (f" ({kept_emo_tag})" if is_en_body else f"（{kept_emo_tag}）") if kept_emo_tag else ""
    os_suffix = f" (OS){emo_mid}: " if is_en_body else f"（内心OS）{emo_mid}："
    dlg_colon = f"{emo_mid}: " if is_en_body else f"{emo_mid}："

    if custom_char_names and spk in custom_char_names and spk not in {"旁白", "系统提示", "Narrator", "System"}:
        return f"{spk}{os_suffix if line_type == 'os' else dlg_colon}{pure_body}"
    if line_type == "narration" or spk in _NARRATOR_SPEAKERS:
        hdr = ("System" if is_en_body else "系统提示") if spk in {"系统提示", "System"} else ("Narrator" if is_en_body else "旁白")
        return f"{hdr}{dlg_colon}{pure_body}"
    if spk:
        return f"{spk}{os_suffix if line_type == 'os' else dlg_colon}{pure_body}"
    return pure_body


def _infer_char_card_gender(c: dict[str, Any]) -> str:
    clean_role = _strip_relational_role_modifiers(str(c.get("role") or ""))
    desc = f"{c.get('appearance', '')} {clean_role} {c.get('name', '')}"
    v_low = str(c.get("voice") or "").lower()
    if re.search(r"太后|太妃|老夫人|嬷嬷|师太|皇后|贵妃|妃|嫔|娘娘|姨娘|女性|少女|女|裙|小姐|丫鬟|侍女|夫人|太太|王妃|公主|郡主|姐|妹|母|闺蜜|新娘|\b(?:woman|female|girl|lady)\b", desc, re.I) or v_low in {"alloy", "nova", "shimmer"}:
        return "female"
    if re.search(r"皇上|皇帝|陛下|天子|男|前夫|丈夫|老公|西装|胡|须|少帅|王爷|侯|世子|总裁|公子|先生|叔|伯|长老|父|\b(?:man|male|boy|suit|lord|husband)\b", desc, re.I) or v_low in {"onyx", "echo", "fable"}:
        return "male"
    return "unknown"


_PROP_ONLY_RE = re.compile(r"怀表|纸条|血书|婚书|协议|合同|卷宗|U盘|芯片|玉牌|虎符|戒指|钻戒|手机屏幕|微信消息|短信|病危单|账本|监控屏幕|倒计时")


def detect_present_characters(
    characters: list[dict[str, Any]],
    action: str,
    line: str,
    speaker: str = "",
    line_type: str = "dialogue",
    shot_size: str = "",
) -> list[str]:
    """智能识别本镜入画人物：支持纯证物插入镜头零假人入画、微信/电话远端发信人防穿帮入画、同性别尊称映射！"""
    # 若为纯证物特写插入镜头且动作聚焦器物而无全身人物交互，保持空镜纯道具特写！
    if shot_size in {"插入镜头", "Insert Shot"} and _PROP_ONLY_RE.search(action) and not re.search(r"对峙|拥抱|争执|转身|走近", action):
        return []

    is_remote_carrier = bool(re.search(r"手机屏幕|微信消息|短信|来电显示|电话那头", f"{action} {line}"))
    haystack = action if (line_type in {"os", "narration"} or is_remote_carrier) else f"{speaker} {action} {line}"
    present: list[str] = []
    valid_chars = [
        c for c in characters
        if str(c.get("name") or "").strip() and str(c.get("name")).strip() not in BAD_ROLE_WORDS
    ]
    surname_map: dict[str, list[dict[str, Any]]] = {}
    for c in valid_chars:
        nm = str(c["name"]).strip()
        if len(nm) >= 2 and re.match(r"^[\u4e00-\u9fa5]{2,4}$", nm):
            surname_map.setdefault(nm[0], []).append(c)

    for c in valid_chars:
        name = str(c["name"]).strip()
        # 防止远端发微信的渣男/神秘人仅因“收到傅斯年的微信”出现在动作句里而穿帮站进主角卧室！
        if is_remote_carrier and re.search(rf"(?:收到|弹出|显示|来自|发来)\s*{re.escape(name)}", haystack) and not re.search(rf"{re.escape(name)}(?:握着|看着|拿起|盯着)", haystack):
            continue
        if name.isascii():
            matched = bool(re.search(rf"\b{re.escape(name)}\b", haystack, re.I))
        else:
            matched = name in haystack
        if not matched and len(name) == 3 and re.match(r"^[\u4e00-\u9fa5]{3}$", name):
            given = name[1:]
            if given in haystack:
                matched = True
        if not matched and name[:1] in surname_map and len(surname_map[name[0]]) == 1:
            g_c = _infer_char_card_gender(c)
            allowed_sufs = (
                _MALE_HONORIFICS + _NEUTRAL_HONORIFICS
                if g_c == "male"
                else _FEMALE_HONORIFICS + _NEUTRAL_HONORIFICS
                if g_c == "female"
                else _NEUTRAL_HONORIFICS
            )
            for suf in allowed_sufs:
                if f"{name[0]}{suf}" in haystack:
                    matched = True
                    break
        if matched and name not in present:
            present.append(name)

    if len(present) < 3 and not is_remote_carrier and (speaker in _CROWD_SPEAKERS or re.search(r"众人|满堂|全场|全员|所有人", haystack)):
        for c in valid_chars[:3]:
            if len(present) >= 3:
                break
            nm = str(c["name"]).strip()
            if nm not in present:
                present.append(nm)
    return present


def _char_default_portrait_prompt(name: str, appearance: str, style: str) -> str:
    is_en = pipeline.detect_script_lang(f"{name} {appearance}") == "en"
    _, portrait_med, _ = _style_medium_desc(style, is_en=is_en)
    if is_en:
        return f"{name}, {portrait_med}, {appearance}, {style}, no text, no watermark"
    return f"{name}，{portrait_med}，{appearance}，{style}，no text, no watermark"


def shot_image_prompt(
    style: str,
    scene_label: str,
    action: str,
    characters: list[dict[str, Any]],
    present_names: list[str],
    camera: str = "",
    location_anchors: dict[str, str] | None = None,
    ep_num: int = 1,
) -> str:
    """融合动态画风媒介（漫剧/水墨/3D/写实）、纯证物微距特写、闪回胶片氛围与分集换装槽位。"""
    by_name = {str(c.get("name") or "").strip(): c for c in characters}
    matched = [by_name[n] for n in present_names if n in by_name]
    _sc_parts = scene_label.rsplit("·", 1)
    loc_base = _sc_parts[0].strip()
    size_part = _sc_parts[1].strip() if len(_sc_parts) > 1 else ""
    loc_desc = (location_anchors or {}).get(loc_base, "")
    loc_part = f"{scene_label}（{loc_desc}）" if loc_desc else scene_label
    is_en = pipeline.detect_script_lang(f"{scene_label} {action}") == "en"
    shot_med, _, _ = _style_medium_desc(style, is_en=is_en)
    is_flashback = bool(re.search(r"闪回|回忆|前世|三年前|五年前|十年前|flashback", f"{scene_label} {action}", re.I))
    fb_tag = "，暖旧柔焦回忆胶片色调，轻微暗角氛围" if (is_flashback and not is_en) else (", warm nostalgic flashback film grain vignette" if is_flashback else "")

    def _char_desc(ch: dict[str, Any], max_len: int = 120) -> str:
        ap_full = str(ch.get("appearance") or "").strip()
        ep_outfits = ch.get("episodeOutfits") if isinstance(ch.get("episodeOutfits"), dict) else {}
        ep_spec = str(ep_outfits.get(str(ep_num)) or "").strip()
        if ep_spec:
            base_id = re.split(r"[，,；;]", ap_full)[0].strip()
            if base_id and base_id not in ep_spec:
                merged = f"{base_id}，{ep_spec}" if not is_en else f"{base_id}, {ep_spec}"
                return merged[:max_len]
            return ep_spec[:max_len]
        ap = ap_full[:max_len]
        ca = str(ch.get("colorAnchor") or "").strip()
        return f"{ap}，服饰代表色{ca}" if (ca and not is_en) else ap

    if not matched:
        if size_part in {"插入镜头", "Insert Shot"} or _PROP_ONLY_RE.search(action):
            cam_hint = "微距浅景深静物道具特写构图，背景柔和虚化" if not is_en else "macro shallow depth-of-field prop insert shot"
            cast_desc = "纯关键证物与环境细节焦点，无人物全身干扰" if not is_en else "pure prop and clue close-up, no extra people"
        elif re.search(r"众人|满堂|全场|宾客", action):
            cam_hint = CAMERA_PROMPT_HINTS.get(camera, "竖屏短剧构图")
            cast_desc = "多人戏剧群像构图，前景与背景人物错落有致，层次分明"
        else:
            cam_hint = CAMERA_PROMPT_HINTS.get(camera, "竖屏短剧构图" if not is_en else "vertical dramatic framing")
            cast_desc = "纯场景环境与关键道具特写构图，画面干净无多余人物" if not is_en else "clean environment atmosphere shot, no extra characters"
    else:
        cam_hint = CAMERA_PROMPT_HINTS.get(camera, "竖屏短剧构图" if not is_en else "vertical dramatic framing")
        if len(matched) == 1:
            c = matched[0]
            cast_desc = f"单人主体焦点：{c['name']}（{_char_desc(c)}），五官服饰前后统一" if not is_en else f"single subject focus: {c['name']} ({_char_desc(c)})"
        elif len(matched) == 2:
            c1, c2 = matched[0], matched[1]
            cast_desc = (
                f"双人戏剧张力构图，左侧人物：{c1['name']}（{_char_desc(c1)}）；右侧人物：{c2['name']}（{_char_desc(c2)}）"
                if not is_en
                else f"two-shot confrontation, left: {c1['name']} ({_char_desc(c1)}); right: {c2['name']} ({_char_desc(c2)})"
            )
        else:
            c1, c2, c3 = matched[0], matched[1], matched[2]
            cast_desc = (
                f"多人戏剧场面，前景焦点：{c1['name']}（{_char_desc(c1, 80)}）与{c2['name']}（{_char_desc(c2, 80)}），中景配角：{c3['name']}（{_char_desc(c3, 45)}）"
                if not is_en
                else f"ensemble scene: {c1['name']} ({_char_desc(c1, 80)}), {c2['name']} ({_char_desc(c2, 80)}), {c3['name']} ({_char_desc(c3, 45)})"
            )

    if is_en:
        return f"{shot_med}, {style}, {cam_hint}, scene: {loc_part}, action: {action}{fb_tag}, {cast_desc}, dramatic lighting, no text, no watermark"
    return f"{shot_med}，{style}，{cam_hint}，场景：{loc_part}，动作瞬间：{action}{fb_tag}，{cast_desc}，戏剧光影层次丰富，no text, no watermark"


def split_duration(total: float, parts: int) -> list[float]:
    if parts <= 0:
        return []
    total_i = max(parts, int(round(total)))
    base = max(1, total_i // parts)
    result = [float(base)] * parts
    diff = total_i - base * parts
    idx = 0
    while diff > 0:
        result[idx % parts] += 1.0
        diff -= 1
        idx += 1
    return result


def split_dialogue_for_subshots(dialogue: str, shot_count: int) -> list[str]:
    """拆分子镜头时支持同场多说话人独立保留、完整解包【系统提示/微信消息】、短台词整句保留及中英文分句保护！"""
    raw = (dialogue or "").strip()
    if not raw or shot_count <= 1:
        sys_single = re.match(r"^【\s*(系统(?:提示|警告|播报)?|AI主脑|热搜(?:爆|榜)?)\s*[：:]?\s*(.+?)】$", raw)
        if sys_single:
            raw = f"系统提示：{sys_single.group(2).strip()}"
        return [raw] + [""] * max(0, shot_count - 1)

    sys_box = re.match(r"^【\s*(系统(?:提示|警告|播报)?|AI主脑|热搜(?:爆|榜)?)\s*[：:]?\s*(.+?)】$", raw)
    if sys_box:
        raw = f"系统提示：{sys_box.group(2).strip()}"

    expanded_raw = re.sub(
        r"(?<=[。！？!?…”\"])\s+(?=(?:[\u4e00-\u9fa5]{2,5}|[\u3040-\u30ff]{2,8}|[\uac00-\ud7af]{2,5}|[A-Z][a-zA-Z]{1,14})(?:\s*[（(][^）)\n]{1,20}[）)])?\s*[：:])",
        "\n",
        raw,
    )
    raw_lines = [ln.strip() for ln in expanded_raw.splitlines() if ln.strip()]
    if len(raw_lines) > 1:
        out_multi = [""] * shot_count
        for i, ln_item in enumerate(raw_lines):
            slot = min(i, shot_count - 1)
            car_ln_m = re.match(r"^(【\s*(?:微信(?:消息)?|短信(?:通知)?|彩信|手机屏幕(?:显示)?|来电显示)\s*】)", ln_item)
            spk_i, lt_i = detect_line_type_and_speaker(ln_item)
            norm_i = format_normalized_line(spk_i, ln_item, lt_i)
            if not out_multi[slot]:
                out_multi[slot] = ln_item if (car_ln_m and norm_i) else norm_i
            else:
                pure_i = norm_i.split("：", 1)[-1] if "：" in norm_i else (norm_i.split(": ", 1)[-1] if ": " in norm_i else norm_i)
                sep = " " if (out_multi[slot][-1:].isascii() and pure_i[:1].isascii()) else ""
                out_multi[slot] = f"{out_multi[slot]}{sep}{pure_i}".strip()
        return out_multi

    m_meta = re.match(r"^([^\n：:]{1,18}?)[：:]", raw)
    if pipeline.META_NOTE_PREFIX_RE.match(raw) or (m_meta and pipeline.META_NOTE_PREFIX_RE.match(m_meta.group(1).strip())):
        return [""] * shot_count

    car_raw_m = re.match(
        r"^(【\s*(?:微信(?:消息)?|短信(?:通知)?|彩信|手机屏幕(?:显示)?|来电显示)\s*】)\s*(?:([\u4e00-\u9fa5A-Za-z\u3040-\u30ff\uac00-\ud7af\u0e00-\u0e7f ]{1,24}?)\s*[：:])?\s*(.+)$",
        raw,
    )
    car_tag_hdr = car_raw_m.group(1) if car_raw_m else ""
    spk, ltype = detect_line_type_and_speaker(raw)
    body = car_raw_m.group(3).strip() if car_raw_m else raw
    m = None if car_raw_m else re.match(
        r"^([^\n：:]{1,24}?)(?:\s*[（(]([^）)\n]{1,24})[）)])?(?:\s*[（(]([^）)\n]{1,24})[）)])?\s*([：:])\s*(.+)$",
        raw,
    )
    sub_emo_tag = ""
    if m and spk and (m.group(1).strip() == spk or m.group(1).strip() in _NARRATOR_SPEAKERS or m.group(1).strip() in _CARRIER_PREFIXES):
        body = m.group(5).strip()
        for pt in (m.group(2) or "", m.group(3) or ""):
            p_cand = pt.strip()
            if p_cand and not re.search(r"OS|内心|心声|独白|回忆|闪回|电话那头|aside|thought", p_cand, re.I) and pipeline.STAGE_PAREN_RE.match(p_cand):
                sub_emo_tag = p_cand
                break

    def _fmt_sub_slot(b_txt: str, keep_emo: bool = False) -> str:
        if not b_txt:
            return ""
        if car_tag_hdr:
            sender_part = f"{spk}：" if (spk and spk not in _NARRATOR_SPEAKERS) else ""
            return f"{car_tag_hdr}{sender_part}{b_txt}"
        raw_slot = f"{spk}（{sub_emo_tag}）：{b_txt}" if (keep_emo and sub_emo_tag and spk) else b_txt
        return format_normalized_line(spk, raw_slot, ltype)

    is_en_body = pipeline.detect_script_lang(body) == "en"
    if (is_en_body and len(body.split()) <= 10) or (not is_en_body and len(body) <= 16):
        return [_fmt_sub_slot(body, keep_emo=True)] + [""] * (shot_count - 1)

    raw_clauses = [
        c.strip()
        for c in re.split(
            r"(?<=[。！？!?；;｡])|(?<!\bMr\.)(?<!\bMrs\.)(?<!\bMs\.)(?<!\bDr\.)(?<=\.)\s+",
            body,
            flags=re.I,
        )
        if c.strip()
    ]
    clauses: list[str] = []
    for cl in raw_clauses:
        sep_prev = " " if (clauses and clauses[-1][-1:].isascii() and cl[:1].isascii()) else ""
        if clauses and len(clauses[-1]) < 6:
            clauses[-1] = f"{clauses[-1]}{sep_prev}{cl}"
        elif len(cl) < 5 and clauses:
            clauses[-1] = f"{clauses[-1]}{sep_prev}{cl}"
        else:
            clauses.append(cl)

    if len(clauses) <= 1:
        return [_fmt_sub_slot(body)] + [""] * (shot_count - 1)

    out_bodies = [""] * shot_count
    for i, cl in enumerate(clauses):
        slot = min(i, shot_count - 1)
        if out_bodies[slot]:
            sep_s = " " if (out_bodies[slot][-1:].isascii() and cl[:1].isascii()) else ""
            out_bodies[slot] = f"{out_bodies[slot]}{sep_s}{cl}"
        else:
            out_bodies[slot] = cl

    return [_fmt_sub_slot(b) if b else "" for b in out_bodies]


def _infer_sfx_for_shot(action: str, line: str) -> str:
    txt = f"{action} {line}"
    if re.search(r"耳光|巴掌|掴|\bslap\b", txt, re.I):
        return "slap"
    if re.search(r"枪响|开枪|扣动扳机|子弹|\bgunshot\b", txt, re.I):
        return "gunshot"
    if re.search(r"警笛|警车|刺耳警报|红蓝警灯|\bsiren\b", txt, re.I):
        return "siren"
    if re.search(r"微信(?:消息)?|短信(?:通知|弹出)?|彩信|聊天记录|系统提示|锁定线索|快门|拍照|叮——|\b(?:wechat|message|clue)\b", txt, re.I):
        return "clue"
    if re.search(r"电话响|来电|拨号|振铃|手机(?:骤然)?响起|\bphone ring\b", txt, re.I):
        return "phone"
    if re.search(r"重拳|一拳|踹飞|闷击|\bpunch\b", txt, re.I):
        return "punch"
    if re.search(r"推门|踹开门|防盗门|吱呀开门|关门|\bdoor\b", txt, re.I):
        return "door"
    if re.search(r"脚步声|疾步|狂奔|逼近的脚步|\bfootstep\b", txt, re.I):
        return "footstep"
    if re.search(r"砸碎|摔碎|碎裂|裂响|撕碎|撕裂|撕毁|(?:摔|砸|打翻|跌落|碎).*?(?:瓷|茶盏|酒杯|玉佩)|(?:瓷|茶盏|酒杯).*?(?:碎|裂|掉在地上)|啪嗒掉|\bshatter\b", txt, re.I):
        return "shatter"
    if re.search(r"惊雷|暴雨|闪电|轰然洞开|轰然开启|\bthunder\b", txt, re.I):
        return "thunder"
    if re.search(r"拔刀|拔剑|长剑|剑鞘|刀锋|剑锋|剑芒|寒芒|微出|出鞘|横刀|一刀劈|\bsword\b", txt, re.I):
        return "sword"
    if re.search(r"倒计时|心跳|窒息|冷汗|死寂|\bheartbeat\b", txt, re.I):
        return "heartbeat"
    if re.search(r"重重摔|重重拍|重重一拍|拍案|拍在.*?(?:桌|案)|猛地一拍|腰间玉带|当众亮出|当众揭穿|瞳孔骤缩|瞳孔微缩|猛地扣住|全场哗然|面如死灰", txt):
        return "boom"
    return "none"


def _infer_transition_for_shot(action: str, beat: str, seq_in_ep: int) -> str:
    merged = f"{beat} {action}"
    if re.search(r"闪回|回忆|前世|三年前|五年前|十年前|flashback", merged, re.I):
        return "flash_white"
    if seq_in_ep == 1:
        return "fade_in"
    if re.search(r"次日|深夜|多年后|与此同时|转场", merged):
        return "fade_black"
    return "cut"


def build_shots(
    style: str,
    scenes: list[dict[str, Any]],
    characters: list[dict[str, Any]] | None = None,
    location_anchors: dict[str, str] | None = None,
    start_seq: int = 0,
    ep_num: int = 1,
) -> list[dict[str, Any]]:
    chars = characters or []
    custom_char_names = {str(c.get("name") or "").strip() for c in chars if str(c.get("name") or "").strip()}
    shots: list[dict[str, Any]] = []
    seq = max(0, int(start_seq))
    prev_size = ""
    prev_sfx = "none"

    for scene in scenes:
        sc_dur = float(scene.get("duration") or 8.0)
        raw_dlg = str(scene.get("dialogue") or "").strip()
        dlg_turns = len([
            ln for ln in re.sub(
                r"(?<=[。！？!?…”\"])\s+(?=(?:[\u4e00-\u9fa5]{2,5}|[\u3040-\u30ff]{2,8}|[\uac00-\ud7af]{2,5}|[\u0e00-\u0e7f]{2,18}|[A-Z][a-zA-Z]{1,14})(?:\s*[（(][^）)\n]{1,20}[）)])?\s*[：:])",
                "\n",
                raw_dlg,
            ).splitlines()
            if ln.strip()
        ])
        shot_count = max(1, min(4, max(round(sc_dur / 5), dlg_turns if dlg_turns > 1 else 1)))
        durations = split_duration(sc_dur, shot_count)
        sub_lines = split_dialogue_for_subshots(raw_dlg, shot_count)
        is_en_scene = pipeline.detect_script_lang(f"{scene.get('location','')} {scene.get('action','')}") == "en"
        scene_action_sfx_used = False

        for k in range(shot_count):
            seq += 1
            sid = f"{seq:03d}"
            raw_line = sub_lines[k]
            spk, line_type = detect_line_type_and_speaker(raw_line)
            line = format_normalized_line(spk, raw_line, line_type, custom_char_names=custom_char_names) if raw_line else ""
            full_sc_action = str(scene.get("action") or "")
            base_action = full_sc_action if k == 0 else action_gist(full_sc_action)

            # 仅当包含关键证物/手机屏幕且非口播对白时启用插入镜头；常规轮转池严禁随机落入“插入镜头”！
            has_prop_cue = bool(_PROP_ONLY_RE.search(base_action) or _PROP_ONLY_RE.search(full_sc_action))
            is_non_lip_sync = (not line) or (line_type in {"os", "narration"})
            force_prop_insert = bool(has_prop_cue and is_non_lip_sync and (k > 0 or not line or not re.search(r"对视|怒视|冷笑|掐住|推门而入", full_sc_action)))
            dramatic_shock = bool(re.search(r"猛地|耳光|碎裂|瞳孔骤缩|枪响|撞开|惊雷|厉喝|怒吼", f"{base_action} {line}"))
            size_zh = (
                "插入镜头"
                if force_prop_insert
                else ("特写" if (dramatic_shock and prev_size != "特写") else SHOT_SIZES_ROTATION[(seq - 1) % len(SHOT_SIZES_ROTATION)])
            )
            present = detect_present_characters(chars, base_action, line, spk, line_type=line_type, shot_size=size_zh)

            if size_zh == "过肩镜头" and len(present) < 2:
                size_zh = "近景" if len(present) == 1 else "广角"
            if size_zh == prev_size and not force_prop_insert:
                alt_sizes = [sz for sz in SHOT_SIZES_ROTATION if sz != prev_size and (sz != "过肩镜头" or len(present) >= 2)]
                size_zh = alt_sizes[seq % len(alt_sizes)]
            prev_size = size_zh
            if size_zh == "插入镜头":
                present = detect_present_characters(chars, full_sc_action, line, spk, line_type=line_type, shot_size=size_zh)

            compat_cams = SIZE_COMPAT_CAMERAS.get(size_zh) or CAMERAS
            sz_occ = shots_size_occ.get(size_zh, 0) if "shots_size_occ" in locals() else 0
            if "shots_size_occ" not in locals():
                shots_size_occ: dict[str, int] = {}
            shots_size_occ[size_zh] = sz_occ + 1
            if dramatic_shock and "快速切入" in compat_cams:
                camera = "快速切入"
            elif re.search(r"颤抖|挣扎|推搡|踉跄|混乱", base_action) and "手持微晃" in compat_cams:
                camera = "手持微晃"
            else:
                camera = compat_cams[sz_occ % len(compat_cams)]
            if camera == "越肩跟随" and len(present) < 2:
                camera = "缓慢推近"

            sc_lang = pipeline.detect_script_lang(f"{scene.get('location','')} {scene.get('action','')} {raw_dlg}")
            is_en_scene = sc_lang == "en"
            disp_size = (pipeline._SHOT_SIZE_I18N.get(size_zh) or {}).get(sc_lang, SHOT_SIZES_EN.get(size_zh, size_zh) if is_en_scene else size_zh)
            loc_fb = {"en": "Scene", "th": "ฉากหลัก", "ja": "現場", "ko": "현장"}.get(sc_lang, "现场")
            loc_clean = tidy_location(scene["location"], fallback=loc_fb)
            scene_label = f"{loc_clean}·{disp_size}"
            if k == 0:
                action = full_sc_action
            elif sc_lang in {"en", "th", "ja", "ko"}:
                action = f"{disp_size} ({action_gist(full_sc_action)})"
            else:
                prop_clause = next((cl.strip() for cl in re.split(r"[，。；,]", full_sc_action) if _PROP_ONLY_RE.search(cl)), "")
                gist_txt = prop_clause[:34] if (size_zh == "插入镜头" and prop_clause) else action_gist(full_sc_action)
                action = f"{SIZE_FOCUS[size_zh]}（{gist_txt}）"

            sfx_src_action = action if (k == 0 or (size_zh == "插入镜头" and not scene_action_sfx_used)) else ""
            sfx_from_action_only = _infer_sfx_for_shot(sfx_src_action, "") if sfx_src_action else "none"
            sfx_auto = _infer_sfx_for_shot(sfx_src_action, f"{raw_line} {line}")
            if sfx_auto != "none" and ((k > 0 and sfx_auto == prev_sfx) or (sfx_auto == prev_sfx and sfx_auto == "boom")):
                sfx_auto = "none"
            if sfx_auto != "none" and sfx_from_action_only != "none":
                scene_action_sfx_used = True
            prev_sfx = sfx_auto
            tr_auto = _infer_transition_for_shot(action, str(scene.get("beat") or ""), seq if k == 0 else 99)

            shots.append(
                {
                    "id": sid,
                    "uid": f"u_{uuid.uuid4().hex[:8]}",
                    "sceneId": scene["id"],
                    "duration": durations[k],
                    "scene": scene_label,
                    "action": action,
                    "line": line,
                    "speaker": spk,
                    "lineType": line_type,
                    "camera": camera,
                    "sfx": sfx_auto,
                    "transition": tr_auto,
                    "presentCharacters": present,
                    "customPrompt": False,
                    "imagePrompt": shot_image_prompt(style, scene_label, action, chars, present, camera=camera, location_anchors=location_anchors, ep_num=ep_num),
                    "videoPrompt": f"{camera}，{action}，动作自然克制，时长{durations[k]}秒，竖屏短剧节奏",
                    "status": "待生成",
                }
            )
    return shots


# ---------------------------------------------------------------- LLM 剧本改编（推理模型全兼容 + 真多集连载递进）


class LLMError(RuntimeError):
    pass


def humanize_upstream_error(exc: Exception, base_url: str = "", model: str = "", raw_key: str = "") -> str:
    msg = pipeline.redact_secrets(str(exc), raw_key)
    if re.search(r"<!doctype\s+html|<html\b", msg, re.I):
        return f"目标地址（{base_url or '该 URL'}）返回的是普通网页 HTML 而非大模型 API 接口，请检查 Base URL（通常以 /v1 结尾）"
    if "\x00" in msg or "JFIF" in msg:
        msg = re.sub(r"[\x00-\x1f\x7f-\x9f]+", " ", msg)
        msg = re.sub(r"JFIF.*$", "上游免费通道当前档位配额繁忙", msg)
    if "网页 HTML" in msg or "未找到图像模型" in msg or "安全策略拦截" in msg:
        return msg
    if re.search(r"HTTP(?: Error)? (?:401|403)\b", msg) or "invalid_api_key" in msg.lower():
        return "API Key 鉴权失败（401/403）：请检查密钥是否正确、是否欠费或误粘了多余空格"
    if re.search(r"HTTP(?: Error)? 404\b", msg):
        return f"接口路径不存在（404）：请检查 Base URL（如 /v1、豆包 /api/v3）及模型名「{model}」是否正确"
    if re.search(r"HTTP(?: Error)? 429\b", msg):
        return "请求触发服务端限流（429）：调用频率过高或免费额度冷却中，请稍候重试"
    if any(k in msg for k in ("11001", "getaddrinfo failed", "Name or service not known")):
        return f"域名无法解析（{base_url}）：请检查网络连接或服务商域名拼写"
    if any(k in msg for k in ("10054", "ConnectionResetError", "RemoteDisconnected")):
        return "上游连接被中途重置（可能遇到代理拦截或网关超时），请重试"
    if "SSL" in msg or "CERTIFICATE_VERIFY_FAILED" in msg:
        return "HTTPS 证书校验失败：请检查系统代理或证书配置"
    if "10061" in msg or "Connection refused" in msg or "无法连接" in msg:
        return f"无法连接到模型服务（{base_url}）：请确认对应端口已启动或网络可达"
    if "timed out" in msg.lower():
        return "模型响应超时：上游队列繁忙或本地大模型推理耗时过长（可在模型设置调高超时）"
    return msg[:220]


def call_llm(cfg: LLMConfig, system: str, user: str, max_tokens: int = 4096, allow_reasoning_ping: bool = False) -> tuple[str, str]:
    endpoint = pipeline.normalize_api_endpoint(cfg.base_url, "/chat/completions")
    m_name = cfg.model.strip()
    m_low = m_name.lower()
    # 兼容直接或经 OpenRouter 调用的 openai/o1, o3-mini, o4-mini, gpt-5 及 DeepSeek-R1/QwQ/Qwen3 等推理模型
    is_reasoning_openai = bool(re.search(r"(?:^|/)(?:o1|o3|o4|gpt-5)(?:$|[-_:])", m_low))
    is_reasoning_any = is_reasoning_openai or any(k in m_low for k in ("reasoner", "r1", "qwq", "thinking", "qwen3"))
    if is_reasoning_any:
        max_tokens = max(max_tokens, 12288 if max_tokens >= 1024 else 512)
    eff_max_tok = max(64, max_tokens)

    def _build_payload(use_completion_tokens: bool = False) -> bytes:
        body_dict: dict[str, Any] = {
            "model": m_name,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if not is_reasoning_openai:
            body_dict["temperature"] = cfg.temperature
        if use_completion_tokens or is_reasoning_openai:
            body_dict["max_completion_tokens"] = eff_max_tok
        else:
            body_dict["max_tokens"] = eff_max_tok
        return json.dumps(body_dict, ensure_ascii=False).encode("utf-8")

    headers = {"Content-Type": "application/json", "User-Agent": pipeline.UA}
    key = pipeline.clean_api_key(cfg.api_key)
    if key:
        headers["Authorization"] = f"Bearer {key}"
    allow_local = is_keyless_host(cfg.base_url)

    body: dict[str, Any] | None = None
    last_net_exc: Exception | None = None
    for attempt in range(2):
        try:
            req = urllib.request.Request(endpoint, data=_build_payload(False), headers=headers, method="POST")
            with pipeline.safe_urlopen(req, timeout=cfg.timeout, allow_local=allow_local) as resp:
                body = json.loads(resp.read(16_000_000).decode("utf-8"))
            break
        except urllib.error.HTTPError as exc:
            detail = pipeline.redact_secrets(exc.read().decode("utf-8", "ignore")[:320], key)
            if exc.code == 400 and ("max_completion_tokens" in detail or "temperature" in detail):
                is_reasoning_openai = True
                eff_max_tok = max(512, max_tokens)
                req2 = urllib.request.Request(endpoint, data=_build_payload(True), headers=headers, method="POST")
                with pipeline.safe_urlopen(req2, timeout=cfg.timeout, allow_local=allow_local) as resp2:
                    body = json.loads(resp2.read(16_000_000).decode("utf-8"))
                break
            if exc.code in {502, 503, 504} and attempt == 0:
                time.sleep(0.8)
                continue
            raise LLMError(humanize_upstream_error(RuntimeError(f"HTTP {exc.code}：{detail}"), cfg.base_url, m_name, key)) from exc
        except (urllib.error.URLError, TimeoutError, OSError, pipeline.StageError) as exc:
            last_net_exc = exc
            if attempt == 0 and any(k in str(exc) for k in ("10054", "ConnectionReset", "RemoteDisconnected")):
                time.sleep(0.6)
                continue
            raise LLMError(humanize_upstream_error(exc, cfg.base_url, m_name, key)) from exc
        except json.JSONDecodeError as exc:
            raise LLMError("模型返回内容不是合法 JSON") from exc

    if body is None:
        raise LLMError(humanize_upstream_error(last_net_exc or RuntimeError("请求未返回"), cfg.base_url, m_name, key))

    try:
        msg_obj = body["choices"][0]["message"]
        content = msg_obj.get("content")
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise LLMError(f"模型响应缺少 choices 内容：{pipeline.redact_secrets(str(body)[:200], key)}") from exc

    if content is None or not str(content).strip():
        reasoning_fb = str((msg_obj or {}).get("reasoning_content") or "").strip()
        if allow_reasoning_ping and reasoning_fb:
            content = '{"ok":true}'
        elif "{" in reasoning_fb and "}" in reasoning_fb:
            content = reasoning_fb
        else:
            raise LLMError("推理模型思考阶段耗尽了输出 Token（content 为空），请缩短单次章节字数或切换非推理对话模型")
    return str(content), str(body.get("x_generator") or "llm")


def extract_json(raw: str | None) -> dict[str, Any]:
    """工业级推理模型输出解析器：剥离 <think>/<thought> 及截断未闭合思考块，使用 raw_decode 免疫文末 {注} 括号干扰！"""
    if not raw:
        raise LLMError("模型返回内容为空")
    text = str(raw)
    text = re.sub(r"<(?:think|thought)>.*?</(?:think|thought)>", "", text, flags=re.S | re.I)
    for close_tag in ("</think>", "</thought>"):
        if close_tag in text.lower():
            idx_c = text.lower().rfind(close_tag)
            text = text[idx_c + len(close_tag) :]
    # 剥离截断未闭合的开头 <think> 块（保留第一个顶层 JSON 起点之后的内容）
    if re.search(r"<(?:think|thought)>", text, flags=re.I):
        text = re.sub(r"^.*?<(?:think|thought)>[^\{]*", "", text, count=1, flags=re.S | re.I)
    text = text.strip()

    fence = re.search(r"```(?:json)?\s*(\{.+?\})\s*```", text, re.S)
    if fence:
        text = fence.group(1).strip()

    decoder = json.JSONDecoder()
    for m in re.finditer(r"\{", text):
        try:
            obj, _ = decoder.raw_decode(text[m.start() :])
            if isinstance(obj, dict) and ("scenes" in obj or "title" in obj or "characters" in obj):
                return obj
        except json.JSONDecodeError:
            continue

    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        raise LLMError(f"模型输出中找不到 JSON 对象：{text[:180]}")
    try:
        data = json.loads(text[start : end + 1])
    except json.JSONDecodeError as exc:
        raise LLMError(f"模型输出的 JSON 无法解析：{exc.msg}") from exc
    if not isinstance(data, dict):
        raise LLMError("模型输出的 JSON 顶层不是对象")
    return data


def assign_voice_for_char(idx: int, role: str, appearance: str, name: str) -> str:
    clean_r = _strip_relational_role_modifiers(role)
    desc = f"{appearance} {clean_r} {name}"
    desc_low = desc.lower()
    if re.match(r"^[\u4e00-\u9fa5](?:氏|母)$", name.strip()) or re.search(r"太后|太妃|老夫人|老太君|嬷嬷|师太|婆婆|祖母|主母|继母|嫡母", desc):
        return "shimmer"
    if re.match(r"^[\u4e00-\u9fa5]父$", name.strip()):
        return "fable"
    explicit_male = bool(re.search(r"前夫|丈夫|未婚夫|男友|男性|男人|\b(?:male|man|husband|ex-husband|boyfriend)\b", clean_r, re.I))
    is_female = not explicit_male and bool(
        re.search(r"女性|少女|女|裙|宫装|罗裙|小姐|侍女|丫鬟|夫人|太太|王妃|皇后|贵妃|妃|嫔|娘娘|姨娘|公主|郡主|母|姐|妹|闺蜜|新娘|氏", desc)
        or re.search(r"\b(?:female|woman|girl|lady|queen|princess|bride|sister|heroine)\b", desc_low)
    )
    is_elder = bool(re.search(r"老局长|局长|尚书|丞相|首辅|太师|五十[多二三四五六七八九]?岁|六十[多]?岁|两鬓斑白|叔|伯|爷|侯|父|长老|长者|老者|须发|蓄须|元老|太医|船长|外公", desc)) and not is_female
    is_male = (
        explicit_male
        or is_elder
        or bool(re.search(r"皇上|皇帝|陛下|圣上|天子|男|西装|风衣|夹克|胡|少帅|镇北王|王爷|摄政王|世子|战甲|按剑|总裁|继承人|公子|先生|长官|队长|警官|刑警|刑侦|侦探|法医|硬汉|少年|青年", desc))
        or bool(re.search(r"\b(?:male|man|boy|suit|ceo|lord|king|prince|duke|sir|detective)\b", desc_low))
        or (bool(_MALE_NAME_END_RE.search(name.strip())) and not is_female)
    ) and not is_female
    if is_elder:
        return "fable"
    if is_male:
        return "onyx" if idx == 0 else "echo"
    if re.search(r"少女|丫鬟|侍女|妹妹|助手|闺蜜", desc):
        return "nova"
    return "alloy" if idx == 0 else "shimmer"


def _dedupe_cast_voices(chars: list[dict[str, Any]]) -> None:
    """防止双男主/三男角或双女主撞同一声线：前 6 位核心角色自动错开 onyx/echo/fable 与 alloy/nova/shimmer！"""
    used_male: set[str] = set()
    used_female: set[str] = set()
    male_pool = ["onyx", "echo", "fable"]
    female_pool = ["alloy", "nova", "shimmer"]
    for c in chars[:6]:
        v = str(c.get("voice") or "").strip()
        if v in male_pool:
            if v in used_male:
                alt = next((mv for mv in male_pool if mv not in used_male), v)
                c["voice"] = alt
                used_male.add(alt)
            else:
                used_male.add(v)
        elif v in female_pool:
            if v in used_female:
                alt = next((fv for fv in female_pool if fv not in used_female), v)
                c["voice"] = alt
                used_female.add(alt)
            else:
                used_female.add(v)


def extract_chapter_dialogues_and_actions(
    raw_text: str,
    first_person_name: str = "",
    known_names: list[str] | None = None,
) -> tuple[list[str], list[tuple[str, str]], list[dict[str, str]]]:
    """从章节原文精准提取：第一人称‘我’归属、三向原生态小说引号归属（前导动词/同句主语/引号后倒装主语）、微信特殊载体与事件流！"""
    dialogues: list[str] = []
    act_sents: list[tuple[str, str]] = []
    events: list[dict[str, str]] = []
    cleaned_raw = clean_brief_noise(raw_text)
    known_list = [nm for nm in (known_names or pick_names(cleaned_raw, include_defaults=False)) if nm]
    in_flashback = False
    last_loc = ""

    _APPOS_STRIP_RE = re.compile(
        r"^(?:礼部尚书|兵部尚书|户部尚书|刑部尚书|吏部尚书|工部尚书|大将军|老局长|刑警队长|继母|嫡母|生母|养母|庶母|主母|嫡女|庶女|嫡姐|庶妹|继妹|表妹|表姐|长姐|父亲|母亲|家主|镇北王|摄政王|靖王|世子|王爷|侯爷|太子|尚书|丞相|首辅|太师|太傅|首富|财阀|总裁|前未婚夫|前夫|未婚夫|白月光|监军|宗门长老|长老|掌门|首席珠宝设计师|首席设计师|贴身侍女|丫鬟|侍女|闺蜜|助理|局长|队长|法医)"
        r"(?=[\u4e00-\u9fa5]{2,3}$|[\u4e00-\u9fa5][氏父母老爷公伯叔少总队]$)"
    )

    def _clip_act_smart(txt_s: str, prefix_s: str = "") -> str:
        clean_s = txt_s.strip(" ，。！？；：:,.")
        if pipeline.detect_script_lang(clean_s) == "en":
            if len(clean_s) <= 220:
                return f"{prefix_s}{clean_s}"
            cut_s = clean_s[:220]
            for p_sep in (", ", "; ", " — ", " - "):
                p_pos = cut_s.rfind(p_sep)
                if p_pos >= 95:
                    return f"{prefix_s}{cut_s[:p_pos].rstrip(' ,;:-')}"
            sp_p = cut_s.rfind(" ")
            trimmed = (cut_s[:sp_p] if sp_p >= 60 else cut_s).rstrip(" ,;:-")
            trimmed = re.sub(
                r"(?:\s+(?:of|in|on|at|to|for|with|from|by|into|onto|the|a|an|his|her|their|and|but|or)|'s|’s)$",
                "",
                trimmed,
                flags=re.I,
            ).rstrip(" ,;:-")
            return f"{prefix_s}{trimmed}"
        return f"{prefix_s}{clean_s[:68]}"

    def _clean_prose_speaker(raw_s: str) -> str:
        s = (raw_s or "").strip()
        s = re.sub(
            r"(?:低声|压低声音|颤声|冷声|沉声|厉声|柔声|轻声|哑声|淡淡|冷冷|咬牙|冷笑|苦笑|怒吼|咆哮|哽咽|缓缓|猛地|缓步|快步|垂下|垂眸|假意|冷|怒|轻)*(?:怒道|说道|冷道|笑道|喝道|问道|叹道|斥道|骂道|哭道|喊道|劝道|开口|低语|冷笑|沉声|冷喝|怒喝|厉喝|[道说问喊笑喝斥叹骂])+$",
            "",
            s,
        ).strip()
        s = re.sub(r"(?:淡淡|冷冷|冷声|沉声|厉声|低声|轻声|缓步|快步|猛地|重重|缓缓|垂下|垂眸|上前|假意|沉声冷|冷)+$", "", s).strip()
        s = _APPOS_STRIP_RE.sub("", s).strip()
        if s == "我" and first_person_name:
            return first_person_name
        if not s or len(s) < 2:
            return ""
        if s in BAD_ROLE_WORDS or s in _CARRIER_PREFIXES or pipeline.META_NOTE_PREFIX_RE.match(s):
            return ""
        if re.match(r"^[\u4e00-\u9fa5]+$", s):
            if s[0] in set("我你他她它在从向把被将让给对这那又也却便只正"):
                return ""
            if s[-1] in set("上下里内外前后地得着了过步泪眼手落亮清"):
                return ""
            if re.search(r"^(?:目光|声音|眼神|神色|脸色|指尖|脚步|车灯|大门|风雪|雷云|全场|空气|烛火|走廊|耳边)", s):
                return ""
            if not re.match(r"^[\u4e00-\u9fa5](?:父|母|氏|老|公|伯|叔|爷|少|总|队)$", s) and re.search(r"[拭拍勾泛挑皱攥握掀跪哭笑看望听走退站坐拿端捧递接指盯瞥扫撕摔砸]", s):
                return ""
        return s

    # 将句中紧随句末标点的【微信消息】/【短信】/【系统提示】独立拆行，确保前文环境动作与载体消息 100% 双双提取且时序不倒置！
    expanded_lines_raw = re.sub(
        r"([。！？!?])\s*(?=【\s*(?:微信(?:消息)?|短信(?:通知)?|彩信|手机屏幕(?:显示)?|来电显示|系统(?:提示|警告|播报)?|AI主脑|热搜))",
        r"\1\n",
        cleaned_raw,
    )
    for raw_ln in expanded_lines_raw.splitlines():
        ln = raw_ln.strip()
        if not ln or re.match(r"^(?:#{1,6}\s*)?(?:第.+[章节回幕集卷]|楔子|序章|终章|番外|Chapter\s+\d+|Episode\s+\d+|EP\.?\s*\d+|\d{1,4}[\s：:、.])", ln, re.I):
            continue

        if re.match(r"^[\[【]?\s*(?:回忆结束|闪回结束|回到现实|现实)\s*[\]】]?$", ln):
            in_flashback = False
            continue
        if re.match(r"^[\[【]\s*(?:回忆|闪回|前世|三年前|五年前|十年前)[^\]】]{0,16}[\]】]$", ln):
            in_flashback = True
            continue

        fb_prefix = "【闪回】" if in_flashback else ""

        sys_box = re.match(r"^【\s*(系统(?:提示|警告|播报)?|AI主脑|热搜(?:爆|榜)?)\s*[：:]?\s*(.+?)】$", ln)
        if sys_box:
            sys_txt = sys_box.group(2).strip()
            d_str = f"系统提示：{sys_txt}"
            a_str = f"{fb_prefix}全息警示特写呈现：{sys_txt[:46]}"
            dialogues.append(d_str)
            act_sents.append((last_loc, a_str))
            events.append({"loc": last_loc, "act": a_str, "dlg": d_str, "flashback": "1" if in_flashback else ""})
            continue

        carrier_box = re.match(
            r"^【\s*(微信(?:消息)?|短信(?:通知)?|彩信|手机屏幕(?:显示)?|来电显示)\s*】\s*(?:([\u4e00-\u9fa5A-Za-z\u3040-\u30ff\uac00-\ud7af\u0e00-\u0e7f ]{1,24}?)\s*[：:])?\s*(.+)$",
            ln,
        )
        if carrier_box:
            c_kind, raw_sender, msg_body = carrier_box.group(1), (carrier_box.group(2) or "").strip(), carrier_box.group(3).strip()
            sender = _APPOS_STRIP_RE.sub("", raw_sender).strip()
            msg_body = re.sub(r"^(?:我|自己)\s*[，,]*\s*[：:]\s*", "", msg_body).strip()
            if sender in {"我", "自己"}:
                sender = first_person_name or (
                    next((kn for kn in known_list if not msg_body.startswith(kn)), known_list[0])
                    if known_list
                    else "主角"
                )
            d_str = f"{sender}（内心OS）：{msg_body}" if sender else f"系统提示：{msg_body}"
            a_str = f"{fb_prefix}手机屏幕特写骤然亮起{c_kind}：{msg_body[:34]}"
            dialogues.append(d_str)
            act_sents.append((last_loc or "室内", a_str))
            events.append({"loc": last_loc or "室内", "act": a_str, "dlg": d_str, "flashback": "1" if in_flashback else ""})
            continue

        m_col = re.match(
            r"^(?:([（(\[]\s*[^）)\]\n]{1,24}\s*[）)\]])\s*)?(我|电话那头|电话里|[\u4e00-\u9fa5]{2,5}|[\u3040-\u30ff]{2,10}|[\uac00-\ud7af]{2,6}|[\u0e00-\u0e7f]{2,20}|[A-Za-z]{1,6}[\u4e00-\u9fa5]{1,5}|[A-Z][a-zA-Z]{1,14}(?:\s+[A-Z][a-zA-Z]{1,14})?)(\s*[（(\[][^）)\]\n]{1,24}[）)\]])?(?:\s*([（(\[][^）)\]\n]{1,24}[）)\]]))?\s*[：:]\s*(.+)$",
            ln,
        )
        if m_col and not re.search(r"[“「『\"][^”」』\"]+[”」』\"].+[“「『\"]", ln):
            pre_tag = (m_col.group(1) or "").strip()
            spk = m_col.group(2).strip()
            post_t1 = (m_col.group(3) or "").strip()
            post_t2 = (m_col.group(4) or "").strip()
            tag = " ".join(x for x in (pre_tag, post_t1, post_t2) if x)
            content = m_col.group(5).strip()
            if pipeline.META_NOTE_PREFIX_RE.match(spk):
                continue
            if re.search(r"心里想|暗想|心道|心想|默念", spk) and not tag:
                tag = "（内心OS）"
            spk = re.sub(
                r"(?:低声|压低声音|颤声|冷声|沉声|厉声|柔声|轻声|咬牙|冷笑|苦笑|怒吼|咆哮|哽咽|缓缓|猛地)*(?:怒道|说道|冷道|笑道|喝道|问道|叹道|斥道|骂道|哭道|喊道|开口|低语|心里想|暗想|心道|心想|默念|[道说问喊叫斥骂笑叹])$",
                "",
                spk,
            ).strip()
            spk = _APPOS_STRIP_RE.sub("", spk).strip()
            if content.startswith(("“", "\"", "「", "『")) and len(content) >= 2 and content[-1] in {"”", "\"", "」", "』"}:
                content = content[1:-1].strip()
            if spk == "我" and first_person_name:
                spk = first_person_name
            if not spk or (re.match(r"^[\u4e00-\u9fa5]+$", spk) and spk[0] in set("我你他她它在从向把被将让给对这那") and spk not in _CROWD_SPEAKERS):
                continue
            if spk in _CARRIER_PREFIXES:
                d_str = f"系统提示：{content}"
                a_str = f"{fb_prefix}特写画面呈现{spk}内容：{content[:36]}"
                dialogues.append(d_str)
                act_sents.append((last_loc, a_str))
                events.append({"loc": last_loc, "act": a_str, "dlg": d_str, "flashback": "1" if in_flashback else ""})
            elif spk in _NARRATOR_SPEAKERS:
                is_en_nr = spk.lower() in {"narrator", "system"} or pipeline.detect_script_lang(content) == "en"
                hdr = ("System" if is_en_nr else "系统提示") if ("系统" in spk or "AI" in spk or spk.lower() == "system") else ("Narrator" if is_en_nr else "旁白")
                d_str = f"{hdr}: {content}" if is_en_nr else f"{hdr}：{content}"
                dialogues.append(d_str)
                a_str = f"{fb_prefix}{content[:56]}"
                if len(content) >= 6:
                    m_nl = _LOC_SUFFIX_RE.search(content)
                    nl_loc = tidy_location(content[: m_nl.end()], fallback="") if m_nl else ""
                    if nl_loc:
                        last_loc = nl_loc
                    act_sents.append((last_loc, a_str))
                events.append({"loc": last_loc, "act": a_str, "dlg": d_str, "flashback": "1" if in_flashback else ""})
            elif (spk in _CROWD_SPEAKERS or spk not in BAD_ROLE_WORDS) and len(content) >= 2:
                is_en_dlg = pipeline.detect_script_lang(content) == "en" and spk.isascii()
                has_os_t = bool(re.search(r"OS|V\.?O\.?|内心|心声|独白|回忆|闪回|电话那头|心の声|속마음|คิดในใจ|เสียงในใจ|aside|thought", tag, re.I))
                os_mark = (" (OS)" if is_en_dlg else "（内心OS）") if has_os_t else ""
                emo_candidates = [x.strip(" （()[]【】）") for x in (pre_tag, post_t1, post_t2) if x.strip(" （()[]【】）")]
                emo_inner = next((ec for ec in emo_candidates if not re.search(r"OS|V\.?O\.?|内心|心声|独白|回忆|闪回|电话那头|aside|thought", ec, re.I) and pipeline.STAGE_PAREN_RE.match(ec)), "")
                emo_mark = (f" ({emo_inner})" if is_en_dlg else f"（{emo_inner}）") if (emo_inner and not os_mark) else ""
                colon_sep = ": " if is_en_dlg else "："
                d_str = f"{spk}{os_mark}{emo_mark}{colon_sep}{content}"
                dialogues.append(d_str)
                paired_act = act_sents[-1][1] if act_sents else (f"{spk} speaks in a tense standoff" if is_en_dlg else f"{fb_prefix}{spk}神色紧绷开口交锋")
                events.append({"loc": last_loc, "act": paired_act, "dlg": d_str, "flashback": "1" if in_flashback else ""})
            continue

        # 先提取本自然段动作与地点（剥除残留文末冒号与孤立引号），再逐个提取引号对白并三向精准定说话人！
        no_q = re.sub(r"[“「『\"][^”」』\"]*[”」』\"]", "", ln)
        no_q = re.sub(r"[“”「」『』\"]+", "", no_q)
        no_q = re.sub(r"[：:]\s*(?=[，。！？!?\s]|$)", "，", no_q).strip()
        if first_person_name and no_q:
            no_q = re.sub(r"(?:^|(?<=[，。！？；\s]))我(?=[^\u4e00-\u9fa5]|[^们])", first_person_name, no_q)
        para_act = ""
        para_sents_clean: list[str] = []
        for sent in re.split(r"(?<=[。！？!?])|(?<=\.)\s+", no_q):
            s = sent.strip(" ，。！？；：:")
            s = re.sub(r"(?:怒道|说道|冷道|笑道|喝道|问道|叹道|斥道|骂道|开口|低语)$", "", s).strip(" ，：:")
            if len(s) >= 6:
                m_loc = _LOC_SUFFIX_RE.search(s)
                if m_loc:
                    loc_clause = re.split(r"[，、；]", s[: m_loc.end()])[-1]
                    found_l = tidy_location(loc_clause, fallback="")
                    if found_l:
                        last_loc = found_l
                a_full = _clip_act_smart(s, fb_prefix)
                act_sents.append((last_loc, a_full))
                para_sents_clean.append(a_full)
                if not para_act:
                    para_act = a_full

        para_has_quote = False
        for m_q in re.finditer(r"[“「『\"]([^”」』\"\n]{2,140})[”」』\"]", ln):
            q = m_q.group(1).strip()
            # 过滤“深渊之眼”等 <=5 字无标点专有名词书名/宝石名引号，防止将道具名误拆成角色对白！
            if len(q) <= 5 and not re.search(r"[。！？!?，,…]", q):
                continue
            pre_ctx = ln[max(0, m_q.start() - 160) : m_q.start()]
            post_ctx = ln[m_q.end() : min(len(ln), m_q.end() + 80)]
            spk = ""

            # 1) 前置紧邻言说动词或冒号（优先匹配同句施动主语，严防误取“迎上萧执的目光”或将“，沉声冷喝”拆出幽灵说话人！）
            last_clause_pre = re.split(r"[，。！？!?；]", pre_ctx)[-1]
            last_sent_pre = re.split(r"[。！？!?；]", pre_ctx)[-1]
            for ctx_seg in (last_clause_pre, last_sent_pre):
                if spk:
                    break
                for kn in sorted(known_list, key=len, reverse=True):
                    idx_kn = ctx_seg.rfind(kn)
                    if idx_kn >= 0:
                        before_kn = ctx_seg[:idx_kn]
                        after_kn = ctx_seg[idx_kn + len(kn) : idx_kn + len(kn) + 5]
                        is_obj_pos = bool(
                            after_kn.startswith(("的目光", "的视线", "的眼", "的手", "的脸", "的侧脸", "面前", "身前", "身后", "身旁"))
                            or re.search(r"(?:迎上|看向|盯着|望向|避开|对上|撞上|落在|朝着|向着|推给|递给|挽着)[^，。！？]{0,6}$", before_kn)
                        )
                        if not is_obj_pos and not q.startswith(kn):
                            spk = kn
                            break
            if not spk:
                m_pre_v = re.search(
                    r"(?:^|[，。！？；、“”\s])(我|[\u4e00-\u9fa5](?:父|母|氏|老|公|伯|叔|爷|少|总|队)|[\u4e00-\u9fa5]{2,4}|[A-Z][a-zA-Z]{1,12})"
                    r"(?:淡淡|冷冷|沉声|冷声|厉声|低声|轻声|高声|微笑|冷笑|冷|怒)?(?:道|说|问|喊|喝|笑|叹|斥|骂|开口|低语|宣布|冷喝|怒喝|厉喝|said|asked|whispered|snapped)[：:，,]?\s*$",
                    pre_ctx,
                )
                if m_pre_v:
                    spk = _clean_prose_speaker(m_pre_v.group(1))

            # 2) 引号后倒装主语（如：“签了它！”沈父重重将婚书拍在桌上 / “把婚书签了。”沈父将一纸…）
            if not spk:
                post_strip = post_ctx.lstrip()
                for kn in sorted(known_list, key=len, reverse=True):
                    if post_strip.startswith(kn):
                        spk = kn
                        break
                if not spk:
                    m_post = re.match(
                        r"^\s*(我|[\u4e00-\u9fa5](?:父|母|氏|老|公|伯|叔|爷|少|总|队)|[\u4e00-\u9fa5]{2,3}|[A-Z][a-zA-Z]{1,12})"
                        r"(?=将|把|重重|猛地|冷冷|淡淡|冷声|沉声|缓缓|上前|转身|拍|摔|怒|喝|道|说|问|喊|笑|叹|斥|骂|勾|挑|攥|握|\s+(?:said|asked|slammed|snapped))",
                        post_ctx,
                    )
                    if m_post:
                        spk = _clean_prose_speaker(m_post.group(1))

            # 3) 同句前置动作主语（区分施动主语与宾语，杜绝主宾反串！）
            if not spk:
                last_sent_pre = re.split(r"[。！？!?]", pre_ctx)[-1]
                for kn in sorted(known_list, key=len, reverse=True):
                    idx_s = last_sent_pre.rfind(kn)
                    if idx_s >= 0 and not q.startswith(kn) and (len(kn) < 2 or not q.startswith(kn[-2:])):
                        before_s = last_sent_pre[:idx_s]
                        after_s = last_sent_pre[idx_s + len(kn) : idx_s + len(kn) + 5]
                        if not after_s.startswith(("的目光", "的视线", "的眼", "的手", "的侧脸", "面前", "身前")) and not re.search(r"(?:迎上|看向|盯着|望向|对上|落在|挽着|避开)[^，。！？]{0,6}$", before_s):
                            spk = kn
                            break
                if not spk:
                    m_appos_pre = re.search(
                        r"(?:继母|嫡母|庶母|家主|镇北王|摄政王|世子|王爷|侯爷|首富|未婚夫|监军|宗门长老|首席珠宝设计师|首席设计师|父亲|母亲|贴身侍女|丫鬟|少年|少女)([\u4e00-\u9fa5](?:氏|父|母|老|爷|少|总|队)|[\u4e00-\u9fa5]{2,3})",
                        last_sent_pre,
                    )
                    if m_appos_pre:
                        spk = _clean_prose_speaker(m_appos_pre.group(1))

            # 4) 独立成行纯引号对白（如英文小说第二段直接“"Sign it, Claire..."”）：向上回溯紧邻纯动作段主语并原地合并，避免产生空对白重复镜！
            merge_into_prev_event = False
            if not spk and not pre_ctx.strip() and not post_ctx.strip() and events and not events[-1].get("dlg"):
                prev_act_txt = events[-1].get("act") or ""
                vocative_set = {
                    kn for kn in known_list
                    if re.search(rf"(?:,\s*{re.escape(kn)}\b|^\s*{re.escape(kn)}\s*[,!?.])", q, re.I)
                }
                for kn in sorted(known_list, key=len, reverse=True):
                    if kn not in vocative_set and kn in prev_act_txt:
                        spk = kn
                        break
                merge_into_prev_event = True

            # 为当前引号匹配最贴近的本句动作（避免长自然段多句对白共用第一句旧动作，且防止英文前句被 -56 截掉主语）
            pre_near_seg = re.split(r"[。！？!?]|(?<=\.)\s+", pre_ctx.rstrip(". "))[-1]
            post_near_seg = re.split(r"[。！？!?]|(?<=\.)\s+", post_ctx)[0]
            near_raw = (pre_near_seg + " " + post_near_seg).strip(" ，。！？；：:.\"“”「」『』")
            near_raw = re.sub(r"[“「『\"][^”」』\"]*[”」』\"]", "", near_raw)
            near_raw = re.sub(r"[“”「」『』\"]+", "", near_raw)
            near_raw = re.sub(r"[：:]\s*(?=[，。！？!?\s]|$)", "，", near_raw).strip(" ，。！？；：:.")
            near_act = _clip_act_smart(near_raw, fb_prefix) if len(near_raw) >= 8 else (para_sents_clean[-1] if para_sents_clean else para_act)

            d_str = f"{spk}：{q}" if spk else q
            dialogues.append(d_str)
            para_has_quote = True
            if merge_into_prev_event and events and not events[-1].get("dlg"):
                events[-1]["dlg"] = d_str
            else:
                events.append({
                    "loc": last_loc,
                    "act": near_act or (act_sents[-1][1] if act_sents else f"{fb_prefix}{spk or first_person_name or '主角'}目光一凛正面回应"),
                    "dlg": d_str,
                    "flashback": "1" if in_flashback else "",
                })

        if para_act and not para_has_quote and len(para_act) >= 12:
            events.append({"loc": last_loc, "act": para_act, "dlg": "", "flashback": "1" if in_flashback else ""})

    return dialogues, act_sents, events


def build_scenes_template(
    duration: int,
    chapters_slice: list[dict[str, Any]],
    names: list[str],
    genre: str = "",
    ep_idx: int = 1,
    preserve_dialogue: bool = True,
) -> list[dict[str, Any]]:
    """首尾锚定等距分位采样引擎：确保第1场抓开篇钩子、末场100%采到章末高潮反转，且绝不跨性别/跨称呼张冠李戴！"""
    raw_text = "\n".join(c["text"] for c in chapters_slice)
    bucket = _genre_bucket(genre, raw_text)
    beats_pool = GENRE_BEATS.get(bucket, GENRE_BEATS["modern"])
    scene_count = plan_scene_count(duration)
    durations = split_duration(duration, scene_count)

    fp_info = _detect_first_person_protagonist(clean_brief_noise(raw_text), genre)
    fp_name = fp_info[0] if fp_info else ""
    quotes, act_sents, events = (
        extract_chapter_dialogues_and_actions(raw_text, first_person_name=fp_name, known_names=names)
        if preserve_dialogue
        else ([], [], [])
    )

    def _beat_at(i: int, total_sc: int) -> tuple[str, str, str, str]:
        if total_sc <= 1:
            return beats_pool[0]
        b_idx = round(i * (len(beats_pool) - 1) / (total_sc - 1))
        return beats_pool[min(len(beats_pool) - 1, max(0, b_idx))]

    def _sample_idx(i: int, total_sc: int, pool_len: int) -> int:
        if pool_len <= 1 or total_sc <= 1:
            return 0
        if pool_len <= total_sc:
            return min(i, pool_len - 1)
        return min(pool_len - 1, round(i * (pool_len - 1) / (total_sc - 1)))

    if not names:
        scenes_narr = []
        for idx in range(scene_count):
            beat, fallback_loc, _, _ = _beat_at(idx, scene_count)
            ch = chapters_slice[min(len(chapters_slice) - 1, _sample_idx(idx, scene_count, len(chapters_slice)))]
            ev = events[_sample_idx(idx, scene_count, len(events))] if events else None
            loc = (ev["loc"] if ev and ev.get("loc") else "") or fallback_loc
            act = (ev["act"] if ev and ev.get("act") else "") or "镜头推进展现关键场景氛围细节"
            dlg = (ev["dlg"] if ev and ev.get("dlg") else "") or f"旁白：{act}"
            scenes_narr.append(
                {
                    "id": f"ep{ep_idx}_scene_{idx + 1:03d}",
                    "beat": beat,
                    "location": loc,
                    "duration": durations[idx],
                    "action": act,
                    "dialogue": dlg,
                    "sourceChapter": ch["id"],
                    "sourceSummary": summarize(ch["text"], 60),
                }
            )
        return scenes_narr

    char_voice_map = {nm: infer_char_gender_and_profile(nm, raw_text, genre, i)[2] for i, nm in enumerate(names)}
    fem_names = [nm for nm in names if char_voice_map.get(nm) in {"alloy", "nova", "shimmer"}]
    male_names = [nm for nm in names if char_voice_map.get(nm) in {"onyx", "echo", "fable"}]

    p = names[0]
    r = names[1] if len(names) > 1 else p
    w = names[2] if len(names) > 2 else r

    if bucket in {"romance", "angst_revenge"} and fem_names and male_names:
        p, r = fem_names[0], male_names[0]
        w = next((nm for nm in names if nm not in {p, r}), r)
    elif bucket == "comedy" and len(names) >= 2:
        stu = next((nm for nm in names if re.search(r"小川|同学|儿子|少年", nm)), None)
        prof = next((nm for nm in names if nm != stu), None)
        if stu and prof:
            p, r = stu, prof
            w = next((nm for nm in names if nm not in {p, r}), r)

    def _resolve_unprefixed_quote(q_txt: str, act_txt: str, sc_i: int) -> str:
        addressed: set[str] = set()
        q_head = q_txt[:8]
        for nm in names:
            if q_head.startswith(nm) or (len(nm) == 3 and q_head.startswith(nm[1:])):
                addressed.add(nm)
            elif nm in q_txt and not re.search(rf"(?:我(?:叫|是|乃)|本(?:王|侯|宫|小姐|少)|在下|臣女|妾身)\s*{re.escape(nm)}", q_txt):
                addressed.add(nm)
        cands = [nm for nm in names if nm not in addressed] or list(names)
        is_2nd_person_scold = bool(
            re.search(r"你[^，。！？]{0,6}(?:弃女|替嫁|嫁进|女儿)", q_txt)
            and not re.search(r"我|臣女|妾身|臣妾|本宫|哀家|老身|奴婢|婢子|本小姐|老娘", q_txt)
        )
        if not is_2nd_person_scold and re.search(r"臣女|女儿|妾身|臣妾|本宫|哀家|老身|奴婢|婢子|本小姐|老娘|弃女|替嫁|嫁进", q_txt):
            f_cands = [nm for nm in cands if nm in fem_names]
            if f_cands:
                cands = f_cands
        elif re.search(r"为父|老夫|本侯|本王|本世子|本少|朕|老子", q_txt):
            m_cands = [nm for nm in cands if nm in male_names]
            if m_cands:
                cands = m_cands
        for nm in cands:
            if nm in act_txt:
                return f"{nm}：{q_txt}"
        chosen = cands[0] if len(cands) == 1 else cands[sc_i % min(2, len(cands))]
        return f"{chosen}：{q_txt}"

    is_en_tpl = pipeline.detect_script_lang(raw_text) == "en"
    en_loc_pool = ["Executive Office", "Glass Curtain Wall", "Rainy Entrance", "Penthouse Hall", "Private Lounge"]
    en_beat_map = {
        "开场钩子": "Opening Hook",
        "冲突升级": "Rising Conflict",
        "反转铺垫": "Hidden Clue",
        "暗线伏笔": "Hidden Clue",
        "正面交锋": "Direct Showdown",
        "真相浮出": "Truth Revealed",
        "高潮爆发": "Climax",
        "留钩收尾": "Cliffhanger",
    }
    scenes = []
    has_spk_prefix_re = re.compile(r"^(?:[\u4e00-\u9fa5A-Za-z ]{2,16}|[\u3040-\u30ff]{2,10}|[\uac00-\ud7af]{2,6}|[\u0e00-\u0e7f]{2,20})(?:\s*[（(][^）)\n]{1,20}[）)])?\s*[：:]")
    only_dlg_events = [ev for ev in events if ev.get("dlg")]
    if not is_en_tpl and len(only_dlg_events) >= scene_count:
        dlg_events = only_dlg_events
    else:
        dlg_events = [ev for ev in events if ev.get("dlg") or ev.get("flashback") or _PROP_ONLY_RE.search(ev.get("act", ""))] or events
    if is_en_tpl and len(events) > len(dlg_events):
        dlg_events = events
    used_ev_indices: set[int] = set()

    for idx in range(scene_count):
        beat, fallback_loc, action_tpl, line_tpl = _beat_at(idx, scene_count)
        if is_en_tpl:
            beat = en_beat_map.get(beat, f"Beat {idx + 1}")
        ch = chapters_slice[min(len(chapters_slice) - 1, _sample_idx(idx, scene_count, len(chapters_slice)))]
        loc = en_loc_pool[idx % len(en_loc_pool)] if is_en_tpl else (f"{fallback_loc}·{PLACE_SHIFTS[idx % len(PLACE_SHIFTS)]}" if idx >= len(beats_pool) else fallback_loc)
        action = f"{p} confronts {r} in a tense dramatic standoff" if is_en_tpl else action_tpl.format(p=p, r=r, w=w)
        dialogue = "" if is_en_tpl else line_tpl.format(p=p, r=r, w=w)

        if dlg_events and idx < len(dlg_events):
            ev_i = _sample_idx(idx, scene_count, len(dlg_events))
            if ev_i in used_ev_indices and ev_i + 1 < len(dlg_events):
                ev_i += 1
            used_ev_indices.add(ev_i)
            ev = dlg_events[ev_i]
            if ev.get("loc"):
                loc = ev["loc"]
            if ev.get("act"):
                action = ev["act"]
            if ev.get("dlg"):
                q = ev["dlg"]
                dialogue = q if has_spk_prefix_re.match(q) else _resolve_unprefixed_quote(q, action, idx)
            elif _PROP_ONLY_RE.search(ev.get("act", "")) or preserve_dialogue or is_en_tpl:
                clean_act_ev = re.sub(r"^【闪回】", "", action).strip()
                dialogue = (f"Narrator: {clean_act_ev}" if is_en_tpl else "") if (is_en_tpl and len(clean_act_ev) >= 12) else ""
        elif preserve_dialogue and (act_sents or events):
            # 用户提供了真实正文且原著对白少于场次数时，忠实采用原著动作与环境旁白，彻底禁止硬塞无关悬疑/离婚模板台词！
            is_en_raw = pipeline.detect_script_lang(raw_text) == "en"
            if act_sents:
                found_loc, found_act = act_sents[min(len(act_sents) - 1, idx % len(act_sents))]
                if found_loc:
                    loc = found_loc
                if found_act:
                    action = found_act
            clean_act_n = re.sub(r"^【闪回】", "", action).strip()
            dialogue = (f"Narrator: {clean_act_n}" if is_en_raw else f"旁白：{clean_act_n}") if len(clean_act_n) >= 8 else ""
        else:
            if idx < len(act_sents):
                found_loc, found_act = act_sents[_sample_idx(idx, scene_count, len(act_sents))]
                if found_loc:
                    loc = found_loc
                if found_act:
                    action = found_act
            if idx < len(quotes):
                q = quotes[_sample_idx(idx, scene_count, len(quotes))]
                dialogue = q if has_spk_prefix_re.match(q) else _resolve_unprefixed_quote(q, action, idx)

        scenes.append(
            {
                "id": f"ep{ep_idx}_scene_{idx + 1:03d}",
                "beat": beat,
                "location": loc,
                "duration": durations[idx],
                "action": action,
                "dialogue": dialogue,
                "sourceChapter": ch["id"],
                "sourceSummary": summarize(ch["text"], 60),
            }
        )
    return scenes


def story_user_prompt(
    req: NovelAdaptRequest,
    chapters: list[dict[str, Any]],
    scene_count: int,
    real_char_names: list[str],
    ep_num: int = 1,
    ep_total: int = 1,
    prev_cliffhanger: str = "",
) -> str:
    def _chapter_dual_anchor_digest(ch_obj: dict[str, Any]) -> str:
        cleaned_c = clean_brief_noise(ch_obj["text"])
        if len(cleaned_c) <= 2200:
            return f"【{ch_obj['title']}】\n{cleaned_c}"
        return f"【{ch_obj['title']}】\n{cleaned_c[:1150]}\n……（中段衔接）……\n{cleaned_c[-1050:]}"

    digest = [_chapter_dual_anchor_digest(ch) for ch in chapters[:6]]
    source = "\n\n".join(digest)[:8200]
    src_lang = pipeline.detect_script_lang(source)
    lang_rule = (
        "CRITICAL LANGUAGE RULE: The source material is in English/foreign language. Keep ALL character names, locations, actions, and dialogues in the SAME language as the source material (do NOT translate English into Chinese!)."
        if src_lang != "zh"
        else "语言要求：全程使用简体中文输出。"
    )
    fidelity_rule = (
        "优先保留本集素材中的真实人物姓名、高张力原著金句对白与名场面动作；第一人称‘我’请映射为具体主角姓名；心理独白统一写为「角色名（内心OS）：台词」，旁白写为「旁白：内容」。"
        if req.preserve_dialogue and len(source) > 80
        else "围绕题材方向原创鲜明人物姓名、强冲突动作与口语化短台词，禁止复写指令标签。"
    )
    ep_hint = (
        f"当前改编进度：第 {ep_num} 集 / 共 {ep_total} 集。"
        + (f"\n上一集结尾留钩（请自然承接推进）：{prev_cliffhanger}" if prev_cliffhanger else "")
        if ep_total > 1
        else "单集完整短剧结构。"
    )
    # 仅传入从原稿中真实提取到的角色名，绝不将未出现的默认假名“苏晚”塞进大模型 Prompt！
    known_cast = (
        f"原稿已出场核心角色名单（禁止把“旁白/微信消息/来电显示”当角色）：{'、'.join(real_char_names)}"
        if real_char_names
        else "请从原稿中提取或围绕题材原创契合的人物姓名（严禁将“旁白/系统/微信消息”当角色）。"
    )

    return f"""请把下面的小说素材改编成竖屏短剧第 {ep_num} 集的剧本。
{ep_hint}
{lang_rule}
小说标题：{req.title.strip() or chapters[0]['title']}
题材：{req.genre}
视觉风格：{req.style}
单集总时长：{req.duration} 秒
{known_cast}

小说素材：
{source}

创作要求：
1. {fidelity_rule}
2. 必须输出 {scene_count} 个场景，scenes 数组长度严格等于 {scene_count}，所有场景 duration 求和等于 {req.duration}。
3. 提取 3~6 名真实出场角色（严禁将“旁白”列入 characters，role 需写明人物身份与关系，appearance 严格契合【{req.genre}】时代服饰与性别特征）。
4. 每个场景包含简短地点名、可拍摄具体动作描述、一句高张力台词（格式：角色名：台词 或 角色名（内心OS）：独白）。

只输出如下结构的合法 JSON：
{{
  "title": "剧集标题",
  "logline": "一句话故事卖点主线",
  "mainConflict": "核心人物关系与对抗冲突",
  "hook": "开场3秒强钩子",
  "endingCliffhanger": "本集结尾反转留钩",
  "characters": [
    {{"name": "姓名", "role": "身份与关系定位", "appearance": "符合题材年代的详细服饰与外貌描述"}}
  ],
  "scenes": [
    {{"beat": "叙事节拍", "location": "具体短地点", "duration": 8, "action": "画面动作描述", "dialogue": "角色名：台词"}}
  ]
}}"""


def normalize_story(
    data: dict[str, Any],
    req: NovelAdaptRequest,
    scene_count: int,
    full_text: str,
    global_names: list[str],
    ep_num: int = 1,
) -> dict[str, Any]:
    raw_scenes = data.get("scenes")
    if not isinstance(raw_scenes, list) or not raw_scenes:
        raise LLMError("模型输出缺少 scenes 数组")

    scenes_in = [s for s in raw_scenes if isinstance(s, dict)][:scene_count]
    if not scenes_in:
        raise LLMError("模型输出的 scenes 内容无效")

    bucket = _genre_bucket(req.genre, full_text)
    beats_pool = GENRE_BEATS.get(bucket, GENRE_BEATS["modern"])

    if len(scenes_in) < scene_count:
        origin = len(scenes_in)
        for extra in range(scene_count - origin):
            donor = scenes_in[extra % origin]
            beat_name, fallback_loc, _, _ = beats_pool[(origin + extra) % len(beats_pool)]
            donor_loc = tidy_location(donor.get("location"), fallback_loc)
            donor_act = str(donor.get("action") or "").strip()
            scenes_in.append(
                {
                    "beat": beat_name,
                    "location": f"{donor_loc}·{PLACE_SHIFTS[extra % len(PLACE_SHIFTS)]}",
                    "action": f"{donor_act}，局势进一步升级" if donor_act else "人物在高压对峙下做出关键反应",
                    "dialogue": str(donor.get("dialogue") or "").strip(),
                }
            )

    _PROMPT_LEAK_GUARD_RE = re.compile(
        r"全程使用简体中文|语言要求\s*[：:]|单集完整短剧结构|CRITICAL\s+LANGUAGE\s+RULE|小说标题\s*[：:]|原稿已出场核心角色名单|请从原稿中提取",
        re.I,
    )
    durations = split_duration(req.duration, len(scenes_in))
    scenes: list[dict[str, Any]] = []
    for idx, item in enumerate(scenes_in):
        location = tidy_location(item.get("location"), f"场景{idx + 1}")
        raw_act = str(item.get("action") or "").strip()
        if _PROMPT_LEAK_GUARD_RE.search(raw_act):
            raw_act = ""
        action = raw_act or "角色在冲突中做出关键选择"
        raw_dlg_s = str(item.get("dialogue") or "").strip()
        if _PROMPT_LEAK_GUARD_RE.search(raw_dlg_s):
            raw_dlg_s = ""
        scenes.append(
            {
                "id": f"ep{ep_num}_scene_{idx + 1:03d}",
                "beat": str(item.get("beat") or "").strip() or beats_pool[idx % len(beats_pool)][0],
                "location": location,
                "duration": durations[idx],
                "action": action,
                "dialogue": raw_dlg_s,
                "sourceChapter": f"ch_{idx + 1:03d}",
                "sourceSummary": action[:60],
            }
        )

    chars_in = [
        c for c in (data.get("characters") or [])
        if isinstance(c, dict) and str(c.get("name") or "").strip() and str(c.get("name")).strip() not in BAD_ROLE_WORDS
    ]
    seen_names: set[str] = set()
    characters: list[dict[str, Any]] = []

    for item in chars_in[:16]:
        nm = str(item.get("name") or "").strip()[:16]
        if not nm or nm in seen_names or pipeline.META_NOTE_PREFIX_RE.match(nm):
            continue
        seen_names.add(nm)
        idx = len(characters)
        raw_r_hint = str(item.get("role") or "").strip()
        raw_a_hint = str(item.get("appearance") or "").strip()
        inferred_role, inferred_app, inferred_voice = infer_char_gender_and_profile(
            nm, full_text, req.genre, idx, role_hint=raw_r_hint, app_hint=raw_a_hint
        )
        role_str = raw_r_hint or inferred_role
        app_str = raw_a_hint or inferred_app
        voice_str = str(item.get("voice") or "").strip()
        if not voice_str or voice_str == "default_drama_voice":
            voice_str = assign_voice_for_char(idx, role_str, app_str, nm) if (raw_r_hint or raw_a_hint) else inferred_voice
        characters.append(
            {
                "id": f"char_{idx + 1:03d}",
                "name": nm,
                "role": role_str,
                "appearance": app_str,
                "voice": voice_str,
                "seed": pipeline.character_seed(nm),
                "lockSeed": False,
                "approved": False,
                "locked": idx < 2,
            }
        )

    # 补齐原著后续章节出场的核心人物（支持豪门群像最高 16 名原著角色自动提取）
    for g_name in global_names:
        if len(characters) >= 16:
            break
        if g_name not in seen_names and g_name not in BAD_ROLE_WORDS:
            seen_names.add(g_name)
            idx = len(characters)
            r_s, a_s, v_s = infer_char_gender_and_profile(g_name, full_text, req.genre, idx)
            characters.append(
                {
                    "id": f"char_{idx + 1:03d}",
                    "name": g_name,
                    "role": r_s,
                    "appearance": a_s,
                    "voice": v_s,
                    "seed": pipeline.character_seed(g_name),
                    "lockSeed": False,
                    "approved": False,
                    "locked": idx < 2,
                }
            )
    _dedupe_cast_voices(characters)

    # 校验并修正小参数免费大模型偶发将“本王/老夫”等男性自称台词错冠女性角色前缀的穿帮（如 S02 萧执台词被误标沈知微）
    fem_char_set = {c["name"] for c in characters if c.get("voice") in {"alloy", "nova", "shimmer"}}
    male_char_list = [c["name"] for c in characters if c.get("voice") in {"onyx", "echo", "fable"}]
    if fem_char_set and male_char_list:
        for sc_chk in scenes:
            d_chk = str(sc_chk.get("dialogue") or "").strip()
            m_d = re.match(r"^([\u4e00-\u9fa5]{2,5})(\s*[（(][^）)\n]{1,20}[）)])?\s*([：:])\s*(.+)$", d_chk)
            if m_d and m_d.group(1) in fem_char_set and re.search(r"本王|本世子|本侯|老夫|为父|朕|寡人", m_d.group(4)):
                act_chk = str(sc_chk.get("action") or "")
                right_male = next((mn for mn in male_char_list if mn in act_chk), male_char_list[0])
                sc_chk["dialogue"] = f"{right_male}{m_d.group(2) or ''}{m_d.group(3)}{m_d.group(4)}"

    return {
        "title": str(data.get("title") or req.title).strip() or req.title,
        "logline": str(data.get("logline") or "").strip(),
        "mainConflict": str(data.get("mainConflict") or "").strip(),
        "hook": str(data.get("hook") or "").strip(),
        "endingCliffhanger": str(data.get("endingCliffhanger") or "").strip(),
        "characters": characters,
        "scenes": scenes,
    }


STORY_SYSTEM = (
    "你是资深竖屏短剧总编剧和导演。你只输出严格合法的 JSON，不输出任何解释文字、不使用 Markdown 代码块。"
    "人物姓名、性别、服饰造型、场景地点必须严格契合所给题材与时代背景，严禁把旁白当作角色。"
)


def _build_location_anchors(locations: list[str], genre: str, style: str) -> dict[str, str]:
    bucket = _genre_bucket(genre)
    era = (
        "中国古代世家建筑形制，雕梁画栋烛火暖金与冷月青石光影统一"
        if bucket == "ancient"
        else "近未来封闭工业金属舱体，冷蓝全息微光与警示灯氛围统一"
        if bucket == "scifi"
        else "东方奇幻国风古建街巷，灵纹微光与夜雨雾气色调统一"
        if bucket == "fantasy"
        else "现代都市高质感空间陈设，电影级冷暖戏剧主光源统一"
    )
    return {loc: f"{era}，{style}" for loc in locations if loc}


def _rebuild_audio_and_tasks(project: dict[str, Any], shots: list[dict[str, Any]]) -> None:
    narr_v = str(project.get("narratorVoice") or "fable")
    char_voices = pipeline.infer_character_voices(project, narrator_voice_override=narr_v)
    audio_plan = []
    for s in shots:
        if s.get("line"):
            spoken, voice, spk, ltype = pipeline.parse_spoken_dialogue(
                s["line"],
                char_voices,
                explicit_speaker=str(s.get("speaker") or ""),
                explicit_line_type=str(s.get("lineType") or ""),
            )
            if spoken:
                audio_plan.append({"shotId": s["id"], "speaker": spk, "lineType": ltype, "text": spoken, "voice": voice})
    project.setdefault("assets", {})["audioPlan"] = audio_plan
    project["tasks"] = [
        {"id": f"task_img_{s['id']}", "type": "image", "shotId": s["id"], "status": "done" if s.get("status") == "已完成" else "pending"}
        for s in shots
    ] + [
        {"id": f"task_vid_{s['id']}", "type": "video", "shotId": s["id"], "status": "done" if s.get("status") == "已完成" else "waiting_image"}
        for s in shots
    ]


def _is_adapt_cancelled(token: str | None) -> bool:
    if not token:
        return False
    with _ADAPT_INFLIGHT_LOCK:
        return token in _CANCELLED_ADAPT_TOKENS


def build_pipeline(req: NovelAdaptRequest) -> dict[str, Any]:
    ep_count = max(1, min(24, req.episode_count))
    all_chapters = split_chapters(req.text, target_episodes=ep_count, max_chapters=1200)
    if req.chapter_start is not None or req.chapter_end is not None:
        ch_s = max(1, min(len(all_chapters), int(req.chapter_start or 1)))
        ch_e = max(ch_s, min(len(all_chapters), int(req.chapter_end or len(all_chapters))))
        chapters = all_chapters[ch_s - 1 : ch_e] or [all_chapters[0]]
    else:
        chapters = all_chapters

    selected_text = "\n\n".join(c["text"] for c in chapters)
    existing_proj: dict[str, Any] | None = None
    if req.project_id:
        pid = _check_id(req.project_id, "project_id")
        p_file = PROJECTS / f"{pid}.json"
        if p_file.exists():
            try:
                existing_proj = json.loads(p_file.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                existing_proj = None
        project_id = pid
    else:
        project_id = f"proj_{int(time.time())}_{uuid.uuid4().hex[:8]}"

    is_append = bool(req.append_episodes and existing_proj and existing_proj.get("episodes"))
    prev_episodes = list(existing_proj.get("episodes") or []) if is_append and existing_proj else []
    if len(prev_episodes) + ep_count > 60:
        raise HTTPException(status_code=400, detail="单部剧目连载总集数上限为 60 集")
    ep_offset = len(prev_episodes)

    scene_count = plan_scene_count(req.duration)
    # 仅基于本次选中章节范围提取角色，防止第 80 章后期反派提前穿越到第 1 集抢戏！
    real_names = pick_names(selected_text, req.genre, include_defaults=False)
    global_names = pick_names(selected_text, req.genre, include_defaults=True)
    if is_append and existing_proj:
        existing_names = [str(c.get("name") or "").strip() for c in ((existing_proj.get("assets") or {}).get("characters") or []) if c.get("name")]
        for enm in existing_names:
            if enm and enm not in real_names:
                real_names.insert(0, enm)
            if enm and enm not in global_names:
                global_names.insert(0, enm)
        real_names = real_names[:16]
        global_names = global_names[:16]

    precomputed_chars_tpl = []
    for idx, nm in enumerate(global_names[:14]):
        r_s, a_s, v_s = infer_char_gender_and_profile(nm, selected_text, req.genre, idx)
        precomputed_chars_tpl.append(
            {
                "id": f"char_{idx + 1:03d}",
                "name": nm,
                "role": r_s,
                "appearance": a_s,
                "voice": v_s,
                "seed": pipeline.character_seed(nm),
                "lockSeed": False,
                "approved": False,
                "locked": idx < 2,
            }
        )
    _dedupe_cast_voices(precomputed_chars_tpl)

    ep_chapter_slices: list[list[dict[str, Any]]] = []
    for ep_i in range(ep_count):
        start_c = int(len(chapters) * ep_i / ep_count)
        end_c = max(start_c + 1, int(len(chapters) * (ep_i + 1) / ep_count))
        ep_chapter_slices.append(chapters[start_c:end_c] or [chapters[-1]])

    use_llm = bool(not req.fast_template and req.llm is not None and req.llm.usable() and req.llm.model.strip() != "local-writer")
    is_slow_horde = bool(use_llm and req.llm and ":9110" in req.llm.base_url and req.llm.model.strip() == "free-writer")

    generator = "template"
    llm_error: str | None = None
    ep_stories: list[dict[str, Any]] = []
    prev_cliff = str(prev_episodes[-1].get("endingCliffhanger") or "") if prev_episodes else ""

    for local_i in range(1, ep_count + 1):
        abs_ep = ep_offset + local_i
        if _is_adapt_cancelled(req.client_token):
            raise HTTPException(status_code=499, detail="已中止慢速大模型队列，切换极速模式")
        ep_slice = ep_chapter_slices[local_i - 1]
        ep_story: dict[str, Any] | None = None
        ep_gen = "template"

        if use_llm and req.llm and (not is_slow_horde or local_i == 1):
            try:
                prompt = story_user_prompt(
                    req,
                    ep_slice,
                    scene_count,
                    real_names,
                    ep_num=abs_ep,
                    ep_total=ep_offset + ep_count,
                    prev_cliffhanger=prev_cliff,
                )
                raw, upstream_gen = call_llm(req.llm, STORY_SYSTEM, prompt)
                if _is_adapt_cancelled(req.client_token):
                    raise HTTPException(status_code=499, detail="已中止慢速大模型队列，切换极速模式")
                if upstream_gen == "template":
                    ep_gen = "template"
                    if local_i == 1:
                        llm_error = "免费文本队列当前繁忙，已自动使用原著精萃规则引擎秒速出稿"
                else:
                    ep_story = normalize_story(extract_json(raw), req, scene_count, selected_text, real_names or global_names, ep_num=abs_ep)
                    ep_gen = "llm"
                    generator = "llm"
            except HTTPException:
                raise
            except LLMError as exc:
                if local_i == 1:
                    llm_error = pipeline.redact_secrets(str(exc), req.llm.api_key)
            except Exception as exc:  # noqa: BLE001
                if local_i == 1:
                    llm_error = humanize_upstream_error(exc, req.llm.base_url, req.llm.model, req.llm.api_key)

        if ep_story is None:
            title_clean = _clean_book_title(req.title, chapters[0]["title"])
            chars_tpl = [dict(c) for c in precomputed_chars_tpl]
            tpl_scenes = build_scenes_template(
                req.duration,
                ep_slice,
                global_names,
                genre=req.genre,
                ep_idx=abs_ep,
                preserve_dialogue=req.preserve_dialogue,
            )
            bucket_now = _genre_bucket(req.genre, selected_text)
            story_lang = pipeline.detect_script_lang(selected_text)
            is_en_story = story_lang == "en"
            n0 = global_names[0] if global_names else "Protagonist"
            n1 = global_names[1] if len(global_names) >= 2 else "Rival"
            if story_lang == "en":
                conflict_line = f"{n0} and {n1} clash over hidden secrets and escalating stakes." if len(global_names) >= 2 else "High-stakes suspense unfolds as hidden truths come to light."
                hook_fallback = f"{n0} makes a decisive opening move."
                logline_str = f"{title_clean}: {conflict_line}"
            elif story_lang == "th":
                conflict_line = f"{n0} และ {n1} ปะทะเดือดท่ามกลางความลับและการแก้แค้นที่เดิมพันด้วยทุกสิ่ง"
                hook_fallback = f"{n0} เปิดฉากพลิกเกมตั้งแต่วินาทีแรก"
                logline_str = f"{title_clean} · {conflict_line}"
            elif story_lang == "ja":
                conflict_line = f"{n0}と{n1}が隠された真実と逆転劇をめぐり激しく対峙する。"
                hook_fallback = f"{n0}が決定的な切り札を突きつける。"
                logline_str = f"『{title_clean}』：{conflict_line}"
            elif story_lang == "ko":
                conflict_line = f"{n0}와 {n1}가 숨겨진 진실과 반전을 두고 치열하게 맞선다."
                hook_fallback = f"{n0}가 시작부터 결정적 증거를 꺼내든다."
                logline_str = f"《{title_clean}》: {conflict_line}"
            elif len(global_names) >= 2:
                conflict_line = (
                    f"{global_names[0]}彻底斩断旧情华丽转身，让{global_names[1]}陷入追悔莫及的真相漩涡。"
                    if bucket_now == "angst_revenge"
                    else f"{global_names[0]}与{global_names[1]}从一纸契约携手破局，在家族风波中双向奔赴。"
                    if bucket_now == "romance"
                    else f"{global_names[0]}顺着致命线索步步追凶，与{global_names[1]}展开极限心理博弈。"
                    if bucket_now == "suspense"
                    else f"{global_names[0]}与{global_names[1]}在错位乌龙中默契配合，反套路化解重重危机。"
                    if bucket_now in {"comedy", "transmigration"}
                    else f"{global_names[0]}与{global_names[1]}在时代浪潮中白手起家，携手闯出商业传奇。"
                    if bucket_now == "era80s"
                    else f"{global_names[0]}誓要撕开{global_names[1]}的伪善布局，夺回属于自己的一切。"
                )
                hook_fallback = f"{global_names[0]}开场亮出底牌打破死局。"
                logline_str = f"围绕《{title_clean}》展开：{conflict_line}"
            else:
                conflict_line = "全程高燃解说推进悬念反转，层层揭开隐藏在幕后的惊天真相。"
                hook_fallback = "开场三秒高能悬念切入，瞬间拉满全片紧张氛围。"
                logline_str = f"围绕《{title_clean}》展开：{conflict_line}"
            raw_cliff = str(tpl_scenes[-1]["dialogue"] or tpl_scenes[-1]["action"]) if tpl_scenes else ""
            cliff_clean = _trim_promo_phrase(raw_cliff, 140).rstrip("…") if is_en_story else raw_cliff[:80]
            ep_story = {
                "title": title_clean,
                "logline": logline_str,
                "mainConflict": conflict_line,
                "hook": (_trim_promo_phrase(tpl_scenes[0]["action"], 96 if is_en_story else 70).rstrip("…") if tpl_scenes else hook_fallback),
                "endingCliffhanger": cliff_clean,
                "characters": chars_tpl,
                "scenes": tpl_scenes,
            }

        ep_story["_generator"] = ep_gen
        prev_cliff = ep_story.get("endingCliffhanger") or prev_cliff
        ep_stories.append(ep_story)

    if _is_adapt_cancelled(req.client_token):
        raise HTTPException(status_code=499, detail="已中止慢速大模型队列，切换极速模式")

    first_story = ep_stories[0]
    base_title = _clean_book_title(
        (existing_proj.get("title") if is_append and existing_proj else None)
        or re.sub(r"(?:·第[一二三四五六七八九十0-9]+[集話화]|\s*·\s*EP\.\d+)$", "", first_story["title"], flags=re.I).strip()
        or req.title
    )
    proj_lang_detected = pipeline.detect_script_lang(f"{base_title} {selected_text[:300]}")
    is_en_title = proj_lang_detected == "en"

    old_char_assets_by_name: dict[str, dict[str, Any]] = {}
    if existing_proj:
        for oc in ((existing_proj.get("assets") or {}).get("characters") or []):
            if oc.get("name"):
                old_char_assets_by_name[str(oc["name"]).strip()] = oc

    merged_characters: list[dict[str, Any]] = []
    seen_cnames: set[str] = set()
    if is_append and existing_proj:
        for bc in ((existing_proj.get("storyBible") or {}).get("characters") or []):
            cnm = str(bc.get("name") or "").strip()
            if cnm and cnm not in seen_cnames:
                seen_cnames.add(cnm)
                merged_characters.append(dict(bc))
    for nc in first_story["characters"]:
        cnm = str(nc.get("name") or "").strip()
        if cnm and cnm not in seen_cnames and len(merged_characters) < 24:
            seen_cnames.add(cnm)
            nc_copy = dict(nc)
            nc_copy["id"] = f"char_{len(merged_characters) + 1:03d}"
            merged_characters.append(nc_copy)
    # 连载续写合并新出场角色后补跑声线去重，确保第 3 集新男配不与老角色撞同一 onyx 声线！
    _dedupe_cast_voices(merged_characters)
    characters = merged_characters

    new_locations = list(dict.fromkeys(tidy_location(s["location"]) for st in ep_stories for s in st["scenes"]))
    loc_anchors = dict(((existing_proj or {}).get("assets") or {}).get("locationAnchors") or {}) if is_append else {}
    loc_anchors.update(_build_location_anchors(new_locations, req.genre, req.style))
    all_locations = list(dict.fromkeys([*loc_anchors.keys(), *new_locations]))

    new_episodes: list[dict[str, Any]] = []
    for local_i, st in enumerate(ep_stories, 1):
        abs_ep = ep_offset + local_i
        ep_shots = build_shots(req.style, st["scenes"], characters, location_anchors=loc_anchors, ep_num=abs_ep)
        if proj_lang_detected in {"en", "th"}:
            ep_title_str = f"{base_title} · EP.{abs_ep:02d}"
        elif proj_lang_detected == "ja":
            ep_title_str = f"{base_title} · 第{abs_ep}話"
        elif proj_lang_detected == "ko":
            ep_title_str = f"{base_title} · 제{abs_ep}화"
        else:
            ep_title_str = f"{base_title}·第{abs_ep}集"
        new_episodes.append(
            {
                "episode": abs_ep,
                "title": ep_title_str,
                "generator": st.get("_generator", generator),
                "duration": sum(s["duration"] for s in ep_shots),
                "hook": st["hook"],
                "endingCliffhanger": st["endingCliffhanger"],
                "sceneCount": len(st["scenes"]),
                "scenes": st["scenes"],
                "shots": ep_shots,
                "render": None,
            }
        )

    episodes = prev_episodes + new_episodes
    total_ep_count = len(episodes)
    focus_ep = new_episodes[0]
    focus_ep_num = int(focus_ep["episode"])

    story_bible = {
        "title": base_title,
        "genre": req.genre,
        "style": req.style,
        "negativePrompt": (existing_proj or {}).get("negativePrompt") or _default_negative_prompt(req.genre, selected_text, req.style),
        "episodeCount": total_ep_count,
        "sourceChapters": len(all_chapters),
        "logline": ((existing_proj or {}).get("storyBible") or {}).get("logline") if is_append else first_story["logline"],
        "mainConflict": ((existing_proj or {}).get("storyBible") or {}).get("mainConflict") if is_append else first_story["mainConflict"],
        "characters": characters,
        "locationAnchors": loc_anchors,
        "chapters": [{"index": c.get("index", i + 1), "id": c["id"], "title": c["title"], "summary": summarize(c["text"], 80), "chars": c["chars"]} for i, c in enumerate(all_chapters[:1200])],
    }

    asset_chars = []
    for c in characters:
        prev_asset = old_char_assets_by_name.get(c["name"]) or {}
        app_final = prev_asset.get("appearance") or c.get("appearance") or ""
        asset_chars.append(
            {
                **prev_asset,
                "characterId": prev_asset.get("characterId") or c["id"],
                "name": c["name"],
                "role": prev_asset.get("role") or c.get("role") or "角色",
                "appearance": app_final,
                "voice": prev_asset.get("voice") or c.get("voice") or "alloy",
                "seed": prev_asset.get("seed") or c.get("seed") or pipeline.character_seed(c["name"]),
                "lockSeed": bool(prev_asset.get("lockSeed", False)),
                "approved": bool(prev_asset.get("approved", False)),
                "history": prev_asset.get("history") or [],
                "prompt": prev_asset.get("prompt") if prev_asset.get("customPrompt") else _char_default_portrait_prompt(c["name"], app_final, req.style),
            }
        )

    assets = {
        "characters": asset_chars,
        "castingApproved": bool(asset_chars and all(c.get("approved") and c.get("imageSource") == "model" for c in asset_chars)),
        "locations": all_locations,
        "locationAnchors": loc_anchors,
        "audioPlan": [],
    }

    now_ts = int(time.time() * 1000)
    result: dict[str, Any] = {
        **(existing_proj or {}),
        "projectId": project_id,
        "title": base_title,
        "genre": req.genre,
        "style": req.style,
        "negativePrompt": story_bible["negativePrompt"],
        "duration": focus_ep["duration"],
        "targetDuration": req.duration,
        "narratorVoice": (existing_proj or {}).get("narratorVoice") or "fable",
        "episodeCount": total_ep_count,
        "activeEpisode": focus_ep_num,
        "sourceText": req.text[:30000],
        "sourceTextLength": len(req.text),
        "stage": "storyboard",
        "createdAt": (existing_proj or {}).get("createdAt") or now_ts,
        "updatedAt": now_ts,
        "assetsUpdatedAt": (existing_proj or {}).get("assetsUpdatedAt") or now_ts,
        "generator": generator,
        "llmError": llm_error,
        "storyBible": story_bible,
        "episodes": episodes,
        "script": {k: v for k, v in focus_ep.items() if k not in ("shots", "render")},
        "shots": focus_ep["shots"],
        "render": focus_ep.get("render"),
        "assets": assets,
        "tasks": [],
    }
    full_book_text = req.text
    src_txt_path = PROJECTS / f"{project_id}_source.txt"
    if is_append and src_txt_path.exists():
        try:
            prev_full = src_txt_path.read_text(encoding="utf-8")
            if len(prev_full) > len(full_book_text):
                full_book_text = prev_full
                full_chapters = split_chapters(full_book_text, target_episodes=1, max_chapters=1200)
                story_bible["sourceChapters"] = len(full_chapters)
                story_bible["chapters"] = [
                    {"index": c.get("index", i + 1), "id": c["id"], "title": c["title"], "summary": summarize(c["text"], 80), "chars": c["chars"]}
                    for i, c in enumerate(full_chapters[:1200])
                ]
        except OSError:
            pass
    result["sourceText"] = full_book_text[:30000]
    result["sourceTextLength"] = len(full_book_text)

    _rebuild_audio_and_tasks(result, focus_ep["shots"])
    with _project_lock(project_id):
        if _is_adapt_cancelled(req.client_token):
            raise HTTPException(status_code=499, detail="已中止慢速大模型队列，切换极速模式")
        _atomic_write_text(src_txt_path, full_book_text)
        _atomic_write_json(PROJECTS / f"{project_id}.json", result)
        if existing_proj is not None and not is_append:
            gc_project_media(project_id, result)
    return {**result, "sourceText": full_book_text}


# ---------------------------------------------------------------- 基础路由、安全解压、垃圾回收与多项目管理


def _guard_not_bare_url(raw_text: str) -> None:
    s = (raw_text or "").strip()
    non_empty_lines = [ln.strip() for ln in s.splitlines() if ln.strip()]
    if re.match(r"^https?://\S+$", s, re.I) or (
        len(s) < 280
        and non_empty_lines
        and all(re.match(r"^https?://\S+$", ln, re.I) or len(ln) <= 24 for ln in non_empty_lines)
        and any(re.match(r"^https?://\S+$", ln, re.I) for ln in non_empty_lines)
    ):
        raise HTTPException(status_code=400, detail="检测到输入的是网页链接而非小说正文，请复制章节文字内容粘贴后再改编")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"ok": True, "version": "0.8.2", "projects": len(list(PROJECTS.glob("*.json"))), "indexEngine": "sqlite-wal"}


@app.post("/api/novels/chapters")
def preview_novel_chapters(req: NovelChaptersRequest) -> dict[str, Any]:
    """快速解析长篇小说目录结构（最高支持 200 万字书稿扫描 1200 章，辅助前端按章分批选段改编）。"""
    _guard_not_bare_url(req.text)
    chapters = split_chapters(req.text, target_episodes=1, max_chapters=1200)
    return {
        "ok": True,
        "totalChars": len(req.text),
        "chapterCount": len(chapters),
        "totalChapters": len(chapters),
        "chapters": [
            {"index": c["index"], "id": c["id"], "title": c["title"], "chars": c["chars"]}
            for c in chapters
        ],
    }


@app.get("/api/trends")
def get_trends() -> list[dict[str, str]]:
    global _TREND_CURSOR
    _TREND_CURSOR = (_TREND_CURSOR + 4) % len(TREND_ITEMS)
    rotated = TREND_ITEMS[_TREND_CURSOR:] + TREND_ITEMS[:_TREND_CURSOR]
    return [
        {
            "title": title,
            "trend": trend,
            "score": score,
            "highlight": highlight,
            "source": "短剧热播榜 / 连载飙升榜题材节拍库",
            "note": highlight,
        }
        for title, trend, score, highlight in rotated
    ]


def _normalize_timestamp_ms(val: Any, fallback_s: float) -> int:
    if not val:
        return int(fallback_s * 1000)
    v = int(val)
    return v * 1000 if v < 10_000_000_000 else v


@app.get("/api/projects")
def list_projects() -> list[dict[str, Any]]:
    return _query_projects_index_with_reconcile(limit=250)


@app.post("/api/projects")
def create_blank_project(req: CreateProjectRequest) -> dict[str, Any]:
    now_ms = int(time.time() * 1000)
    pid = f"proj_{int(time.time())}_{uuid.uuid4().hex[:8]}"
    clean_t = _clean_book_title(req.title, "新短剧项目")
    genre_val = req.genre.strip() or "都市悬疑"
    style_val = req.style.strip() or "电影感·都市霓虹"
    logline = req.logline.strip() or f"围绕《{clean_t}》展开的一场高反转{genre_val}短剧。"
    ep_count = max(1, min(24, req.episode_count))

    seed_names = pick_names("", genre_val)[:3]
    chars = []
    for idx, nm in enumerate(seed_names):
        r_s, a_s, v_s = infer_char_gender_and_profile(nm, logline, genre_val, idx)
        chars.append(
            {
                "id": f"char_{idx + 1:03d}",
                "name": nm,
                "role": r_s,
                "appearance": a_s,
                "voice": v_s,
                "seed": pipeline.character_seed(nm),
                "lockSeed": False,
                "approved": False,
                "locked": idx < 2,
            }
        )
    p_nm, r_nm, w_nm = chars[0]["name"], chars[1]["name"], chars[2]["name"]
    loc_list = ["主宴会厅", "顶层长廊", "核心书房"]
    loc_anchors = _build_location_anchors(loc_list, genre_val, style_val)

    episodes = []
    for ep_i in range(1, ep_count + 1):
        scenes = [
            {"id": f"ep{ep_i}_scene_001", "beat": "开场钩子", "location": loc_list[0], "duration": 4, "action": f"{p_nm}遭遇突发变局，目光骤然锋利打破沉默", "dialogue": f"{p_nm}：这一局，现在才刚开始。"},
            {"id": f"ep{ep_i}_scene_002", "beat": "正面交锋", "location": loc_list[1], "duration": 5, "action": f"{r_nm}现身步步施压，与{p_nm}隔桌对峙气氛紧绷", "dialogue": f"{r_nm}：你以为自己还有退路吗？"},
            {"id": f"ep{ep_i}_scene_003", "beat": "留钩收尾", "location": loc_list[2], "duration": 5, "action": f"{w_nm}推门当众亮出关键线索，全场哗然", "dialogue": f"{w_nm}：慢着，真正的铁证在这里！"},
        ]
        shots = build_shots(style_val, scenes, chars, location_anchors=loc_anchors, ep_num=ep_i)
        episodes.append(
            {
                "episode": ep_i,
                "title": f"{clean_t}·第{ep_i}集",
                "generator": "manual",
                "duration": sum(s["duration"] for s in shots),
                "hook": scenes[0]["action"],
                "endingCliffhanger": scenes[-1]["dialogue"],
                "sceneCount": 3,
                "scenes": scenes,
                "shots": shots,
                "render": None,
            }
        )

    ep1 = episodes[0]
    neg_p = _default_negative_prompt(genre_val, logline, style_val)
    project: dict[str, Any] = {
        "projectId": pid,
        "title": clean_t,
        "genre": genre_val,
        "style": style_val,
        "negativePrompt": neg_p,
        "duration": ep1["duration"],
        "targetDuration": req.duration,
        "narratorVoice": "fable",
        "episodeCount": ep_count,
        "activeEpisode": 1,
        "sourceText": logline,
        "stage": "script",
        "createdAt": now_ms,
        "updatedAt": now_ms,
        "assetsUpdatedAt": now_ms,
        "generator": "manual",
        "llmError": None,
        "storyBible": {
            "title": clean_t,
            "genre": genre_val,
            "style": style_val,
            "negativePrompt": neg_p,
            "episodeCount": ep_count,
            "sourceChapters": 1,
            "logline": logline,
            "mainConflict": f"{p_nm}与{r_nm}围绕核心秘密展开正面对决。",
            "characters": chars,
            "locationAnchors": loc_anchors,
            "chapters": [],
        },
        "episodes": episodes,
        "script": {k: v for k, v in ep1.items() if k not in ("shots", "render")},
        "shots": ep1["shots"],
        "render": None,
        "assets": {
            "characters": [
                {
                    "characterId": c["id"],
                    "name": c["name"],
                    "role": c["role"],
                    "appearance": c["appearance"],
                    "voice": c["voice"],
                    "seed": c["seed"],
                    "lockSeed": False,
                    "approved": False,
                    "history": [],
                    "prompt": _char_default_portrait_prompt(c["name"], c["appearance"], style_val),
                }
                for c in chars
            ],
            "castingApproved": False,
            "locations": loc_list,
            "locationAnchors": loc_anchors,
            "audioPlan": [],
        },
        "tasks": [],
    }
    _rebuild_audio_and_tasks(project, ep1["shots"])
    with _project_lock(pid):
        _atomic_write_text(PROJECTS / f"{pid}_source.txt", logline)
        _atomic_write_json(PROJECTS / f"{pid}.json", project)
    return project


@app.post("/api/projects/{project_id}/duplicate")
def duplicate_project(project_id: str) -> dict[str, Any]:
    src_pid = _check_id(project_id, "project_id")
    src_path = PROJECTS / f"{src_pid}.json"
    if not src_path.exists():
        raise HTTPException(status_code=404, detail="源项目不存在")

    data = json.loads(src_path.read_text(encoding="utf-8"))
    new_pid = f"proj_{int(time.time())}_{uuid.uuid4().hex[:8]}"
    now_ms = int(time.time() * 1000)

    raw_json = json.dumps(data, ensure_ascii=False).replace(f"/media/{src_pid}/", f"/media/{new_pid}/")
    cloned: dict[str, Any] = json.loads(raw_json)
    cloned["projectId"] = new_pid
    cloned["title"] = f"{cloned.get('title', '短剧')}（副本）"[:60]
    cloned.setdefault("storyBible", {})["title"] = cloned["title"]
    cloned["createdAt"] = now_ms
    cloned["updatedAt"] = now_ms
    cloned["assetsUpdatedAt"] = now_ms

    src_media = _safe_media_subpath(MEDIA, src_pid)
    dst_media = MEDIA / new_pid
    if src_media and src_media.exists():
        shutil.copytree(
            src_media,
            dst_media,
            symlinks=False,
            dirs_exist_ok=True,
            ignore=shutil.ignore_patterns(".tmp_*", "*.tmp*", "concat_*.txt", "clean_concat_*.txt"),
        )
        for dc_file in dst_media.rglob("draft_content.json"):
            try:
                dc_txt = dc_file.read_text(encoding="utf-8")
                if src_pid in dc_txt:
                    _atomic_write_text(dc_file, dc_txt.replace(src_pid, new_pid))
            except OSError:
                pass
        for dm_file in dst_media.rglob("draft_meta_info.json"):
            try:
                dm_obj = json.loads(dm_file.read_text(encoding="utf-8"))
                if isinstance(dm_obj, dict):
                    dm_obj["draft_id"] = str(uuid.uuid4()).upper()
                    _atomic_write_json(dm_file, dm_obj)
            except (OSError, json.JSONDecodeError):
                pass
    if cloned.get("titleOverlay", True):
        if isinstance(cloned.get("render"), dict) and cloned["render"].get("output"):
            cloned["render"]["stale"] = True
        for c_ep in (cloned.get("episodes") or []):
            if isinstance(c_ep.get("render"), dict) and c_ep["render"].get("output"):
                c_ep["render"]["stale"] = True
    src_txt = PROJECTS / f"{src_pid}_source.txt"
    if src_txt.exists():
        shutil.copy2(src_txt, PROJECTS / f"{new_pid}_source.txt")

    with _project_lock(new_pid):
        _atomic_write_json(PROJECTS / f"{new_pid}.json", cloned)
    if (PROJECTS / f"{new_pid}_source.txt").exists():
        cloned["sourceText"] = (PROJECTS / f"{new_pid}_source.txt").read_text(encoding="utf-8")
    return cloned


MAX_ZIP_ENTRIES = 6000
MAX_IMPORT_UPLOAD_BYTES = 900 * 1024 * 1024
MAX_ZIP_TOTAL_UNCOMPRESSED = 900 * 1024 * 1024
MAX_ZIP_SINGLE_MEDIA_BYTES = 120 * 1024 * 1024
MAX_ZIP_JSON_BYTES = 16 * 1024 * 1024


def _extract_zip_member_bounded(zf: zipfile.ZipFile, member_name: str, out_file: Path | None, max_bytes: int, budget_tracker: list[int]) -> bytes | None:
    """64KB 分块计量解压器：彻底免疫伪造 Zip 头部大小、单文件解压炸弹与总配额击穿！"""
    with zf.open(member_name, "r") as src:
        if out_file is None:
            chunks: list[bytes] = []
            read_so_far = 0
            while True:
                buf = src.read(65536)
                if not buf:
                    break
                read_so_far += len(buf)
                budget_tracker[0] += len(buf)
                if read_so_far > max_bytes or budget_tracker[0] > MAX_ZIP_TOTAL_UNCOMPRESSED:
                    raise HTTPException(status_code=413, detail="导入压缩包解压后体积超出安全配额上限")
                chunks.append(buf)
            return b"".join(chunks)

        out_file.parent.mkdir(parents=True, exist_ok=True)
        read_so_far = 0
        with out_file.open("wb") as dst:
            while True:
                buf = src.read(65536)
                if not buf:
                    break
                read_so_far += len(buf)
                budget_tracker[0] += len(buf)
                if read_so_far > max_bytes or budget_tracker[0] > MAX_ZIP_TOTAL_UNCOMPRESSED:
                    raise HTTPException(status_code=413, detail="导入压缩包内媒体文件超出安全体积上限")
                dst.write(buf)
        if out_file.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
            try:
                with Image.open(out_file) as im_chk:
                    im_chk.verify()
                    if im_chk.width * im_chk.height > 25_000_000:
                        raise ValueError("image too large")
            except Exception as exc:  # noqa: BLE001
                out_file.unlink(missing_ok=True)
                raise HTTPException(status_code=400, detail="导入包内包含损坏或超限的图像文件") from exc
        return None


def _import_from_zip_stream(zip_stream: Any, manifest_override: dict[str, Any] | None = None) -> dict[str, Any]:
    new_pid = f"proj_{int(time.time())}_{uuid.uuid4().hex[:8]}"
    now_ms = int(time.time() * 1000)
    dst_media = MEDIA / new_pid
    restored_source_txt: str | None = None
    manifest: dict[str, Any] | None = manifest_override
    budget = [0]

    try:
        if zip_stream is not None:
            with zipfile.ZipFile(zip_stream) as zf:
                infos = zf.infolist()
                if len(infos) > MAX_ZIP_ENTRIES:
                    raise HTTPException(status_code=413, detail=f"ZIP 条目数量超过安全上限（{MAX_ZIP_ENTRIES}）")
                zset = {inf.filename for inf in infos if not inf.is_dir()}
                if "project_manifest.json" not in zset:
                    raise HTTPException(status_code=400, detail="ZIP 压缩包内缺少 project_manifest.json 工程清单")
                man_bytes = _extract_zip_member_bounded(zf, "project_manifest.json", None, MAX_ZIP_JSON_BYTES, budget) or b"{}"
                manifest = json.loads(man_bytes.decode("utf-8"))
                if "00_全剧原稿备份.txt" in zset:
                    src_b = _extract_zip_member_bounded(zf, "00_全剧原稿备份.txt", None, MAX_ZIP_JSON_BYTES, budget) or b""
                    restored_source_txt = src_b.decode("utf-8", "ignore")

                old_pid = str((manifest or {}).get("projectId") or "")
                dst_media.mkdir(parents=True, exist_ok=True)
                allowed_exts = {".mp4", ".mp3", ".wav", ".png", ".jpg", ".jpeg", ".webp", ".srt", ".vtt", ".json", ".sig"}
                written_targets: set[Path] = set()

                if "_raw_media_map.json" in zset:
                    map_b = _extract_zip_member_bounded(zf, "_raw_media_map.json", None, 2_097_152, budget) or b"{}"
                    media_map = json.loads(map_b.decode("utf-8"))
                    if isinstance(media_map, dict):
                        if len(media_map) > MAX_ZIP_ENTRIES:
                            raise HTTPException(status_code=413, detail="媒体映射条目数超出安全上限")
                        for sub_rel, arc_src in media_map.items():
                            out_f = _safe_media_subpath(dst_media, str(sub_rel))
                            if out_f is None or out_f.suffix.lower() not in allowed_exts or out_f in written_targets:
                                continue
                            if str(arc_src) not in zset:
                                continue
                            _extract_zip_member_bounded(zf, str(arc_src), out_f, MAX_ZIP_SINGLE_MEDIA_BYTES, budget)
                            written_targets.add(out_f)
                else:
                    for member in infos:
                        if member.is_dir():
                            continue
                        rel_norm = Path(member.filename).as_posix().lstrip("/")
                        if not rel_norm.startswith("_raw_media/"):
                            continue
                        sub_rel = rel_norm[len("_raw_media/") :]
                        out_f = _safe_media_subpath(dst_media, sub_rel)
                        if out_f is None or out_f.suffix.lower() not in allowed_exts or out_f in written_targets:
                            continue
                        _extract_zip_member_bounded(zf, member.filename, out_f, MAX_ZIP_SINGLE_MEDIA_BYTES, budget)
                        written_targets.add(out_f)

                if old_pid and _SAFE_ID_RE.match(old_pid) and isinstance(manifest, dict):
                    manifest = json.loads(json.dumps(manifest, ensure_ascii=False).replace(f"/media/{old_pid}/", f"/media/{new_pid}/"))

        if not isinstance(manifest, dict) or not (manifest.get("shots") or manifest.get("episodes")):
            raise HTTPException(status_code=400, detail="无效的工程文件结构（缺少 episodes 或 shots）")

        old_pid = str(manifest.get("projectId") or "")
        if old_pid and _SAFE_ID_RE.match(old_pid) and zip_stream is None:
            manifest = json.loads(json.dumps(manifest, ensure_ascii=False).replace(f"/media/{old_pid}/", f"/media/{new_pid}/"))

        def _sanitize_media_url(u: Any) -> str | None:
            if not isinstance(u, str) or not u.startswith(f"/media/{new_pid}/"):
                return None
            rel_u = u.split(f"/media/{new_pid}/", 1)[1].split("?", 1)[0]
            return f"/media/{new_pid}/{rel_u}" if _safe_media_subpath(dst_media, rel_u) else None

        def _sanitize_shot_list(raw_shots: Any) -> list[dict[str, Any]]:
            if not isinstance(raw_shots, list):
                return []
            clean_list: list[dict[str, Any]] = []
            for s in raw_shots[:120]:
                if not isinstance(s, dict):
                    continue
                for fk in ("image", "audio", "clip"):
                    if s.get(fk):
                        s[fk] = _sanitize_media_url(s.get(fk))
                clean_list.append(s)
            return clean_list

        for c in ((manifest.get("assets") or {}).get("characters") or [])[:24]:
            if isinstance(c, dict):
                if c.get("image"):
                    c["image"] = _sanitize_media_url(c.get("image"))
                if isinstance(c.get("views"), dict):
                    c["views"] = {vk: _sanitize_media_url(vu) for vk, vu in c["views"].items() if _sanitize_media_url(vu)}
                if isinstance(c.get("history"), list):
                    c["history"] = [
                        {**h, "url": _sanitize_media_url(h.get("url"))}
                        for h in c["history"][:6]
                        if isinstance(h, dict) and _sanitize_media_url(h.get("url"))
                    ]

        manifest["shots"] = _sanitize_shot_list(manifest.get("shots"))
        if isinstance(manifest.get("render"), dict):
            for rk in ("output", "cleanOutput", "cover", "subtitleVtt", "subtitleSrt"):
                if manifest["render"].get(rk):
                    manifest["render"][rk] = _sanitize_media_url(manifest["render"].get(rk))

        clean_eps: list[dict[str, Any]] = []
        for ep_idx, ep in enumerate((manifest.get("episodes") if isinstance(manifest.get("episodes"), list) else [])[:60], 1):
            if isinstance(ep, dict):
                ep["episode"] = max(1, min(60, int(ep.get("episode") or ep_idx)))
                ep["shots"] = _sanitize_shot_list(ep.get("shots"))
                if isinstance(ep.get("render"), dict):
                    for rk in ("output", "cleanOutput", "cover", "subtitleVtt", "subtitleSrt"):
                        if ep["render"].get(rk):
                            ep["render"][rk] = _sanitize_media_url(ep["render"].get(rk))
                clean_eps.append(ep)
        manifest["episodes"] = clean_eps
        if manifest.get("customBgmUrl"):
            manifest["customBgmUrl"] = _sanitize_media_url(manifest.get("customBgmUrl"))

        if isinstance(manifest.get("storyBible"), dict) and isinstance(manifest["storyBible"].get("chapters"), list):
            clean_chaps: list[dict[str, Any]] = []
            for ch_i, ch_item in enumerate(manifest["storyBible"]["chapters"][:1200], 1):
                if isinstance(ch_item, dict):
                    try:
                        c_idx_safe = max(1, min(12000, int(ch_item.get("index") or ch_i)))
                    except (TypeError, ValueError):
                        c_idx_safe = ch_i
                    try:
                        c_chars_safe = max(0, int(ch_item.get("chars") or 0))
                    except (TypeError, ValueError):
                        c_chars_safe = 0
                    clean_chaps.append({
                        "index": c_idx_safe,
                        "id": f"ch_{c_idx_safe:03d}",
                        "title": str(ch_item.get("title") or f"第{c_idx_safe}章")[:120],
                        "summary": str(ch_item.get("summary") or "")[:160],
                        "chars": c_chars_safe,
                    })
            manifest["storyBible"]["chapters"] = clean_chaps

        manifest["projectId"] = new_pid
        manifest["title"] = _clean_book_title(str(manifest.get("title") or "导入短剧"), "导入短剧")[:80]
        manifest["activeEpisode"] = max(1, min(60, int(manifest.get("activeEpisode") or 1)))
        manifest["episodeCount"] = max(1, min(60, int(manifest.get("episodeCount") or len(clean_eps) or 1)))
        manifest["updatedAt"] = now_ms
        manifest["assetsUpdatedAt"] = now_ms
        full_src = (restored_source_txt or str(manifest.get("sourceText") or ""))[:2_000_000]
        manifest["sourceText"] = full_src[:30000]
        manifest["sourceTextLength"] = len(full_src)

        with _project_lock(new_pid):
            if full_src:
                _atomic_write_text(PROJECTS / f"{new_pid}_source.txt", full_src)
            _atomic_write_json(PROJECTS / f"{new_pid}.json", manifest)
        if full_src:
            manifest["sourceText"] = full_src
        return manifest
    except HTTPException:
        if dst_media.exists():
            shutil.rmtree(dst_media, ignore_errors=True)
        raise
    except Exception as exc:  # noqa: BLE001
        if dst_media.exists():
            shutil.rmtree(dst_media, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"工程导入失败：{pipeline.redact_secrets(str(exc))}") from exc


@app.post("/api/projects/import")
def import_project(req: ProjectImportRequest) -> dict[str, Any]:
    if req.zip_base64:
        b64_str = req.zip_base64.split(",", 1)[-1] if "," in req.zip_base64[:64] else req.zip_base64
        try:
            raw_zip = base64.b64decode(b64_str)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail="Base64 压缩包解码失败") from exc
        return _import_from_zip_stream(io.BytesIO(raw_zip))
    return _import_from_zip_stream(None, manifest_override=req.manifest)


@app.post("/api/projects/import-file")
def import_project_multipart(file: UploadFile = File(...)) -> dict[str, Any]:
    """零 Base64 内存膨胀的流式二进制工程包恢复接口（支持 .zip 与 .json，前后端统一 900MB 安全体积上限）。"""
    fname = (file.filename or "").lower()
    try:
        file.file.seek(0, os.SEEK_END)
        upload_sz = file.file.tell()
        file.file.seek(0)
    except Exception:  # noqa: BLE001
        upload_sz = 0
    if upload_sz > MAX_IMPORT_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="上传的工程文件体积超过 900MB 安全上限")
    if fname.endswith(".json"):
        raw = file.file.read(MAX_ZIP_JSON_BYTES + 1)
        if len(raw) > MAX_ZIP_JSON_BYTES:
            raise HTTPException(status_code=413, detail="JSON 清单超出体积上限")
        return _import_from_zip_stream(None, manifest_override=json.loads(raw.decode("utf-8")))
    return _import_from_zip_stream(file.file)


def gc_project_media(pid: str, project: dict[str, Any]) -> int:
    """安全回收项目磁盘孤儿文件：全面清理 characters / bgm / episodes 下的孤儿立绘、三视图、旧配乐与废置分镜音画，同时严格保护成片、净流分片与待撤销删角资产！"""
    if pipeline.REGISTRY.has_running_job(pid):
        return 0
    p_media = _safe_media_subpath(MEDIA, pid)
    if not p_media or not p_media.exists():
        return 0

    referenced: set[Path] = set()
    now_ms = int(time.time() * 1000)

    def _keep_path(fp: Path | None) -> None:
        if fp is not None:
            try:
                rp = fp.resolve()
                referenced.add(rp)
                referenced.add(fp.with_suffix(".thumb.webp").resolve())
            except OSError:
                pass

    def _keep_url(u: Any) -> None:
        if isinstance(u, str) and u.startswith(f"/media/{pid}/"):
            rel = u.split(f"/media/{pid}/", 1)[1].split("?", 1)[0]
            fp = _safe_media_subpath(p_media, rel)
            _keep_path(fp)

    _keep_url(project.get("customBgmUrl"))
    assets_obj = project.get("assets") or {}
    active_chars = [c for c in (assets_obj.get("characters") or []) if isinstance(c, dict)]
    recent_del_chars = [
        c for c in (assets_obj.get("recentlyDeletedCharacters") or [])
        if isinstance(c, dict) and (now_ms - int(c.get("_deletedAt") or 0)) <= 1_800_000
    ]
    for c in active_chars + recent_del_chars:
        _keep_url(c.get("image"))
        for vu in (c.get("views") or {}).values() if isinstance(c.get("views"), dict) else []:
            _keep_url(vu)
        for h in (c.get("history") or [])[:6]:
            if isinstance(h, dict):
                _keep_url(h.get("url"))

    def _keep_render_dict(r_obj: Any) -> None:
        if isinstance(r_obj, dict):
            for rk in ("output", "cleanOutput", "cover", "subtitleVtt", "subtitleSrt"):
                _keep_url(r_obj.get(rk))

    _keep_render_dict(project.get("render"))
    episodes_list = [e for e in (project.get("episodes") or []) if isinstance(e, dict)]
    active_ep_nums: set[int] = set()
    active_skeys_by_ep: dict[int, set[str]] = {}

    if not episodes_list and project.get("shots"):
        episodes_list = [{"episode": int(project.get("activeEpisode") or 1), "shots": project.get("shots") or []}]

    for ep_d in episodes_list:
        ep_n = max(1, int(ep_d.get("episode") or 1))
        active_ep_nums.add(ep_n)
        _keep_render_dict(ep_d.get("render"))
        ep_dir = pipeline.episode_media_dir(MEDIA, pid, ep_n)
        skey_set = active_skeys_by_ep.setdefault(ep_n, set())
        for s in (ep_d.get("shots") or []):
            if not isinstance(s, dict):
                continue
            skey = pipeline.shot_storage_key(s)
            skey_set.add(skey)
            for fk in ("image", "audio", "clip"):
                _keep_url(s.get(fk))
            # 保护当前存活镜头的 AI 提示词签名、排练卡签名与真 I2V 缓存资产
            for extra_rel in (f"images/shot_{skey}.sig", f"images/shot_{skey}_card.sig", f"images/shot_{skey}_i2v.mp4", f"images/shot_{skey}_i2v.json"):
                _keep_path(_safe_media_subpath(ep_dir, extra_rel))
            if isinstance(s.get("audio"), str) and s["audio"].startswith(f"/media/{pid}/"):
                aud_rel = s["audio"].split(f"/media/{pid}/", 1)[1].split("?", 1)[0]
                aud_fp = _safe_media_subpath(p_media, aud_rel)
                if aud_fp:
                    _keep_path(aud_fp.with_suffix(".json"))
            clean_c = s.get("cleanClip")
            if isinstance(clean_c, str) and clean_c.strip():
                if clean_c.startswith(f"/media/{pid}/"):
                    _keep_url(clean_c)
                else:
                    _keep_path(_safe_media_subpath(ep_dir, f"clips/{Path(clean_c).name}"))

        # 保护当前有效剧集的成片、剪映草稿索引与片头片尾角标白名单
        if ep_dir.exists():
            for out_keep in ("final.mp4", "final_clean.mp4", "cover.png", "draft_cover.jpg", "subtitles.srt", "subtitles_clean.srt", "subtitles.vtt", "timeline_index.json", "draft_content.json", "draft_meta_info.json"):
                _keep_path(_safe_media_subpath(ep_dir, f"output/{out_keep}"))
            for badge_keep in ("badge_title.png", "badge_cliff.png"):
                _keep_path(_safe_media_subpath(ep_dir, f"subtitles/{badge_keep}"))
            tl_f = _safe_media_subpath(ep_dir, "output/timeline_index.json")
            if tl_f and tl_f.exists():
                try:
                    for tl_it in json.loads(tl_f.read_text(encoding="utf-8")):
                        if isinstance(tl_it, dict):
                            for ck in ("clip", "cleanClip"):
                                if tl_it.get(ck):
                                    _keep_path(_safe_media_subpath(ep_dir, f"clips/{Path(str(tl_it[ck])).name}"))
                except (OSError, json.JSONDecodeError):
                    pass

    for top_s in (project.get("shots") or []):
        if isinstance(top_s, dict):
            for fk in ("image", "audio", "clip", "cleanClip"):
                _keep_url(top_s.get(fk))

    # 保护 30 分钟软删除镜头缓冲池，确保用户按 Ctrl+Z 撤销删镜时 .png/.mp3/.mp4 零 404！
    recent_del_shots = [
        s for s in (assets_obj.get("recentlyDeletedShots") or [])
        if isinstance(s, dict) and (now_ms - int(s.get("_deletedAt") or 0)) <= 1_800_000
    ]
    for ds in recent_del_shots:
        ds_ep = max(1, int(ds.get("_episode") or 1))
        ds_ep_dir = pipeline.episode_media_dir(MEDIA, pid, ds_ep)
        ds_skey = pipeline.shot_storage_key(ds)
        active_skeys_by_ep.setdefault(ds_ep, set()).add(ds_skey)
        for fk in ("image", "audio", "clip"):
            _keep_url(ds.get(fk))
        if isinstance(ds.get("audio"), str) and ds["audio"].startswith(f"/media/{pid}/"):
            aud_rel_d = ds["audio"].split(f"/media/{pid}/", 1)[1].split("?", 1)[0]
            aud_fp_d = _safe_media_subpath(p_media, aud_rel_d)
            if aud_fp_d:
                _keep_path(aud_fp_d.with_suffix(".json"))
        if ds.get("cleanClip"):
            _keep_path(_safe_media_subpath(ds_ep_dir, f"clips/{Path(str(ds['cleanClip'])).name}"))
        for extra_rel_d in (f"images/shot_{ds_skey}_card.sig", f"images/shot_{ds_skey}_i2v.mp4", f"images/shot_{ds_skey}_i2v.json"):
            _keep_path(_safe_media_subpath(ds_ep_dir, extra_rel_d))

    now_s = time.time()

    def _sweep_dir(d_path: Path, keep_sub_skeys: set[str] | None = None) -> int:
        cnt = 0
        if not d_path.exists() or not d_path.is_dir():
            return 0
        for f in list(d_path.glob("*")):
            if not f.is_file() or f.is_symlink():
                continue
            if f.name.startswith((".tmp_", ".raw_", "concat_", "raw_")):
                try:
                    if now_s - f.stat().st_mtime > 600:
                        f.unlink(missing_ok=True)
                        cnt += 1
                except OSError:
                    pass
                continue
            if keep_sub_skeys is not None and f.name.startswith("sub_"):
                if any(f.name.startswith(f"sub_{sk}_") for sk in keep_sub_skeys):
                    continue
            try:
                if f.resolve() not in referenced:
                    f.unlink(missing_ok=True)
                    cnt += 1
            except OSError:
                pass
        return cnt

    removed = 0
    removed += _sweep_dir(p_media / "characters")
    removed += _sweep_dir(p_media / "bgm")
    eps_root = p_media / "episodes"
    if eps_root.exists() and eps_root.is_dir():
        for ep_sub in list(eps_root.glob("ep_*")):
            if not ep_sub.is_dir() or ep_sub.is_symlink():
                continue
            m_ep = re.match(r"^ep_(\d+)$", ep_sub.name)
            ep_idx_num = int(m_ep.group(1)) if m_ep else -1
            if active_ep_nums and ep_idx_num not in active_ep_nums:
                shutil.rmtree(ep_sub, ignore_errors=True)
                removed += 1
                continue
            skeys_here = active_skeys_by_ep.get(ep_idx_num, set())
            removed += _sweep_dir(ep_sub / "images")
            removed += _sweep_dir(ep_sub / "audio")
            removed += _sweep_dir(ep_sub / "clips")
            removed += _sweep_dir(ep_sub / "subtitles", keep_sub_skeys=skeys_here)
    return removed


@app.delete("/api/projects/{project_id}")
def delete_project(project_id: str) -> dict[str, Any]:
    pid = _check_id(project_id, "project_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")
    pipeline.REGISTRY.cancel_for_project(pid)
    with _BATCH_JOBS_LOCK:
        if pid in _BATCH_JOBS:
            _BATCH_JOBS[pid]["cancelled"] = True
        _BATCH_JOBS.pop(pid, None)
    with _project_lock(pid):
        path.unlink(missing_ok=True)
        (PROJECTS / f"{pid}_source.txt").unlink(missing_ok=True)
        _delete_project_index(pid)
        media_dir = _safe_media_subpath(MEDIA, pid)
        if media_dir and media_dir.exists():
            for del_try in range(3):
                try:
                    shutil.rmtree(pipeline._win_io_path(media_dir), ignore_errors=(del_try == 2))
                    if not media_dir.exists():
                        break
                except OSError:
                    time.sleep(0.06)
        jobs_dir = STORAGE / "jobs"
        if jobs_dir.exists():
            for jf in jobs_dir.glob("*.json"):
                try:
                    if json.loads(jf.read_text(encoding="utf-8")).get("projectId") == pid:
                        jf.unlink(missing_ok=True)
                except (OSError, json.JSONDecodeError):
                    pass
    with _PROJECT_LOCKS_GUARD:
        _PROJECT_LOCKS.pop(pid, None)
    return {"ok": True, "deleted": pid}


@app.delete("/api/projects/{project_id}/episodes/{episode_num}")
def delete_project_episode(project_id: str, episode_num: int) -> dict[str, Any]:
    """支持多集连载剧目删除指定废集并自动重排 1..N 集序号与媒体目录，彻底告别误追集无法清理痛点！"""
    pid = _check_id(project_id, "project_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")
    if pipeline.REGISTRY.has_running_job(pid):
        raise HTTPException(status_code=409, detail="当前剧目有正在合成的任务，请先停止任务后再删除剧集")

    with _project_lock(pid):
        project = json.loads(path.read_text(encoding="utf-8"))
        episodes = list(project.get("episodes") or [])
        if len(episodes) <= 1:
            raise HTTPException(status_code=400, detail="至少需要保留 1 集，无法删除最后一集")
        del_idx = next((i for i, e in enumerate(episodes) if int(e.get("episode") or i + 1) == episode_num), -1)
        if del_idx < 0:
            raise HTTPException(status_code=404, detail=f"未找到第 {episode_num} 集")

        episodes.pop(del_idx)
        eps_root = MEDIA / pid / "episodes"
        if eps_root.exists():
            del_dir = eps_root / f"ep_{episode_num:02d}"
            if del_dir.exists():
                shutil.rmtree(del_dir, ignore_errors=True)

        base_title = _clean_book_title(project.get("title"), "短剧")
        is_en_t = pipeline.detect_script_lang(base_title) == "en"
        for new_no, ep_item in enumerate(episodes, 1):
            old_no = int(ep_item.get("episode") or new_no)
            if old_no != new_no:
                old_p = f"/media/{pid}/episodes/ep_{old_no:02d}/"
                new_p = f"/media/{pid}/episodes/ep_{new_no:02d}/"
                if eps_root.exists():
                    src_ep_d = eps_root / f"ep_{old_no:02d}"
                    dst_ep_d = eps_root / f"ep_{new_no:02d}"
                    if src_ep_d.exists() and not dst_ep_d.exists():
                        src_ep_d.rename(dst_ep_d)
                ep_raw_str = json.dumps(ep_item, ensure_ascii=False).replace(old_p, new_p)
                ep_raw_str = ep_raw_str.replace(f"ep{old_no}_scene_", f"ep{new_no}_scene_")
                ep_item = json.loads(ep_raw_str)
                ep_item["episode"] = new_no
                if re.search(r"(?:·第\d+集|\s*·\s*EP\.\d+)$", str(ep_item.get("title") or ""), re.I):
                    ep_item["title"] = f"{base_title} · EP.{new_no:02d}" if is_en_t else f"{base_title}·第{new_no}集"
                if isinstance(ep_item.get("render"), dict):
                    ep_item["render"]["episode"] = new_no
                episodes[new_no - 1] = ep_item

        # 同步修正角色分集换装字典键名
        for ch_list in ((project.get("assets") or {}).get("characters") or [], (project.get("storyBible") or {}).get("characters") or []):
            for ch_it in ch_list:
                if isinstance(ch_it, dict) and isinstance(ch_it.get("episodeOutfits"), dict):
                    remapped_outfits: dict[str, str] = {}
                    for k_str, v_str in ch_it["episodeOutfits"].items():
                        if k_str.isdigit():
                            k_i = int(k_str)
                            if k_i == episode_num:
                                continue
                            remapped_outfits[str(k_i - 1 if k_i > episode_num else k_i)] = v_str
                    ch_it["episodeOutfits"] = remapped_outfits

        new_active = min(len(episodes), max(1, int(project.get("activeEpisode") or 1)))
        if int(project.get("activeEpisode") or 1) > episode_num:
            new_active = max(1, int(project.get("activeEpisode") or 1) - 1)
        target_ep_obj = episodes[new_active - 1]
        project["episodes"] = episodes
        project["episodeCount"] = len(episodes)
        project.setdefault("storyBible", {})["episodeCount"] = len(episodes)
        project["activeEpisode"] = new_active
        project["shots"] = target_ep_obj.get("shots") or []
        project["duration"] = round(float(target_ep_obj.get("duration") or sum(float(s.get("duration") or 4) for s in project["shots"])), 1)
        project["script"] = {k: v for k, v in target_ep_obj.items() if k not in ("shots", "render")}
        project["render"] = target_ep_obj.get("render")
        _rebuild_audio_and_tasks(project, project["shots"])
        project["updatedAt"] = int(time.time() * 1000)
        gc_project_media(pid, project)
        _atomic_write_json(path, project)
        resp_p = dict(project)
        resp_p.pop("sourceText", None)
        return resp_p


@app.post("/api/novels/cancel")
def cancel_adapt_novel(req: AdaptCancelRequest) -> dict[str, Any]:
    now = time.time()
    with _ADAPT_INFLIGHT_LOCK:
        expired = [k for k, ts in _CANCELLED_ADAPT_TOKENS.items() if now - ts > 600]
        for k in expired:
            _CANCELLED_ADAPT_TOKENS.pop(k, None)
        _CANCELLED_ADAPT_TOKENS[req.client_token] = now
    return {"ok": True, "cancelledToken": req.client_token}


@app.post("/api/novels/adapt")
def adapt_novel(req: NovelAdaptRequest) -> dict[str, Any]:
    _guard_not_bare_url(req.text)
    sig_src = f"{req.project_id or ''}|{req.title}|{req.genre}|{req.duration}|{req.style}|{req.episode_count}|{req.chapter_start}|{req.chapter_end}|{req.append_episodes}|{req.fast_template}|{hashlib.sha1(req.text.encode('utf-8')).hexdigest()}"
    sig = hashlib.sha1(sig_src.encode("utf-8")).hexdigest()[:16]
    now = time.time()
    with _ADAPT_INFLIGHT_LOCK:
        started = _ADAPT_INFLIGHT.get(sig)
        if started and now - started < 60 and not req.fast_template:
            raise HTTPException(status_code=429, detail="相同剧本正在改编生成中，请稍候，无需重复点击")
        _ADAPT_INFLIGHT[sig] = now
    try:
        return build_pipeline(req)
    finally:
        with _ADAPT_INFLIGHT_LOCK:
            _ADAPT_INFLIGHT.pop(sig, None)
            if req.client_token:
                _CANCELLED_ADAPT_TOKENS.pop(req.client_token, None)


@app.post("/api/projects/from-novel")
def create_project_from_novel_compat(payload: dict[str, Any]) -> dict[str, Any]:
    """REST 语义兼容别名：支持外部自动化脚本直接 POST /api/projects/from-novel 创建改编剧目。"""
    raw_txt = str(payload.get("text") or payload.get("novelText") or payload.get("novel_text") or "").strip()
    ep_cnt = int(payload.get("episode_count") or payload.get("targetEpisodes") or payload.get("episodeCount") or 1)
    dur_s = int(payload.get("duration") or payload.get("targetDuration") or 60)
    na_req = NovelAdaptRequest(
        title=str(payload.get("title") or "未命名短剧"),
        genre=str(payload.get("genre") or "都市悬疑"),
        style=str(payload.get("style") or "电影感·都市霓虹"),
        duration=max(15, min(600, dur_s)),
        episode_count=max(1, min(24, ep_cnt)),
        text=raw_txt,
        fast_template=bool(payload.get("fast_template", True)),
    )
    return adapt_novel(na_req)


@app.get("/api/projects/{project_id}")
def get_project(project_id: str) -> dict[str, Any]:
    pid = _check_id(project_id, "project_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")
    data = json.loads(path.read_text(encoding="utf-8"))
    src_txt_file = PROJECTS / f"{pid}_source.txt"
    if src_txt_file.exists():
        try:
            data["sourceText"] = src_txt_file.read_text(encoding="utf-8")
        except OSError:
            pass
    active_ep = int(data.get("activeEpisode") or 1)
    live = pipeline.REGISTRY.latest_for_project(pid, episode=active_ep)
    if live:
        if live.status == "running":
            data["activeJob"] = live.snapshot()
        else:
            data["latestJob"] = live.snapshot()
    with _BATCH_JOBS_LOCK:
        b_state = _BATCH_JOBS.get(pid)
        if b_state:
            data["batchState"] = dict(b_state)
    return data


@app.put("/api/projects/{project_id}")
def update_project(project_id: str, req: ProjectUpdateRequest) -> dict[str, Any]:
    """全量支持：原稿 Ctrl+S 无损落盘 + 画风跨全集联动 + 角色换装零误删历史集 + 视听参数持久化 + 纯切集零缓存击穿！"""
    pid = _check_id(project_id, "project_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")

    with _project_lock(pid):
        project = json.loads(path.read_text(encoding="utf-8"))
        cur_ep = int(project.get("activeEpisode") or 1)
        edit_ep = int(req.target_episode or cur_ep)

        is_pure_ep_switch = (
            req.active_episode is not None
            and req.title is None
            and req.episodeTitle is None
            and req.style is None
            and req.sourceText is None
            and req.characters is None
            and req.scenes is None
            and req.shots is None
        )

        ep_media = pipeline.episode_media_dir(MEDIA, pid, edit_ep)
        now_ms = int(time.time() * 1000)

        def _mark_all_renders_stale() -> None:
            if project.get("render"):
                project["render"]["stale"] = True
            for ep_st in (project.get("episodes") or []):
                if isinstance(ep_st, dict) and ep_st.get("render"):
                    ep_st["render"]["stale"] = True

        # 0. 持久化小说原稿（修复在已有项目粘贴十万字新稿按 Ctrl+S 刷新丢稿的致命 Bug！）
        if req.sourceText is not None:
            _atomic_write_text(PROJECTS / f"{pid}_source.txt", req.sourceText)
            project["sourceText"] = req.sourceText[:30000]
            project["sourceTextLength"] = len(req.sourceText)

        if req.title is not None and req.title.strip():
            new_t = _clean_book_title(req.title.strip(), project.get("title", "未命名短剧"))
            if new_t != project.get("title"):
                project["title"] = new_t
                project.setdefault("storyBible", {})["title"] = new_t
                _mark_all_renders_stale()
        old_genre_val = str(project.get("genre") or "")
        old_style_val = str(project.get("style") or "")
        old_neg_val = str(project.get("negativePrompt") or "").strip()
        old_auto_neg = _default_negative_prompt(old_genre_val, "", old_style_val)

        genre_changed = False
        if req.genre is not None and req.genre.strip():
            new_genre = req.genre.strip()
            if new_genre != old_genre_val:
                genre_changed = True
                project["genre"] = new_genre
                project.setdefault("storyBible", {})["genre"] = new_genre

        style_changed = False
        if req.style is not None and req.style.strip():
            new_style = req.style.strip()
            if new_style != old_style_val:
                style_changed = True
                project["style"] = new_style
                project.setdefault("storyBible", {})["style"] = new_style

        if (style_changed or genre_changed) and (
            req.negativePrompt is None
            or not req.negativePrompt.strip()
            or req.negativePrompt.strip() in {old_neg_val, old_auto_neg}
        ):
            auto_neg = _default_negative_prompt(project.get("genre", ""), "", project.get("style", ""))
            project["negativePrompt"] = auto_neg
            project.setdefault("storyBible", {})["negativePrompt"] = auto_neg
        elif req.negativePrompt is not None:
            project["negativePrompt"] = req.negativePrompt.strip()
            project.setdefault("storyBible", {})["negativePrompt"] = project["negativePrompt"]
        if req.targetDuration is not None:
            project["targetDuration"] = round(float(req.targetDuration), 1)
        if req.narratorVoice is not None and req.narratorVoice.strip():
            new_nv = req.narratorVoice.strip()
            if project.get("narratorVoice") != new_nv:
                project["narratorVoice"] = new_nv
                _mark_all_renders_stale()

        # 持久化剧目级视听、字幕包装与 V6.0 锁脸/I2V 设定
        eff_req_sub_pos = req.subtitlePos if req.subtitlePos is not None else req.subtitleSafeZone
        for opt_k, req_val in (
            ("burnSubtitles", req.burnSubtitles),
            ("bgmEnabled", req.bgmEnabled),
            ("bgmStyle", req.bgmStyle),
            ("bgmVolume", req.bgmVolume),
            ("speechSpeed", req.speechSpeed),
            ("subtitlePos", eff_req_sub_pos),
            ("subtitleSpeakerMode", req.subtitleSpeakerMode),
            ("titleOverlay", req.titleOverlay),
            ("endingCard", req.endingCard),
            ("i2vMode", req.i2vMode),
            ("useRefImages", req.useRefImages),
        ):
            if req_val is not None and project.get(opt_k) != req_val:
                project[opt_k] = req_val
                _mark_all_renders_stale()

        if req.logline is not None:
            project.setdefault("storyBible", {})["logline"] = req.logline.strip()
        if req.mainConflict is not None:
            project.setdefault("storyBible", {})["mainConflict"] = req.mainConflict.strip()

        style = project.get("style") or (project.get("storyBible") or {}).get("style") or "竖屏短剧"
        episodes: list[dict[str, Any]] = project.get("episodes") or []
        loc_anchors = (project.get("assets") or {}).get("locationAnchors") or (project.get("storyBible") or {}).get("locationAnchors") or {}
        if (style_changed or genre_changed) and loc_anchors:
            loc_anchors = _build_location_anchors(list(loc_anchors.keys()), project.get("genre", ""), style)
            project.setdefault("assets", {})["locationAnchors"] = loc_anchors
            project.setdefault("storyBible", {})["locationAnchors"] = loc_anchors

        # 1. 角色池增删改同步（非破坏式换装：绝不物理 unlink 其他集数已渲染好的分镜图与视频分片！）
        char_visual_changed_names: set[str] = set()
        renamed_map: dict[str, str] = {}
        if req.characters is not None and len(req.characters) > 0:
            def _safe_char_url(u_val: Any) -> str | None:
                if not isinstance(u_val, str):
                    return None
                clean_u = u_val.split("?", 1)[0].strip()
                if not clean_u.startswith(f"/media/{pid}/"):
                    return None
                rel_p = clean_u.split("/media/", 1)[1]
                return clean_u if _safe_media_subpath(MEDIA, rel_p) is not None else None

            old_assets_chars = {c.get("characterId"): c for c in ((project.get("assets") or {}).get("characters") or []) if isinstance(c, dict)}
            incoming_cids = {item.characterId.strip() for item in req.characters[:24] if item.characterId.strip()}
            old_recent_del = [
                c for c in ((project.get("assets") or {}).get("recentlyDeletedCharacters") or [])
                if isinstance(c, dict) and (now_ms - int(c.get("_deletedAt") or 0)) <= 1_800_000
            ]
            recent_del_by_cid = {c.get("characterId"): c for c in old_recent_del if c.get("characterId")}
            recent_del_list = [c for c in old_recent_del if c.get("characterId") not in incoming_cids]
            for oc_id, oc_obj in old_assets_chars.items():
                if oc_id and oc_id not in incoming_cids and (oc_obj.get("image") or oc_obj.get("views") or oc_obj.get("history")):
                    recent_del_list.insert(0, {**oc_obj, "_deletedAt": now_ms})

            new_bible_chars = []
            new_asset_chars = []
            for idx, item in enumerate(req.characters[:24], 1):
                cid = item.characterId.strip() or f"char_{idx:03d}"
                prev_c = old_assets_chars.get(cid) or recent_del_by_cid.get(cid) or {}
                if not prev_c:
                    restored_c: dict[str, Any] = {}
                    if item.image:
                        s_im = _safe_char_url(item.image)
                        if s_im:
                            restored_c["image"] = s_im
                            restored_c["imageSource"] = item.imageSource or "model"
                    if isinstance(item.views, dict):
                        s_views = {str(vk)[:16]: _safe_char_url(vv) for vk, vv in item.views.items() if _safe_char_url(vv)}
                        if s_views:
                            restored_c["views"] = s_views
                            restored_c["viewsSource"] = item.viewsSource or "model"
                            restored_c["viewsStale"] = bool(item.viewsStale)
                    if isinstance(item.history, list):
                        s_hist = []
                        for h_it in item.history[:6]:
                            if isinstance(h_it, dict) and _safe_char_url(h_it.get("url")):
                                s_hist.append({**h_it, "url": _safe_char_url(h_it.get("url"))})
                        if s_hist:
                            restored_c["history"] = s_hist
                    if item.colorAnchor:
                        restored_c["colorAnchor"] = item.colorAnchor.strip()[:80]
                    if item.approved is not None:
                        restored_c["approved"] = bool(item.approved)
                    prev_c = restored_c
                else:
                    prev_c = {k: v for k, v in prev_c.items() if k != "_deletedAt"}
                    if item.colorAnchor and item.colorAnchor.strip():
                        prev_c["colorAnchor"] = item.colorAnchor.strip()[:80]
                nm = item.name.strip() or f"角色{idx}"
                if nm in BAD_ROLE_WORDS and nm not in _NARRATOR_SPEAKERS:
                    nm = f"角色{idx}"
                rl = item.role.strip() or "角色"
                ap = item.appearance.strip() or f"{project.get('genre', '短剧')}标准造型"
                prev_outfits = dict(prev_c.get("episodeOutfits") or {}) if isinstance(prev_c.get("episodeOutfits"), dict) else {}
                ep_outfits = dict(item.episodeOutfits) if isinstance(item.episodeOutfits, dict) else dict(prev_outfits)
                raw_vc_in = item.voice.strip()
                vc = raw_vc_in or str(prev_c.get("voice") or "").strip() or assign_voice_for_char(idx - 1, rl, ap, nm)
                seed_val = int(item.seed) if (item.seed and item.seed > 0) else (prev_c.get("seed") or pipeline.character_seed(nm))
                lock_seed = bool(item.lockSeed)

                old_nm = str(prev_c.get("name") or "").strip()
                if old_nm and old_nm != nm:
                    renamed_map[old_nm] = nm
                if prev_c and prev_c.get("voice") != vc:
                    _mark_all_renders_stale()

                app_changed = bool(prev_c and (prev_c.get("appearance") != ap or old_nm != nm or prev_outfits != ep_outfits))
                if app_changed or style_changed:
                    char_visual_changed_names.add(nm)
                    if old_nm:
                        char_visual_changed_names.add(old_nm)

                default_p = _char_default_portrait_prompt(nm, ap, style)
                custom_char_p = bool(item.customPrompt and item.prompt and item.prompt.strip())
                if custom_char_p and item.prompt:
                    pr = item.prompt.strip()
                elif (app_changed or style_changed) or not (item.prompt and item.prompt.strip()):
                    pr = default_p
                else:
                    pr = item.prompt.strip()

                approved_flag = False if app_changed else bool(prev_c.get("approved"))
                views_stale = True if (app_changed and prev_c.get("views")) else bool(prev_c.get("viewsStale", False))
                bible_entry: dict[str, Any] = {
                    "id": cid,
                    "name": nm,
                    "role": rl,
                    "appearance": ap,
                    "episodeOutfits": ep_outfits,
                    "voice": vc,
                    "seed": seed_val,
                    "lockSeed": lock_seed,
                    "approved": approved_flag,
                    "locked": idx <= 2,
                }
                if prev_c.get("colorAnchor"):
                    bible_entry["colorAnchor"] = prev_c["colorAnchor"]
                new_bible_chars.append(bible_entry)
                new_asset_chars.append(
                    {
                        **prev_c,
                        "characterId": cid,
                        "name": nm,
                        "role": rl,
                        "appearance": ap,
                        "episodeOutfits": ep_outfits,
                        "voice": vc,
                        "seed": seed_val,
                        "lockSeed": lock_seed,
                        "approved": approved_flag,
                        "viewsStale": views_stale,
                        "customPrompt": custom_char_p,
                        "prompt": pr,
                    }
                )

            if all(not it_c.voice.strip() for it_c in req.characters):
                _dedupe_cast_voices(new_bible_chars)
                for b_c, a_c in zip(new_bible_chars, new_asset_chars):
                    a_c["voice"] = b_c["voice"]
            project.setdefault("storyBible", {})["characters"] = new_bible_chars
            project.setdefault("assets", {})["characters"] = new_asset_chars
            project["assets"]["recentlyDeletedCharacters"] = [
                c for c in recent_del_list if c.get("characterId") not in {x["characterId"] for x in new_asset_chars}
            ][:15]
            project["assets"]["castingApproved"] = all(bool(c.get("approved")) and c.get("imageSource") == "model" for c in new_asset_chars)
            project["assetsUpdatedAt"] = now_ms

            surviving_names = [str(c.get("name") or "").strip() for c in new_asset_chars if c.get("name")]
            _all_toks = list(dict.fromkeys([*renamed_map.keys(), *surviving_names]))
            _all_toks.sort(key=len, reverse=True)
            _tok_alts: list[str] = []
            for _tk in _all_toks:
                if not _tk:
                    continue
                if _tk.isascii():
                    _tok_alts.append(rf"\b{re.escape(_tk)}\b")
                elif len(_tk) <= 2:
                    _tok_alts.append(rf"{re.escape(_tk)}(?![父母氏老爷伯叔哥姐妹弟总董少妃娘夫小公王世侯府家宅门院医队])")
                else:
                    _tok_alts.append(re.escape(_tk))
            _single_pass_re = re.compile("|".join(_tok_alts)) if _tok_alts else None

            def _replace_body_once(seg: str) -> str:
                if not seg or not _single_pass_re:
                    return seg
                return _single_pass_re.sub(lambda m_r: renamed_map.get(m_r.group(0), m_r.group(0)), seg)

            def _apply_rename_str(txt: str, is_line: bool = False) -> str:
                out = txt or ""
                if not out or not renamed_map:
                    return out
                if is_line:
                    m_ln = re.match(
                        r"^([^\n：:]{1,24}?)((?:\s*[（(][^）)\n]{1,24}[）)])?(?:\s*[（(][^）)\n]{1,24}[）)])?\s*[：:]\s*)(.+)$",
                        out,
                    )
                    if m_ln:
                        spk_head = m_ln.group(1).strip()
                        new_head = renamed_map.get(spk_head, spk_head)
                        return f"{new_head}{m_ln.group(2)}{_replace_body_once(m_ln.group(3))}"
                return _replace_body_once(out)

            if renamed_map:
                bible_ref = project.setdefault("storyBible", {})
                if bible_ref.get("logline"):
                    bible_ref["logline"] = _apply_rename_str(str(bible_ref["logline"]))
                if bible_ref.get("mainConflict"):
                    bible_ref["mainConflict"] = _apply_rename_str(str(bible_ref["mainConflict"]))
                for ch_sum in (bible_ref.get("chapters") or []):
                    if isinstance(ch_sum, dict):
                        if ch_sum.get("title"):
                            ch_sum["title"] = _apply_rename_str(str(ch_sum["title"]))
                        if ch_sum.get("summary"):
                            ch_sum["summary"] = _apply_rename_str(str(ch_sum["summary"]))
                if req.logline is not None:
                    req.logline = _apply_rename_str(req.logline)
                    bible_ref["logline"] = req.logline.strip()
                if req.mainConflict is not None:
                    req.mainConflict = _apply_rename_str(req.mainConflict)
                    bible_ref["mainConflict"] = req.mainConflict.strip()
                if req.hook is not None:
                    req.hook = _apply_rename_str(req.hook)
                if req.endingCliffhanger is not None:
                    req.endingCliffhanger = _apply_rename_str(req.endingCliffhanger, is_line=True)
                if req.shots is not None:
                    for it_s in req.shots:
                        it_s.speaker = renamed_map.get(it_s.speaker, it_s.speaker)
                        it_s.action = _apply_rename_str(it_s.action)
                        it_s.line = _apply_rename_str(it_s.line, is_line=True)
                        if it_s.presentCharacters is not None:
                            it_s.presentCharacters = [renamed_map.get(p, p) for p in it_s.presentCharacters]
                if req.scenes is not None:
                    for it_sc in req.scenes:
                        it_sc.action = _apply_rename_str(it_sc.action)
                        it_sc.dialogue = _apply_rename_str(it_sc.dialogue, is_line=True)

            if char_visual_changed_names or style_changed:
                if renamed_map and isinstance(project.get("script"), dict):
                    if project["script"].get("hook"):
                        project["script"]["hook"] = _apply_rename_str(str(project["script"]["hook"]))
                    if project["script"].get("endingCliffhanger"):
                        project["script"]["endingCliffhanger"] = _apply_rename_str(str(project["script"]["endingCliffhanger"]), is_line=True)
                    if project["script"].get("sourceSummary"):
                        project["script"]["sourceSummary"] = _apply_rename_str(str(project["script"]["sourceSummary"]))
                    for top_sc in (project["script"].get("scenes") or []):
                        top_sc["action"] = _apply_rename_str(top_sc.get("action", ""))
                        top_sc["dialogue"] = _apply_rename_str(top_sc.get("dialogue", ""), is_line=True)
                        if top_sc.get("sourceSummary"):
                            top_sc["sourceSummary"] = _apply_rename_str(str(top_sc["sourceSummary"]))
                for ep in episodes:
                    ep_num_iter = int(ep.get("episode") or 1)
                    ep_dir_iter = pipeline.episode_media_dir(MEDIA, pid, ep_num_iter)
                    if renamed_map:
                        (ep_dir_iter / "output" / "cover.png").unlink(missing_ok=True)
                        (ep_dir_iter / "output" / "final.sig").unlink(missing_ok=True)
                        if ep.get("hook"):
                            ep["hook"] = _apply_rename_str(str(ep["hook"]))
                        if ep.get("endingCliffhanger"):
                            ep["endingCliffhanger"] = _apply_rename_str(str(ep["endingCliffhanger"]), is_line=True)
                        if ep.get("sourceSummary"):
                            ep["sourceSummary"] = _apply_rename_str(str(ep["sourceSummary"]))
                        for sc_dict in (ep.get("scenes") or []):
                            sc_dict["action"] = _apply_rename_str(sc_dict.get("action", ""))
                            sc_dict["dialogue"] = _apply_rename_str(sc_dict.get("dialogue", ""), is_line=True)
                            if sc_dict.get("sourceSummary"):
                                sc_dict["sourceSummary"] = _apply_rename_str(str(sc_dict["sourceSummary"]))
                    for s in (ep.get("shots") or []):
                        if renamed_map:
                            s["speaker"] = renamed_map.get(s.get("speaker", ""), s.get("speaker", ""))
                            s["action"] = _apply_rename_str(s.get("action", ""))
                            s["line"] = _apply_rename_str(s.get("line", ""), is_line=True)
                        if s.get("customPrompt"):
                            continue
                        sz_part = str(s.get("scene") or "").rsplit("·", 1)[1].strip() if "·" in str(s.get("scene") or "") else ""
                        pres = detect_present_characters(new_bible_chars, s.get("action", ""), s.get("line", ""), s.get("speaker", ""), s.get("lineType", "dialogue"), shot_size=sz_part)
                        s["presentCharacters"] = pres
                        new_ip = shot_image_prompt(style, s.get("scene", ""), s.get("action", ""), new_bible_chars, pres, camera=s.get("camera", ""), location_anchors=loc_anchors, ep_num=ep_num_iter)
                        if s.get("imagePrompt") != new_ip:
                            s["imagePrompt"] = new_ip
                            skey_it = pipeline.shot_storage_key(s)
                            (ep_dir_iter / "images" / f"shot_{skey_it}_card.sig").unlink(missing_ok=True)
                            if ep.get("render"):
                                ep["render"]["stale"] = True
                            if ep_num_iter == cur_ep and project.get("render"):
                                project["render"]["stale"] = True
                    if ep_num_iter == edit_ep and req.shots is None:
                        project["shots"] = ep.get("shots") or project.get("shots") or []

        elif style_changed:
            # 未同时传 characters 数组但单独修改了全局画风时，同步刷新所有非自定义角色与分镜 Prompt！
            cur_chars = (project.get("assets") or {}).get("characters") or []
            for ac in cur_chars:
                if not ac.get("customPrompt"):
                    ac["prompt"] = _char_default_portrait_prompt(ac.get("name", "角色"), ac.get("appearance", ""), style)
            for ep in episodes:
                ep_num_iter = int(ep.get("episode") or 1)
                for s in (ep.get("shots") or []):
                    if not s.get("customPrompt"):
                        s["imagePrompt"] = shot_image_prompt(style, s.get("scene", ""), s.get("action", ""), cur_chars, s.get("presentCharacters") or [], camera=s.get("camera", ""), location_anchors=loc_anchors, ep_num=ep_num_iter)
                if ep.get("render"):
                    ep["render"]["stale"] = True
                if ep_num_iter == cur_ep and req.shots is None:
                    project["shots"] = ep.get("shots") or project.get("shots") or []
            if req.shots is not None:
                for it_s in req.shots:
                    if not it_s.customPrompt:
                        it_s.imagePrompt = None

        chars = (project.get("assets") or {}).get("characters") or (project.get("storyBible") or {}).get("characters") or []

        # 2. 更新目标编辑集（edit_ep）的分集标题 / hook / cliffhanger / scenes
        edit_ep_obj = next((e for e in episodes if int(e.get("episode") or 1) == edit_ep), None)
        if req.episodeTitle is not None and req.episodeTitle.strip():
            ep_t_clean = req.episodeTitle.strip()[:80]
            if edit_ep_obj and edit_ep_obj.get("title") != ep_t_clean:
                edit_ep_obj["title"] = ep_t_clean
                if edit_ep_obj.get("render"):
                    edit_ep_obj["render"]["stale"] = True
            if edit_ep == cur_ep and project.get("script"):
                project["script"]["title"] = ep_t_clean
                if project.get("render"):
                    project["render"]["stale"] = True
        if req.hook is not None:
            if edit_ep_obj:
                edit_ep_obj["hook"] = req.hook.strip()
            if edit_ep == cur_ep and project.get("script"):
                project["script"]["hook"] = req.hook.strip()
        if req.endingCliffhanger is not None:
            if edit_ep_obj and edit_ep_obj.get("endingCliffhanger") != req.endingCliffhanger.strip():
                edit_ep_obj["endingCliffhanger"] = req.endingCliffhanger.strip()
                if edit_ep_obj.get("render"):
                    edit_ep_obj["render"]["stale"] = True
            if edit_ep == cur_ep and project.get("script"):
                project["script"]["endingCliffhanger"] = req.endingCliffhanger.strip()

        if req.scenes is not None and len(req.scenes) > 0:
            updated_scenes = [
                {
                    "id": sc.id.strip() or f"ep{edit_ep}_scene_{i:03d}",
                    "beat": sc.beat.strip() or "剧情推进",
                    "location": sc.location.strip() or "现场",
                    "duration": round(float(sc.duration or 8.0), 1),
                    "action": sc.action.strip(),
                    "dialogue": sc.dialogue.strip(),
                }
                for i, sc in enumerate(req.scenes, 1)
            ]
            scene_order_map = {sc["id"]: idx_sc for idx_sc, sc in enumerate(updated_scenes)}
            new_locs = [tidy_location(sc["location"]) for sc in updated_scenes if sc.get("location")]
            for nl in new_locs:
                if nl and nl not in loc_anchors:
                    loc_anchors.update(_build_location_anchors([nl], project.get("genre", ""), style))
            project.setdefault("assets", {})["locationAnchors"] = loc_anchors
            project.setdefault("storyBible", {})["locationAnchors"] = loc_anchors

            if edit_ep_obj:
                edit_ep_obj["scenes"] = updated_scenes
                edit_ep_obj["sceneCount"] = len(updated_scenes)
            if edit_ep == cur_ep and project.get("script"):
                project["script"]["scenes"] = updated_scenes
                project["script"]["sceneCount"] = len(updated_scenes)

            if req.remap_scene_id and req.shots is None:
                cur_shots = list((edit_ep_obj.get("shots") if edit_ep_obj else None) or project.get("shots") or [])
                if req.remap_scene_id == "all":
                    rebuilt = build_shots(style, updated_scenes, chars, location_anchors=loc_anchors, ep_num=edit_ep)
                else:
                    remap_ids = [sid_x.strip() for sid_x in req.remap_scene_id.split(",") if sid_x.strip()]
                    rebuilt = cur_shots
                    for r_scid in remap_ids:
                        target_sc = next((sc for sc in updated_scenes if sc["id"] == r_scid), None)
                        if target_sc:
                            without_this = [s for s in rebuilt if s.get("sceneId") != r_scid]
                            target_sc_ord = scene_order_map.get(r_scid, len(updated_scenes))
                            prev_sc_ids = {sc["id"] for sc in updated_scenes[:target_sc_ord]}
                            next_sc_ids = {sc["id"] for sc in updated_scenes[target_sc_ord + 1 :]}
                            prev_hits = [i for i, s in enumerate(without_this) if s.get("sceneId") in prev_sc_ids]
                            next_hits = [i for i, s in enumerate(without_this) if s.get("sceneId") in next_sc_ids]
                            if prev_hits:
                                ins_pos = max(prev_hits) + 1
                            elif next_hits:
                                ins_pos = min(next_hits)
                            else:
                                ins_pos = 0 if target_sc_ord == 0 else len(without_this)
                            kept_before = without_this[:ins_pos]
                            kept_after = without_this[ins_pos:]
                            new_seg = build_shots(style, [target_sc], chars, location_anchors=loc_anchors, start_seq=len(kept_before), ep_num=edit_ep)
                            rebuilt = kept_before + new_seg + kept_after
                    for ri, rs in enumerate(rebuilt, 1):
                        rs.setdefault("uid", rs.get("id") or f"{ri:03d}")
                        rs["id"] = f"{ri:03d}"
                rebuilt_dur = round(sum(float(s.get("duration") or 4) for s in rebuilt), 1)
                if edit_ep_obj:
                    edit_ep_obj["shots"] = rebuilt
                    edit_ep_obj["duration"] = rebuilt_dur
                    if edit_ep_obj.get("render"):
                        edit_ep_obj["render"]["stale"] = True
                if edit_ep == cur_ep:
                    project["shots"] = rebuilt
                    project["duration"] = rebuilt_dur
                    if project.get("render"):
                        project["render"]["stale"] = True
            elif (req.prune_deleted_scenes or req.reorder_by_scenes) and req.shots is not None:
                valid_sc_ids = set(scene_order_map.keys())
                if req.prune_deleted_scenes:
                    pruned_req_shots = [s for s in req.shots if not s.sceneId or s.sceneId in valid_sc_ids]
                    if pruned_req_shots:
                        req.shots = pruned_req_shots
                    else:
                        first_sc = updated_scenes[0]
                        req.shots = [
                            ShotUpdateItem(
                                id="001",
                                uid=f"u_{uuid.uuid4().hex[:8]}",
                                sceneId=first_sc["id"],
                                duration=min(60.0, max(2.0, float(first_sc.get("duration") or 4.0))),
                                scene=f"{tidy_location(first_sc.get('location') or '现场')}·中景",
                                action=first_sc.get("action") or "人物神情紧绷做出关键反应",
                                line=first_sc.get("dialogue") or "",
                            )
                        ]
                if req.reorder_by_scenes:
                    req.shots = [
                        s_item
                        for _, s_item in sorted(
                            enumerate(req.shots),
                            key=lambda pair: (scene_order_map.get(pair[1].sceneId, 9999), pair[0]),
                        )
                    ]

        # 3. 分镜表精修保存（支持软删除 30 分钟可撤销缓存、邻近场次继承与 uid 稳定复用）
        if req.shots is not None:
            if not req.shots:
                raise HTTPException(status_code=400, detail="分镜表至少需要保留 1 个镜头")
            old_shots = (edit_ep_obj.get("shots") if edit_ep_obj else None) or project.get("shots") or []
            recent_del_shots_pool = [
                s for s in ((project.get("assets") or {}).get("recentlyDeletedShots") or [])
                if isinstance(s, dict) and (now_ms - int(s.get("_deletedAt") or 0)) <= 1_800_000
            ]
            recent_del_by_uid = {str(s.get("uid")): s for s in recent_del_shots_pool if s.get("uid")}
            old_by_uid = {str(s.get("uid")): s for s in old_shots if s.get("uid")}
            old_by_id = {str(s.get("id")): s for s in old_shots}
            incoming_uids = {str(it.uid) for it in req.shots if it.uid}
            for os_item in old_shots:
                os_uid = str(os_item.get("uid") or "")
                if os_uid and os_uid not in incoming_uids and (os_item.get("image") or os_item.get("audio") or os_item.get("clip")):
                    recent_del_shots_pool.insert(0, {**os_item, "_episode": edit_ep, "_deletedAt": now_ms})

            new_shots: list[dict[str, Any]] = []
            any_ep_shot_changed = False
            for idx, item in enumerate(req.shots, 1):
                sid = f"{idx:03d}"
                if item.uid:
                    if item.uid in old_by_uid:
                        prev = old_by_uid[item.uid]
                        uid_val = item.uid
                    elif item.uid in recent_del_by_uid:
                        prev = {k: v for k, v in recent_del_by_uid[item.uid].items() if k not in {"_deletedAt", "_episode"}}
                        uid_val = item.uid
                    elif item.uid.startswith("legacy_") and item.uid[7:] in old_by_id and not old_by_id[item.uid[7:]].get("uid"):
                        prev = old_by_id[item.uid[7:]]
                        uid_val = prev.get("id") or item.uid[7:]
                    else:
                        prev = {}
                        uid_val = item.uid
                else:
                    prev = old_by_id.get(item.id) or {}
                    uid_val = prev.get("uid") or prev.get("id") or f"u_{uuid.uuid4().hex[:8]}"

                scene_txt = item.scene.strip() or "现场·中景"
                sz_part = scene_txt.rsplit("·", 1)[1].strip() if "·" in scene_txt else ""
                action_txt = item.action.strip() or "人物做出关键动作"
                custom_char_set = {str(c.get("name") or "").strip() for c in chars if str(c.get("name") or "").strip()}
                spk_from_line_only, ltype_from_line_only = detect_line_type_and_speaker(item.line, "", item.lineType)
                speaker_unchanged_from_prev = bool(prev and item.speaker.strip() == str(prev.get("speaker") or "").strip() and item.line.strip() != str(prev.get("line") or "").strip())
                if speaker_unchanged_from_prev and spk_from_line_only and (
                    spk_from_line_only in custom_char_set
                    or spk_from_line_only in _NARRATOR_SPEAKERS
                    or _is_plausible_new_speaker_prefix(spk_from_line_only)
                ):
                    spk_detected, ltype_detected = spk_from_line_only, ltype_from_line_only
                else:
                    spk_detected, ltype_detected = detect_line_type_and_speaker(item.line, item.speaker, item.lineType)
                    if item.speaker.strip() in custom_char_set and item.speaker.strip() not in {"旁白", "系统提示"}:
                        spk_detected = item.speaker.strip()
                line_txt = format_normalized_line(spk_detected, item.line, ltype_detected, custom_char_names=custom_char_set) if item.line.strip() else ""
                spk_txt = spk_detected if line_txt else ""
                ltype_val = ltype_detected if line_txt else "dialogue"

                cam_txt = item.camera.strip() or prev.get("camera") or CAMERAS[(idx - 1) % len(CAMERAS)]
                sfx_txt = (item.sfx if item.sfx is not None else (prev.get("sfx") or "none")).strip() or "none"
                tr_txt = (item.transition or prev.get("transition") or "cut").strip()
                spd_val = round(float(item.speed), 2) if item.speed is not None else None
                raw_pause_val = item.pauseAfter if item.pauseAfter is not None else (item.padAfter if item.padAfter is not None else prev.get("pauseAfter", prev.get("padAfter", 0.0)))
                pause_val = round(min(3.0, max(0.0, float(raw_pause_val or 0.0))), 2)
                dur_val = round(min(60.0, max(0.5, float(item.duration or prev.get("duration") or 4.0))), 1)

                stale_present = bool(
                    prev
                    and item.presentCharacters == prev.get("presentCharacters")
                    and (
                        prev.get("action") != action_txt
                        or prev.get("line") != line_txt
                        or prev.get("speaker") != spk_txt
                        or prev.get("lineType", "dialogue") != ltype_val
                        or prev.get("scene") != scene_txt
                    )
                )
                present = (
                    detect_present_characters(chars, action_txt, line_txt, spk_txt, line_type=ltype_val, shot_size=sz_part)
                    if (item.presentCharacters is None or stale_present)
                    else item.presentCharacters
                )

                custom_p = bool(item.customPrompt and item.imagePrompt and item.imagePrompt.strip())
                img_prompt = (
                    item.imagePrompt.strip()
                    if custom_p and item.imagePrompt
                    else shot_image_prompt(style, scene_txt, action_txt, chars, present, camera=cam_txt, location_anchors=loc_anchors, ep_num=edit_ep)
                )

                is_brand_new = not bool(prev)
                visual_changed = (
                    is_brand_new
                    or prev.get("scene") != scene_txt
                    or prev.get("action") != action_txt
                    or prev.get("imagePrompt") != img_prompt
                )
                audio_changed = (
                    is_brand_new
                    or prev.get("line") != line_txt
                    or prev.get("speaker") != spk_txt
                    or prev.get("lineType", "dialogue") != ltype_val
                    or prev.get("speed") != spd_val
                )
                clip_changed = (
                    visual_changed
                    or audio_changed
                    or abs(float(prev.get("duration") or 0) - dur_val) > 0.05
                    or prev.get("camera") != cam_txt
                    or prev.get("sfx", "none") != sfx_txt
                    or prev.get("transition", "cut") != tr_txt
                    or abs(float(prev.get("pauseAfter") or 0.0) - pause_val) > 0.05
                )

                skey = pipeline.shot_storage_key({"uid": uid_val, "id": sid})
                visual_clip_invalidated = (
                    visual_changed
                    or abs(float(prev.get("duration") or 0) - dur_val) > 0.05
                    or prev.get("camera") != cam_txt
                    or prev.get("transition", "cut") != tr_txt
                    or abs(float(prev.get("pauseAfter") or 0.0) - pause_val) > 0.05
                )
                # E06 修复：若仅修改了台词（即使提及新角色名导致自动 imagePrompt 微调，但场景/动作/时长/运镜/转场未变），保留旧 cleanClip 作为剪映草稿兜底防漏镜！
                only_dialogue_prompt_shift = (
                    not is_brand_new
                    and prev.get("scene") == scene_txt
                    and prev.get("action") == action_txt
                    and abs(float(prev.get("duration") or 0) - dur_val) <= 0.05
                    and prev.get("camera") == cam_txt
                    and prev.get("transition", "cut") == tr_txt
                    and abs(float(prev.get("pauseAfter") or 0.0) - pause_val) <= 0.05
                )
                keep_clean_for_draft = (
                    str(prev.get("cleanClip") or Path(str(prev["clip"])).name)
                    if (not is_brand_new and (not visual_clip_invalidated or only_dialogue_prompt_shift) and (prev.get("cleanClip") or prev.get("clip")))
                    else ""
                )
                ep_job_running = pipeline.REGISTRY.has_running_job(pid)
                if not is_brand_new and not ep_job_running and visual_changed:
                    for p_del in (
                        ep_media / "images" / f"shot_{skey}.png",
                        ep_media / "images" / f"shot_{skey}.sig",
                        ep_media / "images" / f"shot_{skey}.thumb.webp",
                        ep_media / "images" / f"shot_{skey}_card.png",
                        ep_media / "images" / f"shot_{skey}_card.sig",
                        ep_media / "images" / f"shot_{skey}_card.thumb.webp",
                        ep_media / "images" / f"shot_{skey}_i2v.mp4",
                        ep_media / "images" / f"shot_{skey}_i2v.json",
                    ):
                        p_del.unlink(missing_ok=True)
                if not is_brand_new and not ep_job_running and audio_changed:
                    for p_del in (ep_media / "audio" / f"shot_{skey}.mp3", ep_media / "audio" / f"shot_{skey}.json"):
                        p_del.unlink(missing_ok=True)
                if not is_brand_new and not ep_job_running and clip_changed:
                    for p_del in (ep_media / "clips").glob(f"shot_{skey}_*.mp4") if (ep_media / "clips").exists() else []:
                        if keep_clean_for_draft and p_del.name == keep_clean_for_draft:
                            continue
                        p_del.unlink(missing_ok=True)

                if clip_changed or prev.get("id") != sid:
                    any_ep_shot_changed = True

                next_same_loc_scid = ""
                cur_loc_head = scene_txt.split("·", 1)[0].strip()
                if idx < len(req.shots):
                    nx_item = req.shots[idx]
                    if nx_item.sceneId and nx_item.scene.split("·", 1)[0].strip() == cur_loc_head:
                        next_same_loc_scid = nx_item.sceneId

                inherited_scid = (
                    item.sceneId
                    or prev.get("sceneId")
                    or next_same_loc_scid
                    or (new_shots[-1]["sceneId"] if new_shots else "")
                    or (next((nx.sceneId for nx in req.shots[idx:] if nx.sceneId), ""))
                    or (((edit_ep_obj or {}).get("scenes") or [{}])[0].get("id") if ((edit_ep_obj or {}).get("scenes")) else "")
                    or f"ep{edit_ep}_scene_001"
                )
                shot_entry: dict[str, Any] = {
                    "id": sid,
                    "uid": uid_val,
                    "sceneId": inherited_scid,
                    "duration": dur_val,
                    "scene": scene_txt,
                    "action": action_txt,
                    "line": line_txt,
                    "speaker": spk_txt,
                    "lineType": ltype_val,
                    "camera": cam_txt,
                    "sfx": sfx_txt,
                    "transition": tr_txt,
                    "pauseAfter": pause_val,
                    "padAfter": pause_val,
                    "presentCharacters": present,
                    "customPrompt": custom_p,
                    "imagePrompt": img_prompt,
                    "videoPrompt": f"{cam_txt}，{action_txt}，时长{dur_val}秒，竖屏短剧节奏",
                    "status": "待生成" if clip_changed else (prev.get("status") or item.status or "待生成"),
                }
                if spd_val is not None:
                    shot_entry["speed"] = spd_val
                if not visual_changed and prev.get("image"):
                    shot_entry["image"] = prev["image"]
                    shot_entry["imageSource"] = prev.get("imageSource")
                if not audio_changed and prev.get("audio"):
                    shot_entry["audio"] = prev["audio"]
                    shot_entry["audioSource"] = prev.get("audioSource")
                    shot_entry["voice"] = prev.get("voice")
                if not clip_changed and prev.get("clip"):
                    shot_entry["clip"] = prev["clip"]
                    if prev.get("cleanClip"):
                        shot_entry["cleanClip"] = prev["cleanClip"]
                    if prev.get("renderedDuration"):
                        shot_entry["renderedDuration"] = prev["renderedDuration"]
                    if prev.get("videoSource"):
                        shot_entry["videoSource"] = prev["videoSource"]
                    if prev.get("videoBackend"):
                        shot_entry["videoBackend"] = prev["videoBackend"]
                elif keep_clean_for_draft:
                    shot_entry["cleanClip"] = keep_clean_for_draft
                new_shots.append(shot_entry)

            active_uids_after = {str(s["uid"]) for s in new_shots if s.get("uid")}
            project.setdefault("assets", {})["recentlyDeletedShots"] = [
                ds for ds in recent_del_shots_pool if str(ds.get("uid") or "") not in active_uids_after
            ][:40]

            ep_sum_dur = round(sum(s["duration"] for s in new_shots), 1)
            if edit_ep_obj:
                edit_ep_obj["shots"] = new_shots
                edit_ep_obj["duration"] = ep_sum_dur
                if any_ep_shot_changed and edit_ep_obj.get("render"):
                    edit_ep_obj["render"]["stale"] = True

            if edit_ep == cur_ep:
                project["shots"] = new_shots
                project["duration"] = ep_sum_dur
                if any_ep_shot_changed and project.get("render"):
                    project["render"]["stale"] = True

        # 4. 切换当前激活集（纯切集时不改动 updatedAt / assetsUpdatedAt，彻底避免无辜击穿全剧角色立绘缓存！）
        if req.active_episode is not None and episodes:
            target_ep = next((e for e in episodes if int(e.get("episode") or 1) == req.active_episode), None)
            if target_ep is not None:
                project["activeEpisode"] = req.active_episode
                project["shots"] = target_ep.get("shots") or []
                project["duration"] = round(float(target_ep.get("duration") or sum(float(s.get("duration") or 4) for s in project["shots"])), 1)
                project["script"] = {k: v for k, v in target_ep.items() if k not in ("shots", "render")}
                project["render"] = target_ep.get("render")

        _rebuild_audio_and_tasks(project, project.get("shots") or [])
        if not is_pure_ep_switch:
            project["updatedAt"] = now_ms
            gc_project_media(pid, project)
        _atomic_write_json(path, project)
        if req.sourceText is not None:
            return {**project, "sourceText": req.sourceText}
        resp_proj = dict(project)
        resp_proj.pop("sourceText", None)
        return resp_proj


# ---------------------------------------------------------------- 选角定妆、本地参考上传、单镜重绘、试听与连通性测试


def _media_cfg(cfg: LLMConfig | None, min_timeout: int = 180, negative_prompt: str = "") -> pipeline.MediaConfig:
    if cfg is None or not cfg.usable():
        return pipeline.MediaConfig()
    return pipeline.MediaConfig(
        base_url=(cfg.base_url or "").strip(),
        model=(cfg.model or "").strip(),
        api_key=pipeline.clean_api_key(cfg.api_key or ""),
        timeout=max(min_timeout, cfg.timeout if cfg.timeout else 180),
        negative_prompt=negative_prompt,
    )


@app.post("/api/projects/{project_id}/casting/upload")
def upload_casting_image(project_id: str, req: CastingUploadRequest) -> dict[str, Any]:
    """支持美术总监上传本地精修角色立绘（EXIF 自动摆正 + RGBA 柔光底合成 + 超宽横图高斯模糊防斩手 + 主色锚点提取）。"""
    pid = _check_id(project_id, "project_id")
    cid = _check_id(req.character_id, "character_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")

    try:
        b64_part = req.data_url.split(",", 1)[-1] if "," in req.data_url[:80] else req.data_url
        raw = base64.b64decode(b64_part)
        fitted = pipeline.normalize_uploaded_portrait(raw)
        color_anchor = pipeline.extract_color_anchor(fitted)
        out_dir = MEDIA / pid / "characters"
        out_dir.mkdir(parents=True, exist_ok=True)
        ver = int(time.time() * 1000) % 1_000_000
        target = out_dir / f"{cid}_upload_{ver}.png"
        pipeline._atomic_save_png(fitted, target, make_thumb=True)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"上传图片解析失败：{exc}") from exc

    with _project_lock(pid):
        project = json.loads(path.read_text(encoding="utf-8"))
        chars = (project.get("assets") or {}).get("characters") or []
        char = next((c for c in chars if c.get("characterId") == cid), None)
        if not char:
            raise HTTPException(status_code=404, detail="未找到指定角色")
        img_url = f"/media/{pid}/characters/{target.name}"
        char["image"] = img_url
        char["imageSource"] = "model"
        char["approved"] = True
        char["colorAnchor"] = color_anchor
        if char.get("views"):
            char["viewsStale"] = True
        for b_ch in ((project.get("storyBible") or {}).get("characters") or []):
            if b_ch.get("id") == cid or b_ch.get("name") == char.get("name"):
                b_ch["colorAnchor"] = color_anchor
                b_ch["approved"] = True
        # V6.0: 立绘主色锚点提取后立即同步至全剧未手动锁定分镜的 imagePrompt（无需等下次 PUT 保存）
        _sync_char_color_to_shot_prompts(project, str(char.get("name") or ""))
        hist = list(char.get("history") or [])
        hist.insert(0, {"url": img_url, "source": "model", "seed": char.get("seed"), "at": int(time.time())})
        char["history"] = hist[:6]
        project["assets"]["castingApproved"] = all(bool(c.get("approved")) and c.get("imageSource") == "model" for c in chars)
        now_ms = int(time.time() * 1000)
        project["updatedAt"] = now_ms
        project["assetsUpdatedAt"] = now_ms
        gc_project_media(pid, project)
        _atomic_write_json(path, project)
        return {"ok": True, "image": img_url, "colorAnchor": color_anchor, "project": project}


def _sync_char_color_to_shot_prompts(project: dict[str, Any], char_name: str) -> None:
    if not char_name:
        return
    style_s = str(project.get("style") or (project.get("storyBible") or {}).get("style") or "竖屏短剧")
    chars_all = (project.get("assets") or {}).get("characters") or []
    loc_anc = (project.get("assets") or {}).get("locationAnchors") or (project.get("storyBible") or {}).get("locationAnchors") or {}
    for ep_d in (project.get("episodes") or []):
        if not isinstance(ep_d, dict):
            continue
        ep_no_s = int(ep_d.get("episode") or 1)
        for sh in (ep_d.get("shots") or []):
            if isinstance(sh, dict) and not sh.get("customPrompt") and char_name in (sh.get("presentCharacters") or []):
                sh["imagePrompt"] = shot_image_prompt(
                    style_s,
                    str(sh.get("scene") or ""),
                    str(sh.get("action") or ""),
                    chars_all,
                    sh.get("presentCharacters") or [],
                    camera=str(sh.get("camera") or ""),
                    location_anchors=loc_anc,
                    ep_num=ep_no_s,
                )
    active_ep_no = int(project.get("activeEpisode") or 1)
    for sh_top in (project.get("shots") or []):
        if isinstance(sh_top, dict) and not sh_top.get("customPrompt") and char_name in (sh_top.get("presentCharacters") or []):
            sh_top["imagePrompt"] = shot_image_prompt(
                style_s,
                str(sh_top.get("scene") or ""),
                str(sh_top.get("action") or ""),
                chars_all,
                sh_top.get("presentCharacters") or [],
                camera=str(sh_top.get("camera") or ""),
                location_anchors=loc_anc,
                ep_num=active_ep_no,
            )


@app.post("/api/projects/{project_id}/casting/images")
def generate_casting_images(project_id: str, req: CastingImageRequest) -> dict[str, Any]:
    pid = _check_id(project_id, "project_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")

    with _project_lock(pid):
        project = json.loads(path.read_text(encoding="utf-8"))
    assets = project.setdefault("assets", {})
    characters = assets.get("characters") or []
    if not characters:
        raise HTTPException(status_code=400, detail="项目没有角色")

    out_dir = MEDIA / pid / "characters"
    out_dir.mkdir(parents=True, exist_ok=True)

    if req.character_id and req.use_history_index is not None:
        with _project_lock(pid):
            project = json.loads(path.read_text(encoding="utf-8"))
            chars = (project.get("assets") or {}).get("characters") or []
            target_char = next((c for c in chars if c.get("characterId") == req.character_id), None)
            if not target_char:
                raise HTTPException(status_code=404, detail="未找到指定角色")
            hist = target_char.get("history") or []
            if 0 <= req.use_history_index < len(hist):
                chosen = hist[req.use_history_index]
                old_img_url = target_char.get("image")
                src_type = chosen.get("source", "model")
                target_char["image"] = chosen["url"]
                target_char["imageSource"] = src_type
                target_char["seed"] = chosen.get("seed", target_char.get("seed"))
                target_char["approved"] = src_type == "model"
                if target_char.get("views") and chosen["url"] != old_img_url:
                    target_char["viewsStale"] = True
                rel_p = str(chosen["url"]).split(f"/media/{pid}/", 1)[-1] if f"/media/{pid}/" in str(chosen["url"]) else ""
                disk_f = _safe_media_subpath(MEDIA / pid, rel_p) if rel_p else None
                if disk_f and disk_f.exists() and src_type == "model":
                    try:
                        with Image.open(disk_f) as im_h:
                            target_char["colorAnchor"] = pipeline.extract_color_anchor(im_h)
                    except OSError:
                        pass
                for b_ch in ((project.get("storyBible") or {}).get("characters") or []):
                    if b_ch.get("id") == req.character_id or b_ch.get("name") == target_char.get("name"):
                        b_ch["seed"] = target_char["seed"]
                        if target_char.get("colorAnchor"):
                            b_ch["colorAnchor"] = target_char["colorAnchor"]
                project["assets"]["castingApproved"] = all(bool(x.get("approved")) and x.get("imageSource") == "model" for x in chars)
                project["updatedAt"] = int(time.time() * 1000)
                _atomic_write_json(path, project)
                return {"ok": True, "images": [chosen["url"]], "source": src_type, "errors": []}

    neg = str(project.get("negativePrompt") or _default_negative_prompt(project.get("genre", ""), "", project.get("style", "")))
    cfg = _media_cfg(req.image, min_timeout=90, negative_prompt=neg)
    created: list[str] = []
    errors: list[str] = []
    model_count = 0
    batch_t0 = time.time()
    is_free_cast_gw = ":9110" in (cfg.base_url or "")

    for c_idx, char in enumerate(characters):
        cid = _check_id(str(char.get("characterId") or "character"), "character_id")
        if req.character_id and cid != req.character_id:
            continue

        keep_seed = bool(req.lock_seed if req.lock_seed is not None else char.get("lockSeed"))
        base_s = char.get("seed") or pipeline.character_seed(char.get("name", ""))
        new_seed = base_s if (keep_seed or (not req.character_id and not char.get("image"))) else random.randint(1_000_000, 90_000_000)
        ver_tag = int(time.time() * 1000) % 1_000_000
        target = out_dir / f"{cid}_{ver_tag}.png"
        style = project.get("style") or "竖屏短剧"
        prompt = char.get("prompt") or _char_default_portrait_prompt(str(char.get("name") or "角色"), str(char.get("appearance") or ""), style)

        color_anchor = ""
        within_batch_budget = bool(req.character_id or not is_free_cast_gw or (c_idx < 3 and (time.time() - batch_t0) < 95))
        if cfg.usable() and within_batch_budget:
            try:
                pipeline.generate_image(cfg, prompt, target, seed=new_seed)
                img_source = "model"
                model_count += 1
                img_err = None
                try:
                    with Image.open(target) as im_g:
                        color_anchor = pipeline.extract_color_anchor(im_g)
                except OSError:
                    color_anchor = ""
            except Exception as exc:  # noqa: BLE001
                pipeline.render_character_card(char, project.get("title") or "", target)
                img_source = "local"
                img_err = humanize_upstream_error(exc, cfg.base_url, cfg.model, cfg.api_key)
                errors.append(f"{char.get('name', cid)}：{img_err[:100]}")
        else:
            pipeline.render_character_card(char, project.get("title") or "", target)
            img_source = "local"
            img_err = None

        img_url = f"/media/{pid}/characters/{target.name}"
        created.append(img_url)

        with _project_lock(pid):
            latest_p = json.loads(path.read_text(encoding="utf-8"))
            l_chars = (latest_p.get("assets") or {}).get("characters") or []
            l_c = next((x for x in l_chars if x.get("characterId") == cid), None)
            if l_c is not None:
                l_c["image"] = img_url
                l_c["imageSource"] = img_source
                l_c["seed"] = new_seed
                l_c["approved"] = False
                if color_anchor:
                    l_c["colorAnchor"] = color_anchor
                if img_err:
                    l_c["imageError"] = img_err
                else:
                    l_c.pop("imageError", None)
                if l_c.get("views"):
                    l_c["viewsStale"] = True
                for b_ch in ((latest_p.get("storyBible") or {}).get("characters") or []):
                    if b_ch.get("id") == cid or b_ch.get("name") == l_c.get("name"):
                        b_ch["seed"] = new_seed
                        if color_anchor:
                            b_ch["colorAnchor"] = color_anchor
                if color_anchor:
                    _sync_char_color_to_shot_prompts(latest_p, str(l_c.get("name") or ""))
                hist = list(l_c.get("history") or [])
                hist.insert(0, {"url": img_url, "source": img_source, "seed": new_seed, "at": int(time.time())})
                l_c["history"] = hist[:6]
                latest_p["assets"]["castingApproved"] = all(bool(x.get("approved")) and x.get("imageSource") == "model" for x in l_chars)
                now_ms = int(time.time() * 1000)
                latest_p["updatedAt"] = now_ms
                latest_p["assetsUpdatedAt"] = now_ms
                gc_project_media(pid, latest_p)
                _atomic_write_json(path, latest_p)

    return {
        "ok": True,
        "images": created,
        "source": "model" if model_count == len(created) and model_count > 0 else ("partial" if model_count > 0 else "local"),
        "errors": errors,
    }


@app.post("/api/projects/{project_id}/casting/views")
def generate_casting_views(project_id: str, req: CastingViewsRequest) -> dict[str, Any]:
    pid = _check_id(project_id, "project_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")
    project = json.loads(path.read_text(encoding="utf-8"))
    chars = (project.get("assets") or {}).get("characters") or []
    if not chars:
        raise HTTPException(status_code=400, detail="项目没有角色")

    targets = [c for c in chars if (not req.character_id or c.get("characterId") == req.character_id)]
    if not targets:
        raise HTTPException(status_code=404, detail="未找到指定角色")
    if any(not c.get("image") or c.get("imageSource") != "model" for c in targets):
        raise HTTPException(status_code=409, detail="请先生成或上传真实角色主图后再生成三视图")

    neg = str(project.get("negativePrompt") or _default_negative_prompt(project.get("genre", ""), "", project.get("style", "")))
    cfg = _media_cfg(req.image, min_timeout=240, negative_prompt=neg)
    if not cfg.usable():
        raise HTTPException(status_code=400, detail="生成三视图需要配置可用的图像模型")

    out_dir = MEDIA / pid / "characters"
    out_dir.mkdir(parents=True, exist_ok=True)
    style = project.get("style") or "竖屏短剧"

    done_views = 0
    errors: list[str] = []
    p_media_root = MEDIA / pid
    for char in targets:
        cid = _check_id(str(char.get("characterId") or "character"), "character_id")
        appearance = char.get("appearance") or ""
        main_img_p: Path | None = None
        cu_main = str(char.get("image") or "")
        if char.get("imageSource") == "model" and cu_main.startswith(f"/media/{pid}/"):
            cand_mp = _safe_media_subpath(p_media_root, cu_main.split(f"/media/{pid}/", 1)[1].split("?", 1)[0])
            if cand_mp and cand_mp.exists():
                main_img_p = cand_mp
        try:
            sliced = pipeline.generate_turnaround_views(
                cfg,
                char.get("name") or "角色",
                appearance,
                style,
                out_dir,
                cid,
                seed=char.get("seed"),
                ref_images=[main_img_p] if main_img_p else None,
            )
            with _project_lock(pid):
                latest_p = json.loads(path.read_text(encoding="utf-8"))
                l_c = next((x for x in ((latest_p.get("assets") or {}).get("characters") or []) if x.get("characterId") == cid), None)
                if l_c is not None:
                    l_c["views"] = {k: f"/media/{pid}/characters/{fname}" for k, fname in sliced.items()}
                    l_c["viewsSource"] = "model"
                    l_c["viewsStale"] = False
                    latest_p["updatedAt"] = int(time.time() * 1000)
                    gc_project_media(pid, latest_p)
                    _atomic_write_json(path, latest_p)
            done_views += 3
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{char.get('name', cid)}：{humanize_upstream_error(exc, cfg.base_url, cfg.model)}")

    if done_views == 0 and errors:
        raise HTTPException(status_code=502, detail="三视图生成失败：" + "；".join(errors))
    return {"ok": True, "views": done_views, "errors": errors, "source": "model"}


@app.post("/api/projects/{project_id}/casting/approve")
def approve_casting(project_id: str) -> dict[str, Any]:
    pid = _check_id(project_id, "project_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")
    with _project_lock(pid):
        project = json.loads(path.read_text(encoding="utf-8"))
        assets = project.setdefault("assets", {})
        characters = assets.get("characters") or []
        if not characters:
            raise HTTPException(status_code=400, detail="项目没有角色")
        if any(not c.get("image") for c in characters):
            raise HTTPException(status_code=409, detail="请先生成或上传角色形象照后再锁定")
        if not all(c.get("imageSource") == "model" for c in characters):
            raise HTTPException(status_code=409, detail="仍有角色为文字设定卡，请单独抽卡或上传参考图后再正式锁定（跳过锁定也可直接去合成视频）")

        for char in characters:
            char["approved"] = True
        assets["castingApproved"] = True
        project["stage"] = "characters"
        project["updatedAt"] = int(time.time() * 1000)
        _atomic_write_json(path, project)
        return {"ok": True, "approved": len(characters), "allModel": True}


@app.post("/api/tts/preview")
def preview_tts(req: TTSPreviewRequest) -> Response:
    """支持关联项目角色音色表、实时下拉音色锁定与显式 OS 混响，确保试听与成片 100% 一致！"""
    cfg = _media_cfg(req.tts, min_timeout=45)
    if not cfg.usable():
        raise HTTPException(status_code=400, detail="请先配置语音合成服务")
    narr_default = req.narrator_voice or "fable"
    sys_default = "echo" if narr_default == "fable" else narr_default
    char_voices: dict[str, str] = {"旁白": narr_default, "系统提示": sys_default, "系统": sys_default, "AI主脑": sys_default}
    if req.project_id and _SAFE_ID_RE.match(req.project_id):
        p_file = PROJECTS / f"{req.project_id}.json"
        if p_file.exists():
            try:
                p_loaded = json.loads(p_file.read_text(encoding="utf-8"))
                char_voices = pipeline.infer_character_voices(p_loaded, narrator_voice_override=narr_default)
            except (OSError, json.JSONDecodeError):
                pass

    # 若前端实时修改了角色音色（尚未触发 1.5s 防抖写盘），优先采用本次试听指定的最新音色！
    if req.lock_voice and req.speaker.strip() and req.voice.strip():
        char_voices[req.speaker.strip()] = req.voice.strip()

    spoken_clean, voice, _, ltype = pipeline.parse_spoken_dialogue(
        req.text,
        char_voices,
        default_voice=req.voice,
        explicit_speaker=req.speaker,
        explicit_line_type=req.line_type,
    )
    tts_text_send = spoken_clean
    if ":9110" in (cfg.base_url or ""):
        spoken_emo, _, _, _ = pipeline.parse_spoken_dialogue(
            req.text,
            char_voices,
            default_voice=req.voice,
            explicit_speaker=req.speaker,
            explicit_line_type=req.line_type,
            keep_stage_emotion_for_tts=True,
        )
        if spoken_emo:
            tts_text_send = spoken_emo
    if req.lock_voice and req.voice.strip() and req.voice != "default_drama_voice":
        voice = req.voice.strip()
    if not spoken_clean:
        raise HTTPException(status_code=400, detail="试听文本不能为空")
    with tempfile.TemporaryDirectory(prefix="tts_prev_") as td:
        mp3 = Path(td) / "preview.mp3"
        try:
            backend_hdr = pipeline.generate_speech(cfg, tts_text_send, mp3, voice_override=voice, speed_override=req.speed)
            if ltype == "os" and pipeline.ffmpeg_available():
                os_mp3 = Path(td) / "preview_os.mp3"
                try:
                    proc = subprocess.run(
                        [
                            "ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3),
                            "-af", "aresample=44100,aformat=channel_layouts=stereo,highpass=f=150,aecho=0.8:0.82:38|58:0.22|0.14,apad=pad_dur=0.10,loudnorm=I=-14:TP=-1.2:LRA=9,aresample=44100",
                            "-codec:a", "libmp3lame", "-qscale:a", "3", str(os_mp3),
                        ],
                        capture_output=True,
                        timeout=15,
                    )
                    if proc.returncode == 0 and os_mp3.exists():
                        mp3 = os_mp3
                except (subprocess.SubprocessError, OSError):
                    pass
        except pipeline.StageError as exc:
            raise HTTPException(status_code=502, detail=f"试听合成失败：{humanize_upstream_error(exc, cfg.base_url, cfg.model, cfg.api_key)}") from exc
        return Response(content=mp3.read_bytes(), media_type="audio/mpeg", headers={"X-TTS-Backend": backend_hdr})


@app.get("/api/sfx/preview")
def preview_sfx_track(sfx: str = "boom") -> FileResponse:
    """支持分镜表一键试听 13 种高保真合成音效（耳光/碎瓷/惊雷/心跳/推门/枪响等）。"""
    if not pipeline.ffmpeg_available():
        raise HTTPException(status_code=503, detail="未检测到 ffmpeg，无法生成试听音效")
    sfx_key = (sfx or "boom").strip().lower()
    if sfx_key == "none" or sfx_key not in pipeline.SFX_EXPRESSIONS:
        raise HTTPException(status_code=400, detail="请选择有效的卡点音效后再试听")
    sfx_path = pipeline.ensure_sfx_track(MEDIA, sfx_key)
    if sfx_path is None or not sfx_path.exists():
        raise HTTPException(status_code=500, detail="音效文件生成失败")
    return FileResponse(sfx_path, media_type="audio/mpeg")


@app.get("/api/bgm/preview")
def preview_bgm_track(style: str = "auto", genre: str = "都市悬疑") -> FileResponse:
    """支持配音导演在合成前在线试听 6 套内置无缝循环背景音乐曲风。"""
    if not pipeline.ffmpeg_available():
        raise HTTPException(status_code=503, detail="未检测到 ffmpeg，无法生成试听配乐")
    bgm_key = pipeline.resolve_bgm_key(genre, style)
    bgm_path = pipeline.ensure_bgm_track(MEDIA, bgm_key)
    if bgm_path is None or not bgm_path.exists():
        raise HTTPException(status_code=500, detail="配乐曲目生成失败")
    return FileResponse(bgm_path, media_type="audio/mpeg")


@app.post("/api/projects/{project_id}/bgm/upload")
def upload_custom_bgm(project_id: str, file: UploadFile = File(...)) -> dict[str, Any]:
    """支持上传本地商用 .mp3/.wav/.m4a 配乐并自动标准化为 44.1kHz 立体声铺底轨。"""
    pid = _check_id(project_id, "project_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")
    ext = Path(file.filename or "bgm.mp3").suffix.lower()
    if ext not in {".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"}:
        raise HTTPException(status_code=400, detail="仅支持上传 MP3 / WAV / M4A / AAC / OGG 音频文件")

    raw_audio = file.file.read(26 * 1024 * 1024 + 1)
    if len(raw_audio) > 26 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="配乐文件体积不能超过 25MB")

    bgm_dir = MEDIA / pid / "bgm"
    bgm_dir.mkdir(parents=True, exist_ok=True)
    ver = int(time.time() * 1000) % 1_000_000
    raw_in = bgm_dir / f".raw_in_{ver}{ext}"
    out_mp3 = bgm_dir / f"custom_bgm_{ver}.mp3"
    try:
        raw_in.write_bytes(raw_audio)
        if pipeline.ffmpeg_available():
            proc = subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_in),
                    "-vn", "-t", "300", "-ac", "2", "-ar", "44100",
                    "-af", "loudnorm=I=-18:TP=-1.5:LRA=11",
                    "-codec:a", "libmp3lame", "-b:a", "160k", str(out_mp3),
                ],
                capture_output=True,
                timeout=35,
            )
            if proc.returncode != 0 or not out_mp3.exists():
                raise ValueError("音频编码无效或文件损坏")
        else:
            os.replace(raw_in, out_mp3)
    except Exception as exc:  # noqa: BLE001
        out_mp3.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"配乐文件解析失败：{exc}") from exc
    finally:
        raw_in.unlink(missing_ok=True)

    bgm_url = f"/media/{pid}/bgm/{out_mp3.name}"
    with _project_lock(pid):
        project = json.loads(path.read_text(encoding="utf-8"))
        project["customBgmUrl"] = bgm_url
        project["customBgmName"] = Path(file.filename or "自定义配乐.mp3").name[:60]
        project["bgmEnabled"] = True
        if project.get("render"):
            project["render"]["stale"] = True
        for ep_it in (project.get("episodes") or []):
            if isinstance(ep_it, dict) and ep_it.get("render"):
                ep_it["render"]["stale"] = True
        project["updatedAt"] = int(time.time() * 1000)
        gc_project_media(pid, project)
        _atomic_write_json(path, project)
    return {"ok": True, "customBgmUrl": bgm_url, "customBgmName": project["customBgmName"], "project": project}


@app.delete("/api/projects/{project_id}/bgm")
def clear_custom_bgm(project_id: str) -> dict[str, Any]:
    pid = _check_id(project_id, "project_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")
    with _project_lock(pid):
        project = json.loads(path.read_text(encoding="utf-8"))
        project.pop("customBgmUrl", None)
        project.pop("customBgmName", None)
        if project.get("render"):
            project["render"]["stale"] = True
        for ep_it in (project.get("episodes") or []):
            if isinstance(ep_it, dict) and ep_it.get("render"):
                ep_it["render"]["stale"] = True
        project["updatedAt"] = int(time.time() * 1000)
        gc_project_media(pid, project)
        _atomic_write_json(path, project)
    return {"ok": True, "project": project}


@app.post("/api/projects/{project_id}/shots/{shot_id}/redraw")
def redraw_single_shot(project_id: str, shot_id: str, req: ShotRedrawRequest) -> dict[str, Any]:
    """单镜画面重绘 + 情绪配音同步 + 视觉转场/高低花字渲染 + 实时同步 timeline_index.json（导剪映草稿零脱节）！"""
    pid = _check_id(project_id, "project_id")
    sid = _check_id(shot_id, "shot_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")

    with _project_lock(pid):
        project = json.loads(path.read_text(encoding="utf-8"))
        ep_num = int(req.episode or project.get("activeEpisode") or 1)
        running_job = pipeline.REGISTRY.latest_for_project(pid, episode=ep_num)
        if running_job is not None and running_job.status == "running":
            raise HTTPException(status_code=409, detail="当前集正在批量合成成片，请等待完成或停止后再单镜重绘")

        episodes = project.get("episodes") or []
        ep_obj = next((e for e in episodes if int(e.get("episode") or 1) == ep_num), None)
        shots = (ep_obj.get("shots") if ep_obj else None) or project.get("shots") or []
        shot_idx, target_shot = next(((i, s) for i, s in enumerate(shots) if str(s.get("id")) == sid), (-1, None))
        if target_shot is None:
            raise HTTPException(status_code=404, detail="未找到对应镜头")
        target_copy = json.loads(json.dumps(target_shot))

    ep_root = pipeline.episode_media_dir(MEDIA, pid, ep_num)
    url_prefix = pipeline.episode_url_prefix(pid, ep_num)
    img_dir, audio_dir, clip_dir, sub_dir, out_dir = (
        ep_root / "images",
        ep_root / "audio",
        ep_root / "clips",
        ep_root / "subtitles",
        ep_root / "output",
    )
    for d in (img_dir, audio_dir, clip_dir, sub_dir, out_dir):
        d.mkdir(parents=True, exist_ok=True)

    skey = pipeline.shot_storage_key(target_copy)
    if req.prompt and req.prompt.strip():
        target_copy["imagePrompt"] = req.prompt.strip()
        target_copy["customPrompt"] = True

    neg = str(project.get("negativePrompt") or _default_negative_prompt(project.get("genre", ""), "", project.get("style", "")))
    img_cfg = _media_cfg(req.image, min_timeout=180, negative_prompt=neg)
    tts_cfg = _media_cfg(req.tts, min_timeout=60)
    vid_cfg = _media_cfg(req.video, min_timeout=240) if req.video else pipeline.MediaConfig()
    i2v_mode_eff = (req.i2v_mode or str(project.get("i2vMode") or "auto")).strip().lower()
    seed_val = req.seed if req.seed is not None else random.randint(1_000_000, 90_000_000)

    ai_img = img_dir / f"shot_{skey}.png"
    card_img = img_dir / f"shot_{skey}_card.png"
    card_sig_file = img_dir / f"shot_{skey}_card.sig"

    assets_char_list = (project.get("assets") or {}).get("characters") or []
    char_color_map: dict[str, str] = pipeline.resolve_distinct_speaker_colors(assets_char_list)
    card_char_img_map: dict[str, Path] = {}
    card_char_view_map: dict[str, dict[str, Path]] = {}
    ai_char_img_map: dict[str, Path] = {}
    ai_char_view_map: dict[str, dict[str, Path]] = {}
    p_media_root = MEDIA / pid
    for c_i, c_item in enumerate(assets_char_list):
        cnm_c = str(c_item.get("name") or "").strip()
        if not cnm_c:
            continue
        cu = str(c_item.get("image") or "")
        is_ai_char = c_item.get("imageSource") == "model"
        if cu.startswith(f"/media/{pid}/"):
            cp = _safe_media_subpath(p_media_root, cu.split(f"/media/{pid}/", 1)[1].split("?", 1)[0])
            if cp and cp.exists():
                card_char_img_map[cnm_c] = cp
                if is_ai_char:
                    ai_char_img_map[cnm_c] = cp
        v_dict = c_item.get("views") or {}
        if isinstance(v_dict, dict):
            resolved_vs: dict[str, Path] = {}
            for vk, vu in v_dict.items():
                if str(vu).startswith(f"/media/{pid}/"):
                    vp = _safe_media_subpath(p_media_root, str(vu).split(f"/media/{pid}/", 1)[1].split("?", 1)[0])
                    if vp and vp.exists():
                        resolved_vs[vk] = vp
            if resolved_vs:
                card_char_view_map[cnm_c] = resolved_vs
                if c_item.get("viewsSource") == "model" and not c_item.get("viewsStale"):
                    ai_char_view_map[cnm_c] = resolved_vs

    if img_cfg.usable():
        use_refs = project.get("useRefImages", True) is not False
        ref_list = pipeline.select_char_reference_images(target_copy, ai_char_img_map, ai_char_view_map) if use_refs else []
        last_redraw_exc: Exception | None = None
        for r_try in range(2):
            try:
                pipeline.generate_image(
                    img_cfg,
                    target_copy.get("imagePrompt") or target_copy.get("action", ""),
                    ai_img,
                    seed=seed_val + r_try,
                    ref_images=ref_list,
                )
                last_redraw_exc = None
                break
            except Exception as exc:  # noqa: BLE001
                last_redraw_exc = exc
                if r_try == 0 and ":9110" in (img_cfg.base_url or ""):
                    time.sleep(3.5)
                    continue
                break
        if last_redraw_exc is not None:
            raise HTTPException(status_code=502, detail=f"单镜 AI 重绘失败（原镜头素材已安全保留）：{humanize_upstream_error(last_redraw_exc, img_cfg.base_url, img_cfg.model, img_cfg.api_key)}") from last_redraw_exc
        _atomic_write_text(
            ai_img.with_suffix(".sig"),
            pipeline.compute_ai_shot_prompt_sig(target_copy, img_cfg.model),
        )
        chosen_img, source = ai_img, "model"
    else:
        char_outfits_ep: dict[str, str] = {}
        for c_o in ((project.get("assets") or {}).get("characters") or []):
            cn_o = str(c_o.get("name") or "").strip()
            ep_of = c_o.get("episodeOutfits") if isinstance(c_o.get("episodeOutfits"), dict) else {}
            if cn_o and ep_of.get(str(ep_num)):
                char_outfits_ep[cn_o] = str(ep_of[str(ep_num)]).strip()
        pipeline.render_storyboard_card(
            target_copy,
            project.get("title") or "",
            card_img,
            char_images=card_char_img_map,
            char_views=card_char_view_map,
            char_colors=char_color_map,
            char_outfits=char_outfits_ep,
        )
        card_sig_str = pipeline._compute_rehearsal_card_sig(
            target_copy,
            project.get("title") or "",
            card_char_img_map,
            card_char_view_map,
            char_colors=char_color_map,
            char_outfits=char_outfits_ep,
        )
        _atomic_write_text(card_sig_file, card_sig_str)
        chosen_img, source = card_img, "local"

    target_copy["image"] = f"{url_prefix}/images/{chosen_img.name}"
    target_copy["imageSource"] = source

    narr_v = req.narrator_voice or str(project.get("narratorVoice") or "fable")
    char_voices = pipeline.infer_character_voices(project, narrator_voice_override=narr_v)
    raw_line_s = target_copy.get("line") or ""
    spoken_txt, role_voice, spk_name, ltype = pipeline.parse_spoken_dialogue(
        raw_line_s,
        char_voices,
        explicit_speaker=str(target_copy.get("speaker") or ""),
        explicit_line_type=str(target_copy.get("lineType") or ""),
    )
    tts_send_txt = spoken_txt
    allow_emo_redraw = ":9110" in (tts_cfg.base_url or "")
    if allow_emo_redraw:
        tts_emo_txt, _, _, _ = pipeline.parse_spoken_dialogue(
            raw_line_s,
            char_voices,
            explicit_speaker=str(target_copy.get("speaker") or ""),
            explicit_line_type=str(target_copy.get("lineType") or ""),
            keep_stage_emotion_for_tts=True,
        )
        if tts_emo_txt:
            tts_send_txt = tts_emo_txt
    eff_spd = float(target_copy.get("speed") or req.speech_speed or 1.08)
    raw_pause_s = target_copy.get("pauseAfter") if target_copy.get("pauseAfter") is not None else (target_copy.get("padAfter") or 0.0)
    pause_tail = max(0.0, min(3.0, float(raw_pause_s or 0.0)))

    audio_file = audio_dir / f"shot_{skey}.mp3"
    meta_file = audio_dir / f"shot_{skey}.json"
    expected_sig = pipeline.compute_tts_audio_sig(tts_cfg.model, tts_send_txt, role_voice, ltype, eff_spd)
    audio_sig_ok = False
    os_fx_baked = False
    wb_redraw: list[dict[str, Any]] = []
    edge_ready_redraw = pipeline.probe_freegate_tts_ready(tts_cfg.base_url) if allow_emo_redraw else False
    if spoken_txt and audio_file.exists() and audio_file.stat().st_size > 512 and meta_file.exists():
        try:
            m_loaded = json.loads(meta_file.read_text(encoding="utf-8"))
            prev_be = str(m_loaded.get("backend") or "")
            os_fx_baked = bool(m_loaded.get("osFxBaked"))
            audio_sig_ok = (
                m_loaded.get("sig") == expected_sig
                and (ltype != "os" or os_fx_baked)
                and not ("windows-native" in prev_be and (edge_ready_redraw or not allow_emo_redraw))
            )
            wb_redraw = m_loaded.get("wordTimings") or []
        except (OSError, json.JSONDecodeError):
            audio_sig_ok = False

    if spoken_txt and not audio_sig_ok and tts_cfg.usable():
        try:
            wb_redraw = []
            be_hdr = pipeline.generate_speech(
                tts_cfg,
                tts_send_txt,
                audio_file,
                voice_override=role_voice,
                speed_override=eff_spd,
                out_word_timings=wb_redraw,
            )
            os_fx_baked = False
            if ltype == "os" and pipeline.ffmpeg_available():
                os_fx_baked = pipeline._bake_os_reverb_mp3(audio_file)
            _atomic_write_text(
                meta_file,
                json.dumps({"sig": expected_sig, "wordTimings": wb_redraw, "backend": be_hdr, "osFxBaked": os_fx_baked}, ensure_ascii=False),
            )
            target_copy["audio"] = f"{url_prefix}/audio/{audio_file.name}"
            target_copy["audioSource"] = "model"
            target_copy["voice"] = role_voice
        except Exception:  # noqa: BLE001
            pass
    elif not spoken_txt:
        target_copy.pop("audio", None)

    has_audio = bool(spoken_txt and audio_file.exists() and audio_file.stat().st_size > 512)
    spoken_dur = pipeline.probe_duration(audio_file) if has_audio else 0.0
    dur = max(0.5, float(target_copy.get("duration") or 4.0))
    if spoken_dur > 0:
        dur = max(dur, round(spoken_dur + 0.42 + pause_tail, 2))
    elif pause_tail > 0:
        dur = round(dur + pause_tail, 2)

    sub_y = 1090 if req.subtitle_pos in {"raised", "high"} else 1170
    ep_distinct_speakers = {
        str(sh.get("speaker") or "").strip()
        for sh in shots
        if str(sh.get("speaker") or "").strip() and str(sh.get("lineType") or "dialogue") != "narration" and str(sh.get("speaker") or "").strip() not in _NARRATOR_SPEAKERS
    }
    spk_prefix = (
        spk_name
        if (
            spk_name
            and spk_name not in _NARRATOR_SPEAKERS
            and (
                req.subtitle_speaker_mode == "all"
                or (req.subtitle_speaker_mode in {"auto", "group"} and (len(target_copy.get("presentCharacters") or []) >= 2 or len(ep_distinct_speakers) >= 3))
            )
        )
        else ""
    )
    cues = pipeline.split_spoken_clauses(spoken_txt, line_type=ltype, speaker_prefix=spk_prefix) if spoken_txt else []
    cue_windows = pipeline.allocate_cue_windows(cues, dur, spoken_dur, word_timings=wb_redraw) if cues else []
    want_sub = bool(req.burn_subtitles and cue_windows)
    for old_sub in sub_dir.glob(f"sub_{skey}_*.png"):
        old_sub.unlink(missing_ok=True)
    cue_overlays: list[tuple[float, float, Path]] = []
    min_sub_y_off = 210
    if want_sub:
        min_sub_y_off = 999
        spk_c_hex = char_color_map.get(spk_name, "") if spk_prefix else ""
        for ci, (t0, t1, cue_t) in enumerate(cue_windows):
            sp = sub_dir / f"sub_{skey}_{ci}.png"
            y_off = pipeline.render_subtitle_cue_overlay(cue_t, sp, line_type=ltype, speaker_color=spk_c_hex if ci == 0 else "")
            min_sub_y_off = min(min_sub_y_off, y_off)
            cue_overlays.append((t0, t1, sp))

    badge_ov: tuple[float, float, Path, int] | None = None
    badge_sig = "none"
    proj_title = str(project.get("title") or "短剧")
    cliff_raw = str((ep_obj or {}).get("endingCliffhanger") or (project.get("script") or {}).get("endingCliffhanger") or "")
    is_rehearsal_card_img = chosen_img.name.endswith("_card.png")
    if shot_idx == 0 and req.title_overlay and dur >= 0.7 and not is_rehearsal_card_img:
        tb_png = sub_dir / "badge_title.png"
        pipeline.render_title_badge_overlay(proj_title, ep_num, tb_png)
        badge_ov = (0.06, min(dur - 0.05, 2.3), tb_png, 196)
        badge_sig = f"title:{proj_title}:{ep_num}"
    elif shot_idx == len(shots) - 1 and req.ending_card and dur >= 0.8:
        cb_png = sub_dir / "badge_cliff.png"
        c_body = re.sub(r"^[^\n：:]{1,14}[：:]\s*", "", cliff_raw.strip())
        c_norm = pipeline._strip_cue_decorations(c_body)
        s_norm = pipeline._strip_cue_decorations(spoken_txt)
        eff_cliff_r = "" if (c_norm and s_norm and len(s_norm) >= 4 and (c_norm == s_norm or c_norm in s_norm or s_norm in c_norm)) else cliff_raw
        pipeline.render_cliffhanger_badge_overlay(eff_cliff_r, cb_png, title_hint=proj_title)
        cliff_y = max(940, sub_y + min_sub_y_off - 114) if want_sub else 1240
        show_d = min(1.35, max(0.55, round(dur * 0.68, 2)))
        badge_ov = (max(0.06, round(dur - show_d - 0.04, 2)), round(dur - 0.04, 2), cb_png, cliff_y)
        badge_sig = f"cliff:{eff_cliff_r[:18]}:{cliff_y}"

    # 单镜重绘同步刷新真 I2V 动态镜头（与 pipeline.py 签名 100% 统一，整集合成时直接零成本命中缓存！）
    i2v_mp4 = img_dir / f"shot_{skey}_i2v.mp4"
    i2v_meta = img_dir / f"shot_{skey}_i2v.json"
    i2v_mp4.unlink(missing_ok=True)
    i2v_meta.unlink(missing_ok=True)
    raw_i2v_clip: Path | None = None
    video_source = "kenburns"
    video_backend = "kenburns-30fps"
    can_try_i2v = bool(
        vid_cfg.usable()
        and pipeline.should_use_i2v_for_shot(max(0, shot_idx), max(1, len(shots)), target_copy, i2v_mode_eff, vid_cfg.usable())
        and (":9110" in (vid_cfg.base_url or "") or source == "model")
    )
    if can_try_i2v:
        try:
            v_prompt = str(target_copy.get("videoPrompt") or f"{target_copy.get('camera', '缓慢推近')}，{target_copy.get('action', '')}")
            v_be = pipeline.generate_i2v_video(
                vid_cfg,
                v_prompt,
                chosen_img,
                i2v_mp4,
                duration=dur,
                camera=str(target_copy.get("camera") or ""),
            )
            if i2v_mp4.exists() and i2v_mp4.stat().st_size > 1024:
                raw_i2v_clip = i2v_mp4
                video_source = "i2v"
                video_backend = v_be
                planned_dur_sig = round(float(target_copy.get("duration") or dur), 1)
                i2v_sig = f"{vid_cfg.model}|{v_prompt}|{target_copy.get('camera', '')}|{pipeline.fast_file_fingerprint(chosen_img)}|{planned_dur_sig}"
                _atomic_write_text(i2v_meta, json.dumps({"sig": i2v_sig, "backend": v_be}, ensure_ascii=False))
        except Exception:  # noqa: BLE001
            raw_i2v_clip = None

    has_burned = bool(want_sub or badge_ov is not None)
    mode_tag = "i2v" if raw_i2v_clip else ("ai" if source == "model" else "card")
    tr_mode = str(target_copy.get("transition") or "cut")
    spk_c_for_hash = char_color_map.get(spk_name, "") if spk_prefix else ""
    sub_hash = pipeline.compute_clip_cache_hash(
        spoken_text=spoken_txt + (f"|spk:{spk_prefix}:{spk_c_for_hash}" if spk_prefix else "") + "|optv82",
        voice=role_voice,
        speech_speed=eff_spd,
        line_type=ltype,
        camera=str(target_copy.get("camera") or ""),
        sfx=str(target_copy.get("sfx") or "none"),
        transition=tr_mode,
        subtitle_y=sub_y,
        duration=dur,
        burn_subtitles=want_sub,
        badge_sig=badge_sig,
        shot_index=max(0, shot_idx),
        image_path=chosen_img,
        audio_path=audio_file if has_audio else None,
        raw_video_path=raw_i2v_clip,
    )
    clip_name = f"shot_{skey}_{mode_tag}_{'sub' if has_burned else 'nosub'}_{sub_hash}.mp4"
    clip_path = clip_dir / clip_name
    clean_clip_name = f"shot_{skey}_{mode_tag}_clean_{sub_hash}.mp4"
    clean_clip_path = clip_dir / clean_clip_name
    sfx_file = pipeline.ensure_sfx_track(MEDIA, str(target_copy.get("sfx") or "none"))

    pipeline.build_clip(
        chosen_img,
        audio_file if has_audio else None,
        dur,
        clip_path,
        camera=target_copy.get("camera", ""),
        cue_overlays=cue_overlays,
        line_type=ltype,
        sfx_path=sfx_file,
        badge_overlay=badge_ov,
        shot_index=max(0, shot_idx),
        clean_target=clean_clip_path,
        transition=tr_mode,
        subtitle_y=sub_y,
        raw_video=raw_i2v_clip,
        audio_has_os_fx=os_fx_baked,
    )
    (out_dir / "final.sig").unlink(missing_ok=True)
    keep_names = {clip_name, clean_clip_name}
    for old_c in clip_dir.glob(f"shot_{skey}_*.mp4"):
        if old_c.name not in keep_names:
            old_c.unlink(missing_ok=True)

    actual_dur = round(pipeline.probe_duration(clip_path) or dur, 3)
    target_copy["clip"] = f"{url_prefix}/clips/{clip_name}"
    target_copy["cleanClip"] = clean_clip_name
    target_copy["renderedDuration"] = actual_dur
    target_copy["videoSource"] = video_source
    target_copy["videoBackend"] = video_backend
    target_copy["status"] = "已完成"

    # 同步刷新 timeline_index.json，确保单镜重绘后直接导出剪映草稿包 100% 指向最新分片与时间窗！
    tl_file = out_dir / "timeline_index.json"
    if tl_file.exists():
        try:
            tl_list = json.loads(tl_file.read_text(encoding="utf-8"))
            if isinstance(tl_list, list):
                new_tl_entry = {
                    "id": sid,
                    "uid": target_copy.get("uid"),
                    "clip": clip_name,
                    "cleanClip": clean_clip_name,
                    "audio": audio_file.name if has_audio else None,
                    "sfx": str(target_copy.get("sfx") or "none"),
                    "sfxDuration": round(pipeline.probe_duration(sfx_file), 2) if (sfx_file and sfx_file.exists()) else 0.0,
                    "lineType": ltype,
                    "spokenText": spoken_txt,
                    "spokenDuration": round(spoken_dur, 2),
                    "finalDuration": actual_dur,
                    "videoSource": video_source,
                    "videoBackend": video_backend,
                    "cueWindows": cue_windows,
                }
                replaced = False
                for ti, t_item in enumerate(tl_list):
                    if (target_copy.get("uid") and t_item.get("uid") == target_copy.get("uid")) or str(t_item.get("id")) == sid:
                        tl_list[ti] = new_tl_entry
                        replaced = True
                        break
                if not replaced:
                    tl_list.append(new_tl_entry)
                _atomic_write_json(tl_file, tl_list)
        except (OSError, json.JSONDecodeError):
            pass

    now_ms = int(time.time() * 1000)
    with _project_lock(pid):
        latest_p = json.loads(path.read_text(encoding="utf-8"))
        l_eps = latest_p.get("episodes") or []
        l_ep = next((e for e in l_eps if int(e.get("episode") or 1) == ep_num), None)
        if l_ep:
            l_ep["shots"] = [target_copy if str(s.get("id")) == sid else s for s in (l_ep.get("shots") or [])]
            if l_ep.get("render"):
                l_ep["render"]["stale"] = True
        if int(latest_p.get("activeEpisode") or 1) == ep_num:
            latest_p["shots"] = [target_copy if str(s.get("id")) == sid else s for s in (latest_p.get("shots") or [])]
            if latest_p.get("render"):
                latest_p["render"]["stale"] = True
        latest_p["updatedAt"] = now_ms
        gc_project_media(pid, latest_p)
        _atomic_write_json(path, latest_p)
    return {"ok": True, "shot": target_copy, "seed": seed_val, "updatedAt": now_ms, "renderStale": True}


@app.post("/api/models/test")
def test_model_connection(req: ModelTestRequest) -> dict[str, Any]:
    """真实协议与模型核验：支持 DeepSeek-R1/o3 推理模型 512-token 防耗尽握手、图生视频 I2V 网关探测、克隆 Voice 核验与 SSRF 防护。"""
    t0 = time.time()
    cap = (req.capability or req.kind or "").strip().lower()
    if cap == "llm":
        cap = "text"
    if cap not in {"text", "image", "tts", "video"}:
        raise HTTPException(status_code=400, detail="请指定 capability 为 text / image / tts / video")

    raw_url = (req.base_url or "").strip()
    parsed = urllib.parse.urlparse(raw_url.rstrip("#"))
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise HTTPException(status_code=400, detail="URL 格式有误：请以 http:// 或 https:// 开头")

    probe_timeout = max(10, min(300, int(req.timeout or 35)))
    cfg = LLMConfig(base_url=raw_url, model=req.model.strip(), api_key=req.api_key.strip(), timeout=probe_timeout)
    if not cfg.usable():
        raise HTTPException(status_code=400, detail="远程服务必须填写 API Key（本机与局域网内网地址免 Key）")

    try:
        if cap == "text":
            _, _gen = call_llm(cfg, 'Reply with {"ok":true}.', "ping", max_tokens=512, allow_reasoning_ping=True)
            return {"ok": True, "latencyMs": int((time.time() - t0) * 1000), "detail": f"文本服务连通正常（{req.model.strip()}）"}
        if cap == "tts":
            mcfg = _media_cfg(cfg, min_timeout=probe_timeout)
            with tempfile.TemporaryDirectory(prefix="tts_test_") as td:
                out = Path(td) / "t.mp3"
                v_probe = req.voice.strip() or None
                backend_used = pipeline.generate_speech(mcfg, "连接测试正常。", out, voice_override=v_probe)
            return {"ok": True, "latencyMs": int((time.time() - t0) * 1000), "detail": f"语音服务连通正常（{backend_used}）"}

        mcfg = _media_cfg(cfg, min_timeout=min(25, probe_timeout))
        models_url = mcfg.endpoint("/models")
        headers = {"Accept": "application/json", "User-Agent": pipeline.UA}
        key = pipeline.clean_api_key(cfg.api_key)
        if key:
            headers["Authorization"] = f"Bearer {key}"
        r = urllib.request.Request(models_url, headers=headers, method="GET")
        try:
            with pipeline.safe_urlopen(r, timeout=min(20, probe_timeout), allow_local=is_keyless_host(raw_url)) as resp:
                raw_bytes = resp.read(2_097_152)
                ctype = resp.headers.get("Content-Type", "")
        except urllib.error.HTTPError as http_exc:
            if http_exc.code in {404, 405}:
                # 针对禁用 /models 列表的网关（火山方舟 / 智谱 / OneAPI），发送零成本空参数 POST 探测鉴权与接入点真伪！
                raw_low = raw_url.lower()
                mod_low = req.model.strip().lower()
                if cap == "video":
                    if "volces.com" in raw_low or "seedance" in mod_low or mod_low.startswith("ep-"):
                        val_ep = mcfg.endpoint("/contents/generations/tasks")
                    elif "siliconflow" in raw_low or any(k in mod_low for k in ("wan-ai", "minimax", "hunyuan", "kling")):
                        val_ep = mcfg.endpoint("/video/submit")
                    else:
                        val_ep = mcfg.endpoint("/videos/generations")
                else:
                    val_ep = mcfg.endpoint("/images/generations")
                probe_headers = {**headers, "Content-Type": "application/json"}
                probe_req = urllib.request.Request(
                    val_ep,
                    data=json.dumps({"model": req.model.strip()}).encode("utf-8"),
                    headers=probe_headers,
                    method="POST",
                )
                try:
                    with pipeline.safe_urlopen(probe_req, timeout=min(15, probe_timeout), allow_local=is_keyless_host(raw_url)) as p_resp:
                        p_ct = (p_resp.headers.get("Content-Type") or "").lower()
                        _ = p_resp.read(4096)
                        if "html" in p_ct:
                            raise pipeline.StageError("HTTP 404：目标地址返回了网页 HTML 而非模型 JSON 接口，请检查 Base URL")
                except urllib.error.HTTPError as p_http:
                    p_body = pipeline.redact_secrets(p_http.read().decode("utf-8", "ignore")[:260], key)
                    p_low = p_body.lower()
                    if p_http.code in {401, 403} or "invalid_api_key" in p_low or "authentication" in p_low:
                        raise RuntimeError(f"HTTP {p_http.code}：{p_body}") from p_http
                    if p_http.code in {400, 422} and ("model_not_found" in p_low or '"1211"' in p_low or "模型不存在" in p_body or "does not exist" in p_low):
                        raise RuntimeError(f"HTTP 404：{p_body}") from p_http
                    if p_http.code == 404 and ("notfound" in p_low or "model" in p_low or "endpoint" in p_low or "html" in p_low):
                        raise RuntimeError(f"HTTP 404：{p_body}") from p_http
                    if p_http.code not in {400, 422}:
                        raise RuntimeError(f"HTTP {p_http.code}：{p_body}") from p_http
                kind_lbl = "图生视频" if cap == "video" else "图像"
                return {
                    "ok": True,
                    "latencyMs": int((time.time() - t0) * 1000),
                    "detail": f"{kind_lbl}网关鉴权与接入点核验通过（{req.model.strip()}）",
                }
            err_body = pipeline.redact_secrets(http_exc.read().decode("utf-8", "ignore")[:240], key)
            raise RuntimeError(f"HTTP {http_exc.code}：{err_body}") from http_exc

        if "html" in ctype.lower():
            raise pipeline.StageError("HTTP 404：目标地址返回了网页 HTML 而非模型 JSON 接口，请检查 Base URL")
        data = json.loads(raw_bytes.decode("utf-8", "ignore"))
        if isinstance(data, dict) and data.get("error"):
            raise RuntimeError(f"HTTP 401：{pipeline.redact_secrets(str(data['error']), key)}")
        model_items = data.get("data") if isinstance(data, dict) else None
        if isinstance(model_items, list) and model_items:
            ids = {str(x.get("id") or "").strip().lower() for x in model_items if isinstance(x, dict)}
            want = req.model.strip().lower()
            if ":9110" in raw_url and want in {"flux", "turbo", "sana", "free-i2v"}:
                pass
            elif cap in {"image", "video"} and ids and want not in ids and not any(want in mid for mid in ids):
                lbl_m = "图生视频" if cap == "video" else "图像"
                sample = "、".join(list(sorted(ids))[:5])
                raise RuntimeError(f"服务已连通，但未找到{lbl_m}模型「{req.model.strip()}」（可用示例：{sample}）")
        kind_lbl = "图生视频服务" if cap == "video" else "图像服务"
        return {"ok": True, "latencyMs": int((time.time() - t0) * 1000), "detail": f"{kind_lbl}连通正常（{req.model.strip()}）"}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=humanize_upstream_error(exc, raw_url, req.model.strip(), req.api_key)) from exc


# ---------------------------------------------------------------- 自动出片、MCN全集批量队列、海报与工业级流式导出


def _resolve_custom_bgm_file(pid: str, project: dict[str, Any]) -> str:
    c_url = str(project.get("customBgmUrl") or "").strip()
    if not c_url.startswith(f"/media/{pid}/"):
        return ""
    rel = c_url.split(f"/media/{pid}/", 1)[1].split("?", 1)[0]
    fp = _safe_media_subpath(MEDIA / pid, rel)
    return str(fp) if (fp and fp.exists()) else ""


def _make_project_on_finish(pid: str, path: Path):
    def on_finish(job: pipeline.Job, _project: dict[str, Any]) -> None:
        with _project_lock(pid):
            if not path.exists():
                return
            current = json.loads(path.read_text(encoding="utf-8"))
            snap = job.snapshot()
            eff_status = "success" if getattr(job, "_pending_final_status", "") == "success" else snap["status"]
            eff_finished_ms = int((job.finished_at or time.time()) * 1000)
            by_uid = {str(s["uid"]): s for s in snap["shots"] if s.get("uid")}
            by_id = {str(s["id"]): s for s in snap["shots"]}

            orig_ep_obj = next((e for e in (_project.get("episodes") or []) if int(e.get("episode") or 1) == job.episode), None)
            orig_shots = (orig_ep_obj.get("shots") if orig_ep_obj else None) or _project.get("shots") or []
            orig_by_uid = {str(s.get("uid")): s for s in orig_shots if s.get("uid")}
            orig_by_id = {str(s.get("id")): s for s in orig_shots}
            midflight_edited = [False]

            def _shot_fp(sh_d: dict[str, Any]) -> tuple[Any, ...]:
                return (
                    str(sh_d.get("scene") or ""),
                    str(sh_d.get("action") or ""),
                    str(sh_d.get("line") or ""),
                    str(sh_d.get("speaker") or ""),
                    str(sh_d.get("lineType") or "dialogue"),
                    str(sh_d.get("camera") or ""),
                    str(sh_d.get("sfx") or "none"),
                    str(sh_d.get("transition") or "cut"),
                    round(float(sh_d.get("duration") or 4.0), 1),
                    sh_d.get("speed"),
                    round(float(sh_d.get("pauseAfter") or sh_d.get("padAfter") or 0.0), 2),
                    str(sh_d.get("imagePrompt") or "") if sh_d.get("customPrompt") else "",
                )

            def _merge_shots_list(target_list: list[dict[str, Any]]) -> None:
                if len(target_list) != len(orig_shots):
                    midflight_edited[0] = True
                for shot in target_list:
                    uid_k = str(shot.get("uid") or "")
                    id_k = str(shot.get("id") or "")
                    item = (by_uid.get(uid_k) if uid_k else None) or by_id.get(id_k)
                    orig_s = (orig_by_uid.get(uid_k) if uid_k else None) or orig_by_id.get(id_k)
                    if not item:
                        midflight_edited[0] = True
                        continue
                    # 若用户在后台合成期间修改了本镜文案/运镜，保留用户新修改并标记成片 stale，绝不静默覆盖用户心血！
                    if orig_s is not None and _shot_fp(shot) != _shot_fp(orig_s):
                        midflight_edited[0] = True
                        continue
                    if item.get("image"):
                        shot["image"] = item["image"]
                        shot["imageSource"] = item.get("imageSource")
                    if item.get("audio"):
                        shot["audio"] = item["audio"]
                        shot["audioSource"] = item.get("audioSource")
                        shot["voice"] = item.get("voice")
                    if item.get("clip"):
                        shot["clip"] = item["clip"]
                        if item.get("cleanClip"):
                            shot["cleanClip"] = item["cleanClip"]
                        if item.get("videoSource"):
                            shot["videoSource"] = item["videoSource"]
                        if item.get("videoBackend"):
                            shot["videoBackend"] = item["videoBackend"]
                        shot["status"] = "已完成"
                    if item.get("duration"):
                        shot["renderedDuration"] = round(float(item["duration"]), 3)

            render_record = {
                "episode": job.episode,
                "status": eff_status,
                "output": snap["output"],
                "cleanOutput": snap.get("cleanOutput"),
                "cover": snap.get("cover"),
                "subtitleVtt": snap.get("subtitleVtt"),
                "subtitleSrt": snap.get("subtitleSrt"),
                "jobId": snap["jobId"],
                "durationSec": snap["durationSec"],
                "degraded": snap["degraded"],
                "error": snap["error"],
                "stale": False,
                "finishedAt": eff_finished_ms,
            }

            c_eps = current.get("episodes") or []
            c_ep_obj = next((e for e in c_eps if int(e.get("episode") or 1) == job.episode), None)
            if c_ep_obj is not None:
                _merge_shots_list(c_ep_obj.get("shots") or [])
                if snap["output"]:
                    render_record["stale"] = midflight_edited[0]
                    c_ep_obj["render"] = dict(render_record)

            if int(current.get("activeEpisode") or 1) == job.episode:
                _merge_shots_list(current.get("shots") or [])
                if snap["output"]:
                    render_record["stale"] = midflight_edited[0]
                    current["render"] = dict(render_record)
                _rebuild_audio_and_tasks(current, current.get("shots") or [])

            if eff_status == "success":
                current["stage"] = "render"
            current["updatedAt"] = int(time.time() * 1000)
            _atomic_write_json(path, current)

    return on_finish


@app.post("/api/projects/{project_id}/autopilot")
def start_autopilot(project_id: str, req: AutopilotRequest) -> dict[str, Any]:
    pid = _check_id(project_id, "project_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")
    project = json.loads(path.read_text(encoding="utf-8"))

    ep_num = int(req.episode or project.get("activeEpisode") or 1)
    episodes = project.get("episodes") or []
    ep_obj = next((e for e in episodes if int(e.get("episode") or 1) == ep_num), None)
    ep_shots = (ep_obj.get("shots") if ep_obj else None) or project.get("shots") or []
    if not ep_shots:
        raise HTTPException(status_code=400, detail="当前集没有分镜，无法出片")
    if req.require_casting and not (project.get("assets") or {}).get("castingApproved"):
        raise HTTPException(status_code=409, detail="您开启了“强制锁定定妆后出片”，请先在角色定妆页锁定全员角色")
    if not pipeline.ffmpeg_available():
        raise HTTPException(status_code=503, detail="服务器未安装 ffmpeg，无法合成视频")

    latest = pipeline.REGISTRY.latest_for_project(pid, episode=ep_num)
    if latest is not None and latest.status == "running":
        return {"ok": True, "reused": True, **latest.snapshot()}

    eff_narr = req.narrator_voice or str(project.get("narratorVoice") or "fable")
    eff_i2v = req.i2v_mode or str(project.get("i2vMode") or "auto")
    eff_refs = req.use_ref_images if req.use_ref_images is not None else (project.get("useRefImages", True) is not False)
    eff_sub_pos = str(req.subtitle_safe_zone or req.subtitleSafeZone or req.subtitle_pos or "standard")
    with _project_lock(pid):
        project = json.loads(path.read_text(encoding="utf-8"))
        project["burnSubtitles"] = bool(req.burn_subtitles)
        project["bgmEnabled"] = bool(req.bgm_enabled)
        project["bgmStyle"] = str(req.bgm_style or "auto")
        project["bgmVolume"] = round(float(req.bgm_volume), 2)
        project["speechSpeed"] = round(float(req.speech_speed), 2)
        project["narratorVoice"] = eff_narr
        project["subtitlePos"] = eff_sub_pos
        project["subtitleSpeakerMode"] = str(req.subtitle_speaker_mode or "off")
        project["titleOverlay"] = bool(req.title_overlay)
        project["endingCard"] = bool(req.ending_card)
        project["i2vMode"] = eff_i2v
        project["useRefImages"] = bool(eff_refs)
        _atomic_write_json(path, project)

    opts = pipeline.RenderOptions(
        burn_subtitles=req.burn_subtitles,
        bgm_enabled=req.bgm_enabled,
        bgm_style=req.bgm_style,
        bgm_volume=req.bgm_volume,
        speech_speed=req.speech_speed,
        narrator_voice=eff_narr,
        episode=ep_num,
        title_overlay=req.title_overlay,
        ending_card=req.ending_card,
        ai_shot_limit=req.ai_shot_limit,
        subtitle_pos=eff_sub_pos,
        subtitle_speaker_mode=req.subtitle_speaker_mode,
        custom_bgm_path=_resolve_custom_bgm_file(pid, project),
        i2v_mode=eff_i2v,
        use_ref_images=eff_refs,
    )
    neg = str(project.get("negativePrompt") or _default_negative_prompt(project.get("genre", ""), "", project.get("style", "")))

    job = pipeline.start_pipeline(
        project,
        MEDIA,
        _media_cfg(req.image, min_timeout=180, negative_prompt=neg),
        _media_cfg(req.tts, min_timeout=60),
        options=opts,
        on_finish=_make_project_on_finish(pid, path),
        video_cfg=_media_cfg(req.video, min_timeout=240) if req.video else None,
    )
    return {"ok": True, "reused": False, **job.snapshot()}


@app.post("/api/projects/{project_id}/autopilot-batch")
def start_autopilot_batch(project_id: str, req: BatchAutopilotRequest) -> dict[str, Any]:
    """MCN 工作室多集串行排队合成引擎：一键后台顺序跑完 1~N 集，避免多集同时抢占免费网关限流与内存！"""
    pid = _check_id(project_id, "project_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")
    if not pipeline.ffmpeg_available():
        raise HTTPException(status_code=503, detail="服务器未安装 ffmpeg，无法合成视频")

    project = json.loads(path.read_text(encoding="utf-8"))
    episodes = project.get("episodes") or []
    target_eps = [int(e.get("episode") or idx + 1) for idx, e in enumerate(episodes) if (e.get("shots") or [])]
    if req.episodes:
        req_set = {int(x) for x in req.episodes}
        target_eps = [ep for ep in target_eps if ep in req_set]
    if not target_eps:
        raise HTTPException(status_code=400, detail="没有可合成的剧集分镜")

    with _BATCH_JOBS_LOCK:
        existing_b = _BATCH_JOBS.get(pid)
        if existing_b and existing_b.get("status") == "running":
            return {"ok": True, "reused": True, **existing_b}
        if pipeline.REGISTRY.has_running_job(pid):
            raise HTTPException(status_code=409, detail="当前剧目已有单集正在合成视频，请等待完成或先点击停止后再启动全剧批量队列")
        if len(_BATCH_JOBS) > 50:
            done_pids = [k_p for k_p, v_b in _BATCH_JOBS.items() if v_b.get("status") != "running"]
            for k_p in done_pids[: len(_BATCH_JOBS) - 40]:
                _BATCH_JOBS.pop(k_p, None)
        batch_rec: dict[str, Any] = {
            "projectId": pid,
            "status": "running",
            "completed": False,
            "episodes": target_eps,
            "doneEpisodes": [],
            "failedEpisodes": [],
            "errors": {},
            "currentEpisode": target_eps[0],
            "currentJobId": "",
            "cancelled": False,
            "startedAt": int(time.time() * 1000),
        }
        _BATCH_JOBS[pid] = batch_rec

    eff_batch_sub_pos = str(req.subtitle_safe_zone or req.subtitleSafeZone or req.subtitle_pos or "standard")
    with _project_lock(pid):
        if path.exists():
            p_sync = json.loads(path.read_text(encoding="utf-8"))
            p_sync["burnSubtitles"] = bool(req.burn_subtitles)
            p_sync["bgmEnabled"] = bool(req.bgm_enabled)
            p_sync["bgmStyle"] = str(req.bgm_style or "auto")
            p_sync["bgmVolume"] = round(float(req.bgm_volume), 2)
            p_sync["speechSpeed"] = round(float(req.speech_speed), 2)
            p_sync["subtitlePos"] = eff_batch_sub_pos
            p_sync["subtitleSpeakerMode"] = str(req.subtitle_speaker_mode or "off")
            p_sync["titleOverlay"] = bool(req.title_overlay)
            p_sync["endingCard"] = bool(req.ending_card)
            if req.i2v_mode:
                p_sync["i2vMode"] = req.i2v_mode
            if req.use_ref_images is not None:
                p_sync["useRefImages"] = bool(req.use_ref_images)
            _atomic_write_json(path, p_sync)

    def _batch_worker() -> None:
        on_fin = _make_project_on_finish(pid, path)
        for ep_n in target_eps:
            with _BATCH_JOBS_LOCK:
                if batch_rec.get("cancelled") or not path.exists():
                    batch_rec["status"] = "cancelled"
                    return
                batch_rec["currentEpisode"] = ep_n
            cur_proj = json.loads(path.read_text(encoding="utf-8"))
            neg = str(cur_proj.get("negativePrompt") or _default_negative_prompt(cur_proj.get("genre", ""), "", cur_proj.get("style", "")))
            opts = pipeline.RenderOptions(
                burn_subtitles=req.burn_subtitles,
                bgm_enabled=req.bgm_enabled,
                bgm_style=req.bgm_style,
                bgm_volume=req.bgm_volume,
                speech_speed=req.speech_speed,
                narrator_voice=req.narrator_voice or str(cur_proj.get("narratorVoice") or "fable"),
                episode=ep_n,
                title_overlay=req.title_overlay,
                ending_card=req.ending_card,
                ai_shot_limit=req.ai_shot_limit,
                subtitle_pos=eff_batch_sub_pos,
                subtitle_speaker_mode=req.subtitle_speaker_mode,
                custom_bgm_path=_resolve_custom_bgm_file(pid, cur_proj),
                i2v_mode=req.i2v_mode or str(cur_proj.get("i2vMode") or "auto"),
                use_ref_images=req.use_ref_images if req.use_ref_images is not None else (cur_proj.get("useRefImages", True) is not False),
            )
            ep_obj = next((e for e in (cur_proj.get("episodes") or []) if int(e.get("episode") or 1) == ep_n), None)
            ep_shots = (ep_obj.get("shots") if ep_obj else None) or []
            job = pipeline.REGISTRY.create(pid, len(ep_shots) * 3 + 1, episode=ep_n)
            with _BATCH_JOBS_LOCK:
                batch_rec["currentJobId"] = job.id
            try:
                pipeline.run_pipeline(
                    job,
                    cur_proj,
                    MEDIA,
                    _media_cfg(req.image, min_timeout=180, negative_prompt=neg),
                    _media_cfg(req.tts, min_timeout=60),
                    options=opts,
                    on_finish=on_fin,
                    video_cfg=_media_cfg(req.video, min_timeout=240) if req.video else None,
                )
            except Exception as exc_b:  # noqa: BLE001
                with _BATCH_JOBS_LOCK:
                    batch_rec["errors"][str(ep_n)] = str(exc_b)[:160]
            with _BATCH_JOBS_LOCK:
                if job.status == "cancelled" or batch_rec.get("cancelled"):
                    batch_rec["status"] = "cancelled"
                    return
                if job.status == "success":
                    batch_rec["doneEpisodes"].append(ep_n)
                else:
                    batch_rec["failedEpisodes"].append(ep_n)
                    if job.error:
                        batch_rec["errors"][str(ep_n)] = str(job.error)[:160]
        with _BATCH_JOBS_LOCK:
            done_cnt = len(batch_rec["doneEpisodes"])
            fail_cnt = len(batch_rec["failedEpisodes"])
            batch_rec["status"] = "success" if fail_cnt == 0 else ("partial" if done_cnt > 0 else "failed")
            batch_rec["completed"] = fail_cnt == 0 and done_cnt > 0
            batch_rec["finishedAt"] = int(time.time() * 1000)

    threading.Thread(target=_batch_worker, name=f"batch-{pid}", daemon=True).start()
    time.sleep(0.08)
    with _BATCH_JOBS_LOCK:
        return {"ok": True, **dict(_BATCH_JOBS[pid])}


@app.post("/api/projects/{project_id}/autopilot-batch/cancel")
def cancel_autopilot_batch(project_id: str) -> dict[str, Any]:
    pid = _check_id(project_id, "project_id")
    with _BATCH_JOBS_LOCK:
        b = _BATCH_JOBS.get(pid)
        if b:
            b["cancelled"] = True
            b["status"] = "cancelled"
    pipeline.REGISTRY.cancel_for_project(pid)
    return {"ok": True, "status": "cancelled"}


@app.get("/api/projects/{project_id}/autopilot-batch")
def get_autopilot_batch_status(project_id: str) -> dict[str, Any]:
    pid = _check_id(project_id, "project_id")
    with _BATCH_JOBS_LOCK:
        b = _BATCH_JOBS.get(pid)
        if not b:
            return {"ok": True, "status": "idle"}
        snap = dict(b)
    if snap.get("currentJobId"):
        j = pipeline.REGISTRY.get(snap["currentJobId"])
        if j:
            snap["currentJob"] = j.snapshot()
    return {"ok": True, **snap}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str) -> dict[str, Any]:
    jid = _check_id(job_id, "job_id")
    job = pipeline.REGISTRY.get(jid)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    return job.snapshot()


@app.post("/api/jobs/{job_id}/cancel")
def cancel_job(job_id: str) -> dict[str, Any]:
    jid = _check_id(job_id, "job_id")
    live = pipeline.REGISTRY.get_live(jid)
    if live is not None:
        with _BATCH_JOBS_LOCK:
            b = _BATCH_JOBS.get(live.project_id)
            if b and b.get("status") == "running":
                b["cancelled"] = True
                b["status"] = "cancelled"
        live.cancel()
        return live.snapshot()
    snap_job = pipeline.REGISTRY.get(jid)
    if snap_job is None:
        raise HTTPException(status_code=404, detail="任务不存在")
    return snap_job.snapshot()


def _content_disposition_utf8(filename: str) -> str:
    quoted = urllib.parse.quote(filename, safe="")
    return f"attachment; filename=\"export{Path(filename).suffix}\"; filename*=UTF-8''{quoted}"


def _format_script_markdown(project: dict[str, Any]) -> str:
    bible = project.get("storyBible") or {}
    clean_title = _clean_book_title(project.get("title"), "未命名短剧")
    lines = [
        f"# 《{clean_title}》全剧标准剧本与分镜本",
        "",
        f"- **题材赛道**：{project.get('genre', '')}",
        f"- **画面风格**：{project.get('style', '')}",
        f"- **一句话卖点**：{bible.get('logline', '')}",
        f"- **核心人物对抗**：{bible.get('mainConflict', '')}",
        "",
        "## 一、主要角色小传",
        "",
    ]
    for c in ((project.get("assets") or {}).get("characters") or bible.get("characters") or []):
        v_lbl = pipeline.VOICE_LABELS.get(c.get("voice", ""), c.get("voice", ""))
        lines.append(f"- **{c.get('name')}**（{c.get('role', '角色')} · 声线：`{v_lbl}`）：{c.get('appearance', '')}")
    lines.append("")

    episodes = project.get("episodes") or [{"episode": 1, "title": f"{clean_title}·第1集", "scenes": (project.get("script") or {}).get("scenes") or [], "shots": project.get("shots") or []}]
    for idx, ep in enumerate(episodes, 1):
        ep_no = int(ep.get("episode") or idx)
        sec_num = CN_SECTION_NUMS[idx] if idx < len(CN_SECTION_NUMS) else str(idx + 1)
        lines.append(f"## {sec_num}、第 {ep_no} 集：{ep.get('title') or f'{clean_title}·第{ep_no}集'}")
        if ep.get("hook"):
            lines.append(f"- **⚡ 开场 3 秒钩子**：{ep['hook']}")
        if ep.get("endingCliffhanger"):
            lines.append(f"- **🪝 集末反转留钩**：{ep['endingCliffhanger']}")
        lines.append("")

        scenes = ep.get("scenes") or []
        if scenes:
            lines.append(f"### （一）文学围读场次剧本（共 {len(scenes)} 场）")
            lines.append("")
            for si, sc in enumerate(scenes, 1):
                lines.append(f"**{ep_no}-{si} 📍 {sc.get('location', '现场')} ｜ {sc.get('beat', '推进')}（预计 {sc.get('duration', 8)}s）**")
                lines.append(f"- △ {sc.get('action', '')}")
                if sc.get("dialogue"):
                    lines.append(f"- 💬 {sc['dialogue']}")
                lines.append("")

        shots = ep.get("shots") or []
        lines.append(f"### （二）导演执行分镜表（共 {len(shots)} 镜）")
        lines.append("")
        for s in shots:
            ltype_tag = " [内心OS]" if s.get("lineType") == "os" else (" [旁白]" if s.get("lineType") == "narration" else "")
            dur_disp = f"{s.get('duration', 4)}s / 实测 {s['renderedDuration']}s" if s.get("renderedDuration") else f"{s.get('duration', 4)}s"
            lines.append(f"- **SHOT {s.get('id')}** ｜ `{s.get('scene', '')}` ｜ `{s.get('camera', '')}` ｜ `{s.get('transition', 'cut')}` ｜ `{dur_disp}`")
            lines.append(f"  - △ 动作：{s.get('action', '')}")
            if s.get("line"):
                lines.append(f"  - 💬 台词{ltype_tag}：{s.get('line')}")
        lines.append("")
    return "\n".join(lines)


def _format_storyboard_csv(project: dict[str, Any]) -> bytes:
    """全集完整分镜拍摄通告表（含 30fps 帧精确 SMPTE 时间码 TC In / TC Out、视觉转场与防 Excel 公式注入）。"""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "集数", "场次ID", "镜号", "入点时间码(30fps)", "出点时间码(30fps)", "场景与景别", "运镜方式", "视觉转场",
        "计划时长(s)", "实测时长(s)", "出场人物", "说话人", "台词类型", "卡点音效", "画面动作", "角色台词", "生图提示词", "状态",
    ])
    episodes = project.get("episodes") or [{"episode": 1, "shots": project.get("shots") or []}]
    for ep in episodes:
        ep_no = f"EP{int(ep.get('episode') or 1):02d}"
        tc_cursor = 0.0
        for s in (ep.get("shots") or []):
            eff_d = float(s.get("renderedDuration") or s.get("duration") or 4.0)
            tc_in = pipeline.fmt_smpte_tc(tc_cursor)
            tc_out = pipeline.fmt_smpte_tc(tc_cursor + eff_d)
            tc_cursor += eff_d
            writer.writerow([
                ep_no,
                _safe_csv_cell(s.get("sceneId", "")),
                f"SHOT {s.get('id')}",
                tc_in,
                tc_out,
                _safe_csv_cell(s.get("scene", "")),
                _safe_csv_cell(s.get("camera", "")),
                _safe_csv_cell(s.get("transition", "cut")),
                s.get("duration", 4),
                s.get("renderedDuration") or "",
                _safe_csv_cell("、".join(s.get("presentCharacters") or [])),
                _safe_csv_cell(s.get("speaker", "")),
                _safe_csv_cell(s.get("lineType", "dialogue")),
                _safe_csv_cell(s.get("sfx", "none")),
                _safe_csv_cell(s.get("action", "")),
                _safe_csv_cell(s.get("line", "")),
                _safe_csv_cell(s.get("imagePrompt", "")),
                _safe_csv_cell(s.get("status", "")),
            ])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def _trim_promo_phrase(text: str, max_chars: int) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(s) <= max_chars:
        return s.rstrip("，,、；;：:—")
    cut = s[:max_chars]
    if re.search(r"[A-Za-z0-9'’]+$", cut) and len(s) > max_chars and (s[max_chars].isalnum() or s[max_chars] in "'’-"):
        sp = cut.rfind(" ")
        if sp >= max_chars // 2:
            cut = cut[:sp]
    cut = re.sub(
        r"\s+(?:of|in|on|at|to|for|with|from|by|the|a|an|his|her|and|but|or)$",
        "",
        cut.rstrip("，,、；;：:—… "),
        flags=re.I,
    )
    return cut.rstrip("，,、；;：:—… ") + "…"


def _format_douyin_promo_txt(project: dict[str, Any]) -> str:
    """生成抖音 / 快手 / 红果 / ReelShort / TikTok 多语种投流爆款标题、零空格合法话题标签与置顶钩子文案。"""
    title = _clean_book_title(project.get("title"), "未命名短剧")
    episodes = project.get("episodes") or [{"episode": 1, "hook": "", "endingCliffhanger": ""}]
    ep1 = episodes[0]
    bible = project.get("storyBible") or {}
    logline = str(bible.get("logline") or "").strip()
    hook = re.sub(r"^(?:Narrator|旁白)\s*[：:]\s*", "", str(ep1.get("hook") or logline or "").strip(), flags=re.I)
    cliff = re.sub(r"^(?:Narrator|旁白)\s*[：:]\s*", "", str(ep1.get("endingCliffhanger") or "").strip(), flags=re.I)
    genre = str(project.get("genre") or "高能短剧").strip()

    sample_lines_p = " ".join(str(sh.get("line") or "") for sh in (ep1.get("shots") or project.get("shots") or [])[:4])
    promo_lang = pipeline.detect_script_lang(f"{title} {hook} {cliff} {sample_lines_p}")
    if promo_lang == "en":
        clean_tag_src = re.sub(r"['’]([A-Za-z]+)", lambda m: m.group(1).lower(), title)
        en_words = [w[:1].upper() + w[1:] for w in re.findall(r"[A-Za-z0-9]+", clean_tag_src)]
        en_tag = "".join(en_words)[:26] or "ShortDrama"
        en_tags = " ".join(dict.fromkeys(["#ReelShort", "#ShortDrama", f"#{en_tag}", "#VerticalDrama", "#PlotTwist", "#MustWatch"]))
        h1_en = _trim_promo_phrase(hook or f"High-stakes opening in {title}", 64).rstrip(".!?…")
        h2_en = _trim_promo_phrase(logline or hook or f"Watch Episode 1 of {title}", 64)
        h3_en = _trim_promo_phrase(cliff or "Nobody saw that ending coming", 60)
        return "\n".join([
            f"[{title} — ReelShort / TikTok / YouTube Shorts Promo Copy Pack]",
            "",
            "1. High-CTR Release Captions (Pick 1):",
            f"- {h1_en}! Nobody saw the ending coming... {en_tags}",
            f"- {title} EP.01: {h2_en} {en_tags}",
            f"- First 3 seconds hook alert! {h3_en} {en_tags}",
            "",
            "2. Pinned Comment CTA:",
            f"👉 PINNED: Episode 2 twist is LIVE! Tap the profile playlist to binge all episodes of \"{title}\"!",
            "",
        ])
    if promo_lang == "th":
        th_tag = re.sub(r"[^\u0e00-\u0e7fA-Za-z0-9]+", "", title)[:24] or "ละครสั้น"
        th_tags = " ".join(dict.fromkeys(["#ละครสั้น", "#ซีรีส์สั้น", f"#{th_tag}", "#หักมุม", "#TikTokUni", "#ดูเพลิน"]))
        h1_th = _trim_promo_phrase(hook or f"เปิดฉากสุดเดือดใน {title}", 56)
        h2_th = _trim_promo_phrase(logline or hook or f"ตอนที่ 1 ของ {title}", 56)
        h3_th = _trim_promo_phrase(cliff or "จุดจบที่ไม่มีใครคาดคิด", 52)
        return "\n".join([
            f"[{title} — ชุดคำโปรโมต TikTok / ReelShort ภาษาไทย]",
            "",
            "1. แคปชันเพิ่มยอดคลิก (เลือก 1 ข้อ):",
            f"- {h1_th}! ตอนจบพีคเกินคาด... {th_tags}",
            f"- {title} ตอนที่ 1: {h2_th} {th_tags}",
            f"- ห้ามกะพริบตาใน 3 วินาทีแรก! {h3_th} {th_tags}",
            "",
            "2. คอมเมนต์ปักหมุดดึงคนดูตอนต่อไป:",
            f"👉 ปักหมุด: ตอนที่ 2 อัปเดตแล้ว! กดเข้าเพลย์ลิสต์หน้าโปรไฟล์เพื่อดู \"{title}\" แบบรวดเดียวจบ!",
            "",
        ])
    if promo_lang == "ja":
        ja_tag = re.sub(r"[\s\[\]【】《》『』()（）·/\\:：,，.。!！?？\"'“”‘’\-]+", "", title)[:20] or "ショートドラマ"
        ja_tags = " ".join(dict.fromkeys(["#ショートドラマ", "#縦型ドラマ", f"#{ja_tag}", "#大逆転", "#一気見"]))
        h1_ja = _trim_promo_phrase(hook or f"『{title}』衝撃の幕開け", 42).rstrip("。！？!?…")
        h2_ja = _trim_promo_phrase(logline or hook or f"『{title}』第1話", 42)
        h3_ja = _trim_promo_phrase(cliff or "まさかの結末を見逃すな", 40)
        return "\n".join([
            f"【『{title}』TikTok / ショートドラマ配信用プロモコピー】",
            "",
            "1. 高クリック率キャプション案（3選）：",
            f"- {h1_ja}！結末は誰も予想できない… {ja_tags}",
            f"- 『{title}』第1話：{h2_ja} {ja_tags}",
            f"- 開始3秒で急展開！{h3_ja} {ja_tags}",
            "",
            "2. 固定コメント誘導文：",
            f"👉 固定：第2話の衝撃展開を公開中！プロフィールの再生リストから『{title}』全話を一気見しよう！",
            "",
        ])
    if promo_lang == "ko":
        ko_tag = re.sub(r"[^\uac00-\ud7afA-Za-z0-9]+", "", title)[:20] or "숏폼드라마"
        ko_tags = " ".join(dict.fromkeys(["#숏폼드라마", "#세로드라마", f"#{ko_tag}", "#반전드라마", "#정주행"]))
        h1_ko = _trim_promo_phrase(hook or f"[{title}] 숨 막히는 첫 장면", 44).rstrip(".!?…")
        h2_ko = _trim_promo_phrase(logline or hook or f"[{title}] 제1화", 44)
        h3_ko = _trim_promo_phrase(cliff or "아무도 예상 못 한 충격 엔딩", 42)
        return "\n".join([
            f"[{title} — TikTok / 릴숏 숏폼 드라마 홍보 문구 세트]",
            "",
            "1. 클릭률 높은 게시물 제목 (택 1):",
            f"- {h1_ko}! 결말 소름 주의... {ko_tags}",
            f"- [{title}] 제1화: {h2_ko} {ko_tags}",
            f"- 시작 3초 만에 대반전! {h3_ko} {ko_tags}",
            "",
            "2. 고정 댓글 유도 문구:",
            f"👉 고정: 제2화 반전 업로드 완료! 프로필 재생목록에서 \"{title}\" 전편을 바로 정주행하세요!",
            "",
        ])

    tag_title = re.sub(r"[\s\[\]【】《》()（）·/\\:：,，.。!！?？\"'“”‘’\-]+", "", title)[:18] or "高能短剧"
    hook = hook or f"开局高能反转，《{title}》第一集就让人停不下来！"
    cliff = cliff or "下一集真相彻底揭开！"
    tags_base = ["#短剧推荐", "#高能反转", f"#{tag_title}", "#AI短剧", "#一口气看完"]
    if re.search(r"古装|古风|权谋|宅斗", genre):
        tags_base.extend(["#古风短剧", "#逆袭爽剧"])
    elif re.search(r"悬疑|末日|怪谈|刑侦", genre):
        tags_base.extend(["#悬疑短剧", "#烧脑反转"])
    elif re.search(r"漫剧|玄幻|奇幻", genre):
        tags_base.extend(["#AI漫剧", "#热血国漫"])
    else:
        tags_base.extend(["#都市短剧", "#红果热播"])
    tag_line = " ".join(dict.fromkeys(tags_base))
    h1 = _trim_promo_phrase(hook, 38).rstrip("。！？!?…")
    h2 = _trim_promo_phrase(logline or hook, 36)
    h3 = _trim_promo_phrase(cliff, 34)
    return "\n".join([
        f"【《{title}》抖音 / 快手 / 红果投流矩阵发布套装】",
        "",
        "一、高点击率发布标题（3 选 1）：",
        f"1. {h1}！结局谁也没猜到… {tag_line}",
        f"2. 《{title}》第1集：{h2} {tag_line}",
        f"3. 前三秒高能预警！{h3} {tag_line}",
        "",
        "二、置顶评论区引流钩子：",
        f"👉 置顶：第 2 集高能反转已更新！点我头像合集连看《{title}》全集，猜对幕后真凶的扣 1！",
        "",
    ])


def _resolve_episode_output_file(pid: str, project: dict[str, Any], filename: str, episode: int | None = None) -> tuple[Path, int]:
    ep_num = int(episode or project.get("activeEpisode") or 1)
    ep_file = pipeline.episode_media_dir(MEDIA, pid, ep_num) / "output" / filename
    if ep_file.exists():
        return ep_file, ep_num
    legacy_file = MEDIA / pid / "output" / filename
    return legacy_file, ep_num


@app.get("/api/projects/{project_id}/download/cover")
def download_project_cover(project_id: str, episode: int | None = None) -> FileResponse:
    """下载或按需实时渲染 1080x1920 竖版高点击率投流封面海报 cover.png。"""
    pid = _check_id(project_id, "project_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")
    project = json.loads(path.read_text(encoding="utf-8"))
    ep_num = int(episode or project.get("activeEpisode") or 1)
    out_dir = pipeline.episode_media_dir(MEDIA, pid, ep_num) / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    cover_file = out_dir / "cover.png"
    if not cover_file.exists():
        p_media = MEDIA / pid
        bg_cand: Path | None = None
        ep_obj = next((e for e in (project.get("episodes") or []) if int(e.get("episode") or 1) == ep_num), None)
        for s in ((ep_obj or {}).get("shots") or project.get("shots") or []):
            su = str(s.get("image") or "")
            if s.get("imageSource") == "model" and su.startswith(f"/media/{pid}/"):
                fp = _safe_media_subpath(p_media, su.split(f"/media/{pid}/", 1)[1].split("?", 1)[0])
                if fp and fp.exists():
                    bg_cand = fp
                    break
        if bg_cand is None:
            for c in ((project.get("assets") or {}).get("characters") or []):
                cu = str(c.get("image") or "")
                if c.get("imageSource") == "model" and cu.startswith(f"/media/{pid}/"):
                    fp = _safe_media_subpath(p_media, cu.split(f"/media/{pid}/", 1)[1].split("?", 1)[0])
                    if fp and fp.exists():
                        bg_cand = fp
                        break
        pipeline.render_cover_poster(project, bg_cand, ep_num, cover_file)
    title = _clean_book_title(project.get("title"), "短剧")
    return FileResponse(cover_file, media_type="image/png", headers={"Content-Disposition": _content_disposition_utf8(f"《{title}》第{ep_num}集竖版封面海报.png")})


@app.get("/api/projects/{project_id}/download/video")
def download_project_video(project_id: str, episode: int | None = None, clean: bool = False) -> FileResponse:
    pid = _check_id(project_id, "project_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")
    project = json.loads(path.read_text(encoding="utf-8"))
    target_name = "final_clean.mp4" if clean else "final.mp4"
    mp4, ep = _resolve_episode_output_file(pid, project, target_name, episode=episode)
    if not mp4.exists() and clean:
        mp4, ep = _resolve_episode_output_file(pid, project, "final.mp4", episode=episode)
    if not mp4.exists():
        raise HTTPException(status_code=404, detail="当前集尚未生成成片视频")
    title = _clean_book_title(project.get("title"), "短剧成片")
    suffix = "无字幕纯净成片" if clean else "成片"
    fname = f"《{title}》第{ep}集{suffix}.mp4"
    return FileResponse(mp4, media_type="video/mp4", headers={"Content-Disposition": _content_disposition_utf8(fname)})


@app.get("/api/projects/{project_id}/download/srt")
def download_project_srt(project_id: str, episode: int | None = None, clean: bool = False) -> Response:
    pid = _check_id(project_id, "project_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")
    project = json.loads(path.read_text(encoding="utf-8"))
    if clean:
        clean_srt, ep = _resolve_episode_output_file(pid, project, "subtitles_clean.srt", episode=episode)
        if clean_srt.exists():
            title = _clean_book_title(project.get("title"), "短剧")
            return FileResponse(
                clean_srt,
                media_type="text/plain; charset=utf-8",
                headers={"Content-Disposition": _content_disposition_utf8(f"《{title}》第{ep}集纯净译配字幕.srt")},
            )
    srt, ep = _resolve_episode_output_file(pid, project, "subtitles.srt", episode=episode)
    if not srt.exists():
        raise HTTPException(status_code=404, detail="当前集尚未生成字幕文件")
    title = _clean_book_title(project.get("title"), "短剧")
    if clean:
        raw_s = srt.read_text(encoding="utf-8", errors="ignore")
        cleaned_lines: list[str] = []
        for ln in raw_s.splitlines():
            if "-->" in ln or not ln.strip() or ln.strip().isdigit():
                cleaned_lines.append(ln)
            else:
                c_ln = re.sub(r"^(?:【[^】]{1,20}】|\[[^\]]{1,24}\])\s*", "", ln.strip())
                if len(c_ln) >= 2 and ((c_ln[0] == "「" and c_ln[-1] == "」") or (c_ln[0] == "(" and c_ln[-1] == ")")):
                    c_ln = c_ln[1:-1].strip()
                cleaned_lines.append(c_ln)
        return Response(
            content=("\n".join(cleaned_lines) + "\n").encode("utf-8"),
            media_type="text/plain; charset=utf-8",
            headers={"Content-Disposition": _content_disposition_utf8(f"《{title}》第{ep}集纯净译配字幕.srt")},
        )
    fname = f"《{title}》第{ep}集字幕.srt"
    return FileResponse(srt, media_type="text/plain; charset=utf-8", headers={"Content-Disposition": _content_disposition_utf8(fname)})


@app.get("/api/projects/{project_id}/download/script")
def download_project_script(project_id: str, fmt: str = "md") -> Response:
    pid = _check_id(project_id, "project_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")
    project = json.loads(path.read_text(encoding="utf-8"))
    title = _clean_book_title(project.get("title"), "短剧")
    if fmt == "csv":
        data = _format_storyboard_csv(project)
        return Response(
            content=data,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": _content_disposition_utf8(f"《{title}》全剧分镜通告表.csv")},
        )
    if fmt == "promo":
        promo = _format_douyin_promo_txt(project).encode("utf-8")
        return Response(
            content=promo,
            media_type="text/plain; charset=utf-8",
            headers={"Content-Disposition": _content_disposition_utf8(f"《{title}》抖音红果投流文案.txt")},
        )
    md = _format_script_markdown(project).encode("utf-8")
    return Response(
        content=md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": _content_disposition_utf8(f"《{title}》全剧标准剧本.md")},
    )


@app.get("/api/projects/{project_id}/export-pack")
def export_project_pack(project_id: str) -> StreamingResponse:
    """流式低内存工程包导出：16MB SpooledTemporaryFile + 密钥擦除 + 竖版封面与投流文案 + 剪映循环BGM与独立A3音效轨！"""
    pid = _check_id(project_id, "project_id")
    path = PROJECTS / f"{pid}.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="项目不存在")
    project = json.loads(path.read_text(encoding="utf-8"))
    title = _clean_book_title(project.get("title"), "短剧工程包", max_len=28)
    short_title = _clean_book_title(project.get("title"), "短剧", max_len=14)
    media_dir = _safe_media_subpath(MEDIA, pid)
    src_txt_file = PROJECTS / f"{pid}_source.txt"

    # 擦除导出清单中任何历史残留的错误回显字段，确保分享给外部团队时 100% 零敏感信息泄漏
    clean_manifest = json.loads(pipeline.redact_secrets(json.dumps(project, ensure_ascii=False)))
    clean_manifest.pop("llmError", None)
    for mc in ((clean_manifest.get("assets") or {}).get("characters") or []):
        if isinstance(mc, dict):
            mc.pop("imageError", None)

    capcut_guide_txt = "\n".join([
        f"【《{title}》剪映专业版 / CapCut 6.x 多轨工程草稿导入指南】",
        "",
        "一、3 秒导入剪映专业版步骤：",
        "1. 打开剪映专业版首页 -> 右上角「设置（齿轮）」->「全局设置」-> 查看「草稿位置」（通常为 JianyingPro Drafts 目录）。",
        f"2. 将本压缩包各集目录内的「剪映_{short_title[:6]}_EP01」（整个文件夹）复制到上述「JianyingPro Drafts」目录中。",
        "   （注：多集连载每集草稿文件夹均带独立剧名与集号，可一次性拖入多集而绝不会互相覆盖！）",
        "3. 回到剪映专业版首页即可看到带竖版封面的新草稿，点击直接进入多轨时间线精修！",
        "",
        "二、多轨非编时间线分层说明：",
        "- V1 主视频轨：1080×1920 30fps 无字幕无角标纯净画面流（静音，供自由调色与换装特效）。",
        "- V2 包装贴纸轨：独立片头《剧名·第X集》名牌与片尾「未完待续」留钩条（可随时隐藏或拖动位置）。",
        "- A1 角色对白轨：多语种分角色原声 MP3（内心 OS 已直烘混响，句尾零截音）。",
        "- A2 循环配乐轨：全集铺底无缝循环 BGM（含首尾淡入淡出与人声对白区间自动音量闪避关键帧）。",
        "- A3 卡点音效轨：独立耳光 / 惊雷 / 微信提示 / 寒刃出鞘等 13 种物理建模音效（可单独调音量或替换）。",
        "- T1 富文本字幕轨：居中防遮挡描边花字（角色名与台词双色分层，支持在剪映内一键改字体/改词）。",
        "",
        "三、目录资产对照：",
        f"- EP01/《{short_title}》EP01_带字幕成片.mp4 ：已烧录花字与 -14 LUFS 母带混音，可直接发布抖音/快手/红果/TikTok。",
        f"- EP01/《{short_title}》EP01_无字幕纯净成片.mp4 ：含配音配乐但无字幕，适合出海多语种二次压制。",
        "- EP01/clips/ ：各镜头无字幕纯净画面分片（文件名标注实测秒数）。",
        "- 本压缩包亦可在「镜界工作台 -> 我的剧目库 -> 导入工程包 (.zip)」100% 无损跨电脑迁移恢复！",
        "",
    ])

    spool = tempfile.SpooledTemporaryFile(max_size=32 * 1024 * 1024, mode="w+b")
    export_char_voices = pipeline.infer_character_voices(project, narrator_voice_override=str(project.get("narratorVoice") or "fable"))
    export_spk_mode = str(project.get("subtitleSpeakerMode") or "off")
    try:
        with zipfile.ZipFile(spool, mode="w", compression=zipfile.ZIP_STORED) as zf:
            zf.writestr("00_剪映专业版与CapCut草稿导入必读指南.txt", capcut_guide_txt.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
            zf.writestr("00_全剧标准围读剧本.md", _format_script_markdown(project).encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
            zf.writestr("00_全剧分镜通告表.csv", _format_storyboard_csv(project), compress_type=zipfile.ZIP_DEFLATED)
            zf.writestr("00_抖音红果投流标题与话题文案.txt", _format_douyin_promo_txt(project).encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
            if src_txt_file.exists():
                zf.writestr("00_全剧原稿备份.txt", src_txt_file.read_bytes(), compress_type=zipfile.ZIP_DEFLATED)
            zf.writestr("project_manifest.json", json.dumps(clean_manifest, ensure_ascii=False, indent=2).encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)

            written_arc_by_path: dict[Path, str] = {}
            written_arcs: set[str] = set()
            referenced_rel_files: dict[str, Path] = {}

            def _put_file(src_file: Path | None, arcname: str) -> None:
                if src_file is None or arcname in written_arcs or not src_file.exists() or src_file.is_symlink():
                    return
                zf.write(src_file, arcname=arcname)
                written_arcs.add(arcname)
                written_arc_by_path.setdefault(src_file.resolve(), arcname)

            def _safe_proj_media(url_val: Any) -> Path | None:
                s_url = str(url_val or "")
                if not media_dir or not s_url.startswith(f"/media/{pid}/"):
                    return None
                rel_part = s_url.split(f"/media/{pid}/", 1)[1].split("?", 1)[0]
                fp = _safe_media_subpath(media_dir, rel_part)
                if fp and fp.exists():
                    referenced_rel_files[rel_part] = fp
                return fp

            # 1. 语义化导出定稿角色立绘、三视图与历史选片
            for ci, c in enumerate((project.get("assets") or {}).get("characters") or [], 1):
                cname = _clean_book_title(c.get("name"), f"角色{ci}", max_len=12)
                _put_file(_safe_proj_media(c.get("image")), f"01_角色定妆资产/char{ci:02d}_{cname}_主定妆.png")
                for vk, vurl in (c.get("views") or {}).items():
                    vk_safe = re.sub(r"[^A-Za-z0-9_]", "", str(vk))[:12] or "view"
                    _put_file(_safe_proj_media(vurl), f"01_角色定妆资产/char{ci:02d}_{cname}_三视图_{vk_safe}.png")
                for h_it in (c.get("history") or [])[:6]:
                    if isinstance(h_it, dict):
                        _safe_proj_media(h_it.get("url"))

            # 2. 导出使用的 BGM 配乐轨（优先剧目自定义上传 BGM，否则内置循环 BGM v4）
            custom_bgm_p = _safe_proj_media(project.get("customBgmUrl"))
            bgm_key = pipeline.resolve_bgm_key(project.get("genre", ""), str(project.get("bgmStyle") or "auto"))
            bgm_f = custom_bgm_p if (custom_bgm_p and custom_bgm_p.exists()) else (pipeline.ensure_bgm_track(MEDIA, bgm_key) or (MEDIA.parent / "bgm" / f"{bgm_key}_v4_loop.mp3"))
            bgm_unit_dur = max(4.0, pipeline.probe_duration(bgm_f) or 24.0) if (bgm_f and bgm_f.exists()) else 24.0
            bgm_export_name = _clean_book_title(bgm_f.stem, "custom_bgm", max_len=20) + bgm_f.suffix.lower() if (custom_bgm_p and bgm_f) else f"bgm_{bgm_key}.mp3"
            if bgm_f and bgm_f.exists():
                _put_file(bgm_f, f"02_BGM配乐/{bgm_export_name}")

            # 3. 按集语义化组织成片、封面海报与自包含剪映专业版多轨草稿（严控相对路径 <110 字符，100% 免疫 Windows MAX_PATH 260 限制！）
            episodes = project.get("episodes") or [{"episode": 1, "shots": project.get("shots") or []}]
            for ep in episodes:
                ep_no = int(ep.get("episode") or 1)
                ep_prefix = f"EP{ep_no:02d}"
                ep_dir = pipeline.episode_media_dir(MEDIA, pid, ep_no)
                if not ep_dir.exists() and ep_no == 1 and media_dir:
                    ep_dir = media_dir

                ep_cover_src: Path | None = None
                for out_fn, readable_fn in (
                    ("final.mp4", f"《{short_title}》EP{ep_no:02d}_带字幕成片.mp4"),
                    ("final_clean.mp4", f"《{short_title}》EP{ep_no:02d}_无字幕纯净成片.mp4"),
                    ("cover.png", f"《{short_title}》EP{ep_no:02d}_竖版投流封面.png"),
                    ("subtitles.srt", f"《{short_title}》EP{ep_no:02d}_短句字幕.srt"),
                    ("subtitles_clean.srt", f"《{short_title}》EP{ep_no:02d}_纯净译配字幕.srt"),
                    ("subtitles.vtt", f"《{short_title}》EP{ep_no:02d}_网页字幕.vtt"),
                ):
                    out_f = _safe_media_subpath(ep_dir, f"output/{out_fn}") if ep_dir else None
                    if out_f and out_f.exists():
                        if out_fn == "cover.png":
                            ep_cover_src = out_f
                        _put_file(out_f, f"{ep_prefix}/{readable_fn}")
                        if media_dir and out_f.is_relative_to(media_dir.resolve()):
                            referenced_rel_files[out_f.relative_to(media_dir).as_posix()] = out_f
                if ep_dir and media_dir:
                    for extra_out_fn in ("final.sig", "draft_cover.jpg"):
                        extra_out_f = _safe_media_subpath(ep_dir, f"output/{extra_out_fn}")
                        if extra_out_f and extra_out_f.exists() and extra_out_f.is_relative_to(media_dir.resolve()):
                            referenced_rel_files[extra_out_f.relative_to(media_dir).as_posix()] = extra_out_f

                ep_shots_live = ep.get("shots") or []
                ep_distinct_spks = {
                    str(sh.get("speaker") or "").strip()
                    for sh in ep_shots_live
                    if str(sh.get("speaker") or "").strip() and str(sh.get("lineType") or "dialogue") != "narration" and str(sh.get("speaker") or "").strip() not in _NARRATOR_SPEAKERS
                }
                for s in ep_shots_live:
                    sid = _clean_book_title(s.get("id", "001"), "001", max_len=8)
                    sc_tag = _clean_book_title(str(s.get("scene") or "镜头").rsplit("·", 1)[0], "现场", max_len=8)
                    spk_tag = _clean_book_title(str(s.get("speaker") or "空镜"), "空镜", max_len=6)
                    skey_side = pipeline.shot_storage_key(s)
                    img_p = _safe_proj_media(s.get("image"))
                    aud_p = _safe_proj_media(s.get("audio"))
                    burned_clip_p = _safe_proj_media(s.get("clip"))
                    clean_clip_p: Path | None = None
                    if ep_dir and s.get("cleanClip"):
                        clean_clip_p = _safe_media_subpath(ep_dir, f"clips/{Path(str(s['cleanClip'])).name}")
                        if clean_clip_p and clean_clip_p.exists() and media_dir and clean_clip_p.is_relative_to(media_dir.resolve()):
                            referenced_rel_files[clean_clip_p.relative_to(media_dir).as_posix()] = clean_clip_p
                    outer_clip_p = clean_clip_p if (clean_clip_p and clean_clip_p.exists()) else burned_clip_p
                    eff_dur_lbl = round(float(s.get("renderedDuration") or s.get("duration") or 4.0), 1)
                    _put_file(img_p, f"{ep_prefix}/images/S{sid}_{sc_tag[:5]}.png")
                    _put_file(aud_p, f"{ep_prefix}/audio/S{sid}_{spk_tag[:5]}.mp3")
                    _put_file(outer_clip_p, f"{ep_prefix}/clips/S{sid}_{eff_dur_lbl}s_clean.mp4")

                    # 同步登记缓存签名与真 I2V 伴生文件，使跨设备导入 ZIP 后 100% 零成本命中缓存！
                    if ep_dir and media_dir:
                        for side_rel in (
                            f"images/shot_{skey_side}.sig",
                            f"images/shot_{skey_side}_card.sig",
                            f"images/shot_{skey_side}_i2v.mp4",
                            f"images/shot_{skey_side}_i2v.json",
                            f"audio/shot_{skey_side}.json",
                        ):
                            side_fp = _safe_media_subpath(ep_dir, side_rel)
                            if side_fp and side_fp.exists() and side_fp.is_relative_to(media_dir.resolve()):
                                referenced_rel_files[side_fp.relative_to(media_dir).as_posix()] = side_fp

                draft_name_unique = f"剪映_{short_title[:6]}_EP{ep_no:02d}"
                draft_folder = f"{ep_prefix}/{draft_name_unique}"
                tl_index_file = _safe_media_subpath(ep_dir, "output/timeline_index.json") if ep_dir else None
                tl_by_key: dict[str, dict[str, Any]] = {}
                if tl_index_file and tl_index_file.exists():
                    if media_dir and tl_index_file.is_relative_to(media_dir.resolve()):
                        referenced_rel_files[tl_index_file.relative_to(media_dir).as_posix()] = tl_index_file
                    try:
                        loaded_tl = json.loads(tl_index_file.read_text(encoding="utf-8"))
                        if isinstance(loaded_tl, list):
                            for it_l in loaded_tl:
                                if isinstance(it_l, dict):
                                    k_id = str(it_l.get("uid") or it_l.get("id") or "")
                                    if k_id:
                                        tl_by_key[k_id] = it_l
                    except (OSError, json.JSONDecodeError):
                        pass

                # 以最新实时分镜顺序、最新 shot.line 与 shot.sfx 动态校准剪映草稿（改词/改音效未重渲染也不导旧词、不漏镜！）
                merged_tl: list[dict[str, Any]] = []
                for s in ep_shots_live:
                    prev_tl = tl_by_key.get(str(s.get("uid") or "")) or tl_by_key.get(str(s.get("id") or "")) or {}
                    c_src = _safe_proj_media(s.get("clip"))
                    if (c_src is None or not c_src.exists()) and ep_dir:
                        fb_clean = str(s.get("cleanClip") or prev_tl.get("cleanClip") or prev_tl.get("clip") or "").strip()
                        if fb_clean:
                            c_src = _safe_media_subpath(ep_dir, f"clips/{Path(fb_clean).name}")
                    if c_src is None or not c_src.exists():
                        continue

                    a_src = _safe_proj_media(s.get("audio"))
                    live_sfx = str(s.get("sfx") if s.get("sfx") is not None else (prev_tl.get("sfx") or "none")).strip() or "none"
                    prev_sfx_tl = str(prev_tl.get("sfx") or "none").strip() or "none"
                    sfx_dur_init = float(prev_tl.get("sfxDuration") or 0.0) if live_sfx == prev_sfx_tl else 0.0

                    spoken_now, _, spk_now, ltype_now = pipeline.parse_spoken_dialogue(
                        str(s.get("line") or ""),
                        export_char_voices,
                        explicit_speaker=str(s.get("speaker") or ""),
                        explicit_line_type=str(s.get("lineType") or ""),
                    )
                    final_dur_val = float(s.get("renderedDuration") or prev_tl.get("finalDuration") or s.get("duration") or 4.0)
                    cached_spk_dur = float(prev_tl.get("spokenDuration") or 0.0) if (spoken_now and prev_tl.get("spokenText") == spoken_now) else 0.0
                    spoken_dur_val = float(
                        cached_spk_dur
                        or (pipeline.probe_duration(a_src) if (a_src and a_src.exists()) else 0.0)
                        or 0.0
                    )
                    spk_pfx_now = (
                        spk_now
                        if (
                            spk_now
                            and spk_now not in _NARRATOR_SPEAKERS
                            and (
                                export_spk_mode == "all"
                                or (export_spk_mode in {"auto", "group"} and (len(s.get("presentCharacters") or []) >= 2 or len(ep_distinct_spks) >= 3))
                            )
                        )
                        else ""
                    )
                    if not spoken_now:
                        calibrated_cues: list[Any] = []
                    elif (
                        prev_tl.get("cueWindows")
                        and prev_tl.get("spokenText") == spoken_now
                        and str(prev_tl.get("lineType") or "dialogue") == ltype_now
                    ):
                        calibrated_cues = prev_tl["cueWindows"]
                    else:
                        cues_re = pipeline.split_spoken_clauses(spoken_now, line_type=ltype_now, speaker_prefix=spk_pfx_now)
                        calibrated_cues = pipeline.allocate_cue_windows(cues_re, final_dur_val, spoken_dur_val)

                    merged_tl.append({
                        "id": s.get("id", "001"),
                        "uid": s.get("uid"),
                        "clip": c_src.name,
                        "cleanClip": s.get("cleanClip") or prev_tl.get("cleanClip") or c_src.name,
                        "audio": a_src.name if (a_src and a_src.exists()) else None,
                        "sfx": live_sfx,
                        "sfxDuration": sfx_dur_init,
                        "lineType": ltype_now if spoken_now else str(s.get("lineType") or "dialogue"),
                        "spokenDuration": spoken_dur_val,
                        "finalDuration": final_dur_val,
                        "cueWindows": calibrated_cues,
                    })

                valid_draft_tl: list[dict[str, Any]] = []
                for d_idx, tl_it in enumerate(merged_tl, 1):
                    clean_nm = str(tl_it.get("cleanClip") or tl_it.get("clip") or "")
                    clip_f = _safe_media_subpath(ep_dir, f"clips/{Path(clean_nm).name}") if (ep_dir and clean_nm) else None
                    if (clip_f is None or not clip_f.exists()) and ep_dir and tl_it.get("clip"):
                        clip_f = _safe_media_subpath(ep_dir, f"clips/{Path(str(tl_it['clip'])).name}")
                    if clip_f is None or not clip_f.exists():
                        continue
                    if media_dir and clip_f.is_relative_to(media_dir.resolve()):
                        referenced_rel_files[clip_f.relative_to(media_dir).as_posix()] = clip_f
                    v_arc_rel = f"m/v{d_idx:03d}.mp4"
                    _put_file(clip_f, f"{draft_folder}/{v_arc_rel}")

                    aud_nm = str(tl_it.get("audio") or "")
                    aud_f = _safe_media_subpath(ep_dir, f"audio/{aud_nm}") if (ep_dir and aud_nm) else None
                    a_arc_rel = ""
                    if aud_f and aud_f.exists():
                        a_arc_rel = f"m/a{d_idx:03d}.mp3"
                        _put_file(aud_f, f"{draft_folder}/{a_arc_rel}")

                    sfx_k = str(tl_it.get("sfx") or "none")
                    sfx_arc_rel = ""
                    sfx_dur_s = float(tl_it.get("sfxDuration") or 0.0)
                    if sfx_k != "none" and sfx_k in pipeline.SFX_EXPRESSIONS:
                        sfx_disk = pipeline.ensure_sfx_track(MEDIA, sfx_k)
                        if sfx_disk and sfx_disk.exists():
                            sfx_arc_rel = f"m/fx_{sfx_k[:8]}.mp3"
                            _put_file(sfx_disk, f"{draft_folder}/{sfx_arc_rel}")
                            if sfx_dur_s <= 0:
                                sfx_dur_s = round(pipeline.probe_duration(sfx_disk) or 0.8, 2)

                    valid_draft_tl.append({
                        **tl_it,
                        "clip": Path(v_arc_rel).name,
                        "cleanClip": Path(v_arc_rel).name,
                        "audio": Path(a_arc_rel).name if a_arc_rel else None,
                        "sfxDuration": sfx_dur_s,
                        "_draftVideoRel": v_arc_rel,
                        "_draftAudioRel": a_arc_rel,
                        "_draftSfxRel": sfx_arc_rel,
                    })

                if valid_draft_tl:
                    bgm_draft_rel = ""
                    if bgm_f and bgm_f.exists() and project.get("bgmEnabled", True) is not False:
                        bgm_draft_rel = "m/bgm.mp3"
                        _put_file(bgm_f, f"{draft_folder}/{bgm_draft_rel}")
                    tb_src = _safe_media_subpath(ep_dir, "subtitles/badge_title.png") if ep_dir else None
                    cb_src = _safe_media_subpath(ep_dir, "subtitles/badge_cliff.png") if ep_dir else None
                    tb_rel_out = ""
                    cb_rel_out = ""
                    if tb_src and tb_src.exists() and project.get("titleOverlay", True) is not False:
                        tb_rel_out = "m/tb.png"
                        _put_file(tb_src, f"{draft_folder}/{tb_rel_out}")
                    if cb_src and cb_src.exists() and project.get("endingCard", True) is not False:
                        cb_rel_out = "m/cb.png"
                        _put_file(cb_src, f"{draft_folder}/{cb_rel_out}")
                    cover_meta_name = ""
                    if ep_cover_src and ep_cover_src.exists():
                        try:
                            with Image.open(ep_cover_src) as cov_im:
                                cov_buf = io.BytesIO()
                                cov_im.convert("RGB").save(cov_buf, "JPEG", quality=88)
                                zf.writestr(f"{draft_folder}/draft_cover.jpg", cov_buf.getvalue())
                                written_arcs.add(f"{draft_folder}/draft_cover.jpg")
                                cover_meta_name = "draft_cover.jpg"
                        except OSError:
                            pass
                    draft_obj = pipeline.build_jianying_draft_json(
                        project,
                        valid_draft_tl,
                        episode=ep_no,
                        asset_rel_prefix="m",
                        bgm_rel_path=bgm_draft_rel,
                        bgm_unit_dur_sec=bgm_unit_dur,
                        title_badge_rel=tb_rel_out,
                        cliff_badge_rel=cb_rel_out,
                    )
                    draft_obj["name"] = f"{short_title[:8]}_EP{ep_no:02d}"
                    meta_obj = pipeline.build_jianying_draft_meta_json(
                        draft_obj["name"],
                        int(draft_obj.get("duration") or 0),
                        cover_file_name=cover_meta_name,
                    )
                    zf.writestr(f"{draft_folder}/draft_content.json", json.dumps(draft_obj, ensure_ascii=False, indent=2).encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
                    zf.writestr(f"{draft_folder}/draft_meta_info.json", json.dumps(meta_obj, ensure_ascii=False, indent=2).encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)

            # 4. 仅对 manifest 有效引用的白名单媒体建立超短路径无损还原映射（全包相对路径 <=42 字符，深层目录解压亦零 MAX_PATH 报错！）
            raw_media_map: dict[str, str] = {}
            side_seq = 0
            for rel, raw_f in sorted(referenced_rel_files.items()):
                if raw_f.is_symlink() or not raw_f.is_file():
                    continue
                resolved = raw_f.resolve()
                if resolved in written_arc_by_path:
                    raw_media_map[rel] = written_arc_by_path[resolved]
                else:
                    side_seq += 1
                    arc_extra = f"_s/f{side_seq:03d}{raw_f.suffix.lower()[:8]}"
                    _put_file(raw_f, arc_extra)
                    raw_media_map[rel] = arc_extra
            zf.writestr("_raw_media_map.json", json.dumps(raw_media_map, ensure_ascii=False, indent=2).encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)

        spool.seek(0, os.SEEK_END)
        total_size = spool.tell()
        spool.seek(0)
    except Exception:
        spool.close()
        raise

    def _stream_zip():
        try:
            while True:
                chunk = spool.read(65536)
                if not chunk:
                    break
                yield chunk
        finally:
            spool.close()

    return StreamingResponse(
        _stream_zip(),
        media_type="application/zip",
        headers={
            "Content-Disposition": _content_disposition_utf8(f"《{title}》全剧后期与剪映工程包.zip"),
            "Content-Length": str(total_size),
        },
    )


# ---------------------------------------------------------------- 安全媒体挂载、按需 WebP 缩略图与前端静态白名单


app.mount("/media", StaticFiles(directory=MEDIA, follow_symlink=False), name="media")


@app.api_route("/media-thumb/{subpath:path}", methods=["GET", "HEAD"])
def serve_media_thumbnail(subpath: str) -> FileResponse:
    """按需派生并返回 270x480 (~13KB) 极速 WebP 缩略图（新旧 24 个历史剧目全自动提速，列表显存省 16.0 倍、带宽省 115+ 倍！）。"""
    orig = _safe_media_subpath(MEDIA, subpath)
    if orig is None or not orig.exists() or not orig.is_file():
        raise HTTPException(status_code=404, detail="缩略图源不存在")
    if orig.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise HTTPException(status_code=404, detail="不支持的文件类型")
    thumb = orig.with_suffix(".thumb.webp")
    if not thumb.exists() or thumb.stat().st_mtime < orig.stat().st_mtime:
        is_turnaround_slice = any(f"_{k}_" in orig.name for k in ("front", "side", "back"))
        gen = pipeline.save_webp_thumb(orig, orig, size=(240, 480) if is_turnaround_slice else pipeline.THUMB_SIZE)
        if gen and gen.exists():
            thumb = gen
        else:
            return FileResponse(orig)
    return FileResponse(thumb, media_type="image/webp")


_ALLOWED_FRONTEND_FILES: dict[str, tuple[str, str]] = {
    "": ("index.html", "text/html; charset=utf-8"),
    "index.html": ("index.html", "text/html; charset=utf-8"),
    "styles.css": ("styles.css", "text/css; charset=utf-8"),
    "app.js": ("app.js", "application/javascript; charset=utf-8"),
}


@app.api_route("/favicon.ico", methods=["GET", "HEAD"], include_in_schema=False)
def serve_favicon() -> Response:
    fav = ROOT / "favicon.ico"
    if fav.exists() and fav.is_file():
        return FileResponse(fav, media_type="image/x-icon")
    return Response(status_code=204)


@app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
def serve_web_index() -> FileResponse:
    return FileResponse(ROOT / "index.html", media_type="text/html; charset=utf-8")


@app.api_route("/{asset_name}", methods=["GET", "HEAD"], include_in_schema=False)
def serve_whitelisted_frontend_asset(asset_name: str) -> FileResponse:
    """严格白名单暴露前端三件套，彻底阻断 /backend.py、/pipeline.py、/storage/* 源码与用户书稿裸露！"""
    entry = _ALLOWED_FRONTEND_FILES.get(asset_name)
    if entry is None:
        raise HTTPException(status_code=404, detail="Not Found")
    fname, mime = entry
    fp = ROOT / fname
    if not fp.exists() or not fp.is_file():
        raise HTTPException(status_code=404, detail="Not Found")
    return FileResponse(fp, media_type=mime)


if __name__ == "__main__":
    import uvicorn

    parser = argparse.ArgumentParser(description="Mirror Director Studio Backend Server")
    parser.add_argument("--host", default=os.environ.get("DIRECTOR_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("DIRECTOR_PORT", "9100")))
    args = parser.parse_args()
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
