# -*- coding: utf-8 -*-
"""免 Key 本地模型网关（OpenAI 兼容） v2.5

暴露端点：
  GET  /health
  GET  /v1/models
  POST /v1/images/generations   Pollinations 免 Key 出图（支持客户端断连快速释放锁、110s 排队窗口、20MB 安全读取上限）
  POST /v1/audio/speech         edge-tts 多语种（中/英/日/韩）自动路由 + 舞台情绪韵律映射 + Windows OneCore/SAPI 多语离线兜底
  POST /v1/chat/completions     AI Horde >=7B 模型分批创作 + 全题材感知（含女频虐恋/男频悬疑/战神/古风/科幻/奇幻）首尾锚定本地引擎
"""
from __future__ import annotations

import asyncio
import base64
import html
import io
import json
import random
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from PIL import Image

POLLINATIONS_IMAGE = "https://image.pollinations.ai/prompt/{prompt}"
IMAGE_MODELS = ["flux", "sana", "turbo"]
MAX_REMOTE_IMAGE_BYTES = 20 * 1024 * 1024

DEFAULT_VOICE_MAP = {
    "alloy": "zh-CN-XiaoxiaoNeural",
    "nova": "zh-CN-XiaoyiNeural",
    "shimmer": "zh-TW-HsiaoChenNeural",
    "onyx": "zh-CN-YunjianNeural",
    "echo": "zh-CN-YunxiNeural",
    "fable": "zh-CN-YunyangNeural",
}

LANG_VOICE_MAP: dict[str, dict[str, str]] = {
    "zh": DEFAULT_VOICE_MAP,
    "en": {
        "alloy": "en-US-AriaNeural",
        "nova": "en-US-JennyNeural",
        "shimmer": "en-US-MichelleNeural",
        "onyx": "en-US-GuyNeural",
        "echo": "en-US-EricNeural",
        "fable": "en-US-ChristopherNeural",
    },
    "ja": {
        "alloy": "ja-JP-NanamiNeural",
        "nova": "ja-JP-NanamiNeural",
        "shimmer": "ja-JP-NanamiNeural",
        "onyx": "ja-JP-KeitaNeural",
        "echo": "ja-JP-KeitaNeural",
        "fable": "ja-JP-KeitaNeural",
    },
    "ko": {
        "alloy": "ko-KR-SunHiNeural",
        "nova": "ko-KR-SunHiNeural",
        "shimmer": "ko-KR-SunHiNeural",
        "onyx": "ko-KR-InJoonNeural",
        "echo": "ko-KR-HyunsuMultilingualNeural",
        "fable": "ko-KR-InJoonNeural",
    },
    "th": {
        "alloy": "th-TH-PremwadeeNeural",
        "nova": "th-TH-PremwadeeNeural",
        "shimmer": "th-TH-PremwadeeNeural",
        "onyx": "th-TH-NiwatNeural",
        "echo": "th-TH-NiwatNeural",
        "fable": "th-TH-NiwatNeural",
    },
}

# 针对免费通道母语发音人较少的语种（日/韩/泰），按角色槽位注入自然基频与语速微差，彻底杜绝多角色同音！
ROLE_PROSODY_OFFSET: dict[str, dict[str, tuple[float, int]]] = {
    "ja": {
        "alloy": (1.00, 0),
        "nova": (1.05, 8),
        "shimmer": (0.96, -5),
        "onyx": (1.00, 0),
        "echo": (1.04, 5),
        "fable": (0.95, -7),
    },
    "ko": {
        "alloy": (1.00, 0),
        "nova": (1.05, 7),
        "shimmer": (0.96, -5),
        "onyx": (1.00, 0),
        "echo": (1.02, 2),
        "fable": (0.95, -7),
    },
    "th": {
        "alloy": (1.00, 0),
        "nova": (1.04, 6),
        "shimmer": (0.97, -5),
        "onyx": (1.00, 0),
        "echo": (1.04, 5),
        "fable": (0.95, -6),
    },
}

LANG_FALLBACK_PAIR: dict[str, tuple[str, str]] = {
    "zh": ("zh-CN-XiaoxiaoNeural", "zh-CN-YunjianNeural"),
    "en": ("en-US-AriaNeural", "en-US-GuyNeural"),
    "ja": ("ja-JP-NanamiNeural", "ja-JP-KeitaNeural"),
    "ko": ("ko-KR-SunHiNeural", "ko-KR-InJoonNeural"),
    "th": ("th-TH-PremwadeeNeural", "th-TH-NiwatNeural"),
}

# 离线兜底配置：(prefer_gender, pitch_if_same_gender, pitch_if_cross_gender, eq_filter)
OFFLINE_VOICE_PROFILES: dict[str, tuple[str, float, float, str]] = {
    "alloy": ("female", 1.00, 1.12, "equalizer=f=3200:t=q:w=1.2:g=1.5"),
    "nova": ("female", 1.06, 1.15, "highpass=f=120,equalizer=f=3800:t=q:w=1.3:g=2.5"),
    "shimmer": ("female", 0.96, 1.08, "equalizer=f=240:t=q:w=1.1:g=2.0,highshelf=f=7000:g=-1.5"),
    "echo": ("male", 1.01, 0.89, "equalizer=f=180:t=q:w=1.2:g=2.5,equalizer=f=2800:t=q:w=1.4:g=1.5"),
    "onyx": ("male", 0.98, 0.86, "equalizer=f=135:t=q:w=1.1:g=3.2,highshelf=f=6500:g=-1.5"),
    "fable": ("male", 0.95, 0.85, "equalizer=f=120:t=q:w=1.0:g=3.8,equalizer=f=2200:t=q:w=1.2:g=1.2"),
}

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36"

app = FastAPI(title="FreeGate", version="3.7")

_ASYNC_IMAGE_LOCK = asyncio.Lock()
_ASYNC_TTS_PROBE_LOCK = asyncio.Lock()
_ASYNC_VIDEO_SEM = asyncio.Semaphore(2)
_IMAGE_NEXT_AT: float = 0.0
_IMAGE_STATE: dict[str, Any] = {
    "last_ok": None,
    "last_error": None,
    "last_model": None,
    "last_ms": None,
    "cooldown_remaining_s": 0,
}

_TTS_STATE: dict[str, Any] = {
    "edge_disabled_until": 0.0,
    "consecutive_edge_failures": 0,
    "edge_tts_healthy": None,
    "_last_probe_ts": 0.0,
    "last_backend": None,
    "last_error": None,
    "last_ms": None,
}

_VIDEO_STATE: dict[str, Any] = {
    "last_ok": None,
    "last_error": None,
    "last_ms": None,
}

_BAD_ROLE_WORDS = {
    "旁白", "画外音", "独白", "内心独白", "解说", "解说员", "讲述人", "说书人",
    "系统", "系统提示", "系统警告", "系统播报", "AI主脑",
    "新闻播报", "新闻主播", "主持人", "广播", "热搜", "热搜榜", "弹幕", "直播弹幕", "网友", "吃瓜群众", "记者",
    "微信", "微信消息", "短信", "短信通知", "彩信", "手机", "手机屏幕", "屏幕显示", "来电", "来电显示", "通话中", "聊天记录", "朋友圈",
    "回忆", "闪回", "前世", "画面外", "离婚协议", "亲子鉴定", "孕检报告", "医院通知",
    "字幕", "黑屏", "转场", "全剧终", "画面", "语言要求", "小说标题", "视觉风格", "单集总时长", "当前改编进度", "单集完整短剧结构",
    "第一幕", "第二幕", "第三幕", "第一章", "第二章", "第三章", "第四章", "第五章",
    "主角", "对手", "众人", "知情人", "关键", "短剧", "故事", "大纲", "题材",
    "我", "你", "他", "她", "它", "咱", "老子", "小爷", "鄙人", "在下",
    "一个", "自己", "什么", "他们", "我们", "你们", "这个", "那个", "倒计时",
    "救我", "万丈", "红唇", "声音", "身旁", "眼底", "目光", "指尖", "掌心", "胸口", "耳畔",
    "少女", "少年", "男人", "女人", "老者", "黑影", "男子", "女子",
    "低声", "颤声", "沉声", "厉声", "冷声", "哑声", "低声道", "沉声道", "颤声问", "冷笑一声",
    "假意拭", "假意拭泪", "上前一步", "垂下眼帘", "唇角勾起", "冷冷开口", "神色平静", "修长手指",
    "次日", "次日清晨", "次日黄昏", "三天后", "半月后", "当夜", "深夜",
    "PS", "ps", "P.S", "注", "备注", "附注", "作者", "作者有话", "小剧场", "提示", "温馨提示",
    "更新时间", "读者群", "忍不住", "下意识", "不由得", "一口气", "所有人", "凤榻上", "太师椅",
}


def _http_get(url: str, timeout: int) -> tuple[bytes, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "image/*,*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read(MAX_REMOTE_IMAGE_BYTES + 1)
        if len(data) > MAX_REMOTE_IMAGE_BYTES:
            raise ValueError("远程图像超过 20MB 安全上限")
        return data, resp.headers.get("Content-Type", "")


def _parse_size(size: str | None) -> tuple[int, int]:
    if not size or "x" not in str(size):
        return 768, 1344
    try:
        w, h = str(size).lower().split("x", 1)
        w_i, h_i = max(64, min(1536, int(w))), max(64, min(1536, int(h)))
        if w_i == 1080 and h_i == 1920:
            return 768, 1344
        w_i = max(64, (w_i // 16) * 16)
        h_i = max(64, (h_i // 16) * 16)
        return w_i, h_i
    except ValueError:
        return 768, 1344


# ------------------------------------------------------------------ 图片


class ImageRequest(BaseModel):
    model: str | None = "flux"
    prompt: str
    negative_prompt: str | None = None
    image: str | None = None
    image_prompt: str | None = None
    n: int | None = 1
    size: str | None = "768x1344"
    response_format: str | None = "b64_json"
    seed: int | None = None


def _normalize_image_model(raw: str | None) -> str:
    m = (raw or "").strip().lower()
    if m in {"flux", "sana", "turbo"}:
        return m
    if m in {"", "video", "pollinations", "default"}:
        return "flux"
    return m


def _compact_pollinations_prompt(raw_prompt: str) -> str:
    """将冗长中文提示词提炼为 <=360 字符的高精度英文视觉描述，防止 >1900B URL 编码导致扩散模型语义崩塌画森林或擦边图！"""
    p = re.sub(r"\s+", " ", (raw_prompt or "").strip())
    is_turnaround = bool(re.search(r"三视图|正视图|侧视图|背视图|turnaround", p, re.I))
    if not re.search(r"[\u4e00-\u9fff]", p) and not is_turnaround:
        clean_en = re.sub(r"no text,\s*no watermark.*$", "", p, flags=re.I).strip(" ,.")
        return f"{clean_en[:300]}, modest formal attire, vertical 9:16 cinematic film still, sharp focus, clean frame, no watermark, no text"

    is_ancient = bool(re.search(r"古装|古风|宫廷|侯府|王府|正堂|喜堂|新房|大殿|金銮殿|天牢|汉服|锦袍|玄衣|战袍|孝服|囚衣|珠钗|凤袍|仙侠|修仙|宗门|断崖|城门|剑", p))
    ethnicity = "Western" if re.search(r"Western|欧美|\b(?:Ethan|Claire|Liam|Victoria|Marcus|Elena)\b", p, re.I) else (
        "Southeast Asian" if re.search(r"Southeast Asian|[\u0e00-\u0e7f]", p) else "East Asian"
    )
    explicit_fem = bool(re.search(r"女性|少女|女主|大女主|女配|女将|主母|王妃|公主|郡主|贵妃|夫人|小姐|\bfemale\b|\bwoman\b", p, re.I))
    explicit_male = bool(re.search(r"男性|男人|男主|少年|老者|王爷|世子|侯爷|皇上|皇帝|将军|长老|掌门|宗主|\bmale\b|\bman\b", p, re.I))
    male_hit = explicit_male or (bool(re.search(r"青年|西装|玄衣|锦袍|剑袍|法袍|道袍|风衣夹克|战术风衣|侦探|刑警|总裁|剑修|队长", p, re.I)) and not explicit_fem)
    fem_hit = explicit_fem or bool(re.search(r"礼服|长裙|风衣配黑长直|华服|狐裘|比甲|设计师", p, re.I))

    def _wardrobe_for_seg(seg_t: str, for_female: bool) -> str:
        if re.search(r"囚衣|铁链|枷锁|阶下囚", seg_t):
            return "tattered ancient prison garb bound in iron chains"
        if re.search(r"孝服|素白.*染血|染血.*披风|白衣染血|缟素", seg_t):
            return "white mourning hanfu robe stained with crimson blood"
        if re.search(r"黑金.*战袍|女将|铠甲|银甲|戎装|战甲", seg_t):
            return "black and gold brocade general armor and war cloak"
        if re.search(r"剑袍|道袍|法袍|仙侠|青衫|剑修", seg_t):
            return "flowing cyan-and-silver immortal xianxia sword robe" if not for_female else "flowing white-and-cyan xianxia robe"
        if for_female:
            return "crimson and gold traditional Chinese hanfu dress" if is_ancient else "tailored emerald or ivory formal coat-dress"
        return "dark gold-embroidered ancient Chinese robe and crown" if is_ancient else "tailored charcoal three-piece suit"

    if is_turnaround:
        gender_w = "woman" if (explicit_fem or (fem_hit and not explicit_male)) else "man"
        attire_t = _wardrobe_for_seg(p, gender_w == "woman")
        return (
            f"3-view character turnaround model sheet on pure flat light-grey studio background, "
            f"three full-body poses of the same 27-year-old {ethnicity} {gender_w} wearing {attire_t} in 3 equal columns: "
            f"[left column: front view], [middle column: side profile view], [right column: back view], "
            f"clean studio lighting, no text, no watermark"
        )[:390]

    # 镜别与运镜构图锚点（确保同一角色连续镜头景别与构图差异鲜明，杜绝同图克隆！）
    framing_en = "medium portrait framing"
    if re.search(r"特写|Close-up|Extreme Close-up", p, re.I):
        framing_en = "dramatic tight close-up portrait framing"
    elif re.search(r"广角|Wide Shot", p, re.I):
        framing_en = "wide cinematic environmental full-shot framing"
    elif re.search(r"过肩|越肩|Over-the-Shoulder", p, re.I):
        framing_en = "over-the-shoulder dramatic confrontation framing"
    elif re.search(r"近景", p):
        framing_en = "medium close-up chest-up framing"
    if re.search(r"仰拍", p):
        framing_en += ", low-angle heroic perspective"
    elif re.search(r"俯拍", p):
        framing_en += ", high-angle dramatic perspective"

    parts: list[str] = [f"vertical 9:16 cinematic drama film still, {framing_en}"]
    # 1. 画风媒介
    if re.search(r"国风动漫|国漫|二次元|赛璐璐|动漫", p):
        parts.append("high-detail Chinese anime cel-shaded illustration")
    elif re.search(r"韩漫|厚涂|漫剧", p):
        parts.append("refined Korean webtoon semi-realistic illustration")
    elif re.search(r"水墨|工笔", p):
        parts.append("oriental ink-wash painting style")
    elif re.search(r"皮克斯|3D", p, re.I):
        parts.append("stylized 3D feature animation lighting")
    else:
        parts.append("photorealistic live-action movie cinematography, 85mm lens")

    # 2. 场景空间锚点（彻底消灭办公室变森林溪流、拍卖会变公寓走廊、城门变悬崖！）
    scene_tags: list[str] = []
    for pat_s, en_s in (
        (r"拍卖会|拍卖厅|拍卖场|展柜|晚宴|宴会厅|订婚宴", "luxury crystal chandelier auction ballroom stage with spotlight"),
        (r"办公室|董事|会议室|集团|签约室|总裁|Executive|Obsidian", "modern luxury glass skyscraper CEO office interior"),
        (r"审讯室|刑侦|警局", "dimly lit police interrogation room with metal desk"),
        (r"医院|病房|手术室", "bright modern hospital corridor"),
        (r"天牢|地牢|牢房", "torch-lit ancient stone dungeon cell"),
        (r"城门|城楼|关隘|塞外", "snowy ancient Chinese fortress city gate"),
        (r"金銮殿|大殿|正堂|议事堂|宫闱|寝宫|侯府|王府|祠堂", "grand traditional Chinese palace hall interior with carved pillars"),
        (r"喜堂|新房|婚房|红烛", "traditional Chinese red candle wedding chamber"),
        (r"断剑崖|断崖|演武场|祭坛|宗门|山巅", "stormy mountain cliff ancient martial arts arena"),
        (r"公寓|出租屋|玄关|猫眼", "rainy night apartment hallway interior"),
        (r"民政局", "city civil registry steps in rain"),
        (r"别墅|豪宅|客厅|书房|露台", "upscale modern mansion living room interior"),
    ):
        if re.search(pat_s, p, re.I):
            scene_tags.append(en_s)
            break
    if not scene_tags:
        scene_tags.append("traditional Chinese courtyard hall" if is_ancient else "dramatic luxury urban indoor film set")
    parts.extend(scene_tags)

    # 3. 景别与人物主体（严格锁定性别、换装状态与双男/男女构图，彻底消灭换装失效与双男修仙变男女！）
    if re.search(r"纯场景环境|无多余人物|纯关键证物|无人物全身干扰", p):
        if re.search(r"蓝钻|钻石|戒指|珠宝", p):
            parts.append("macro close-up of a glowing royal blue diamond necklace in glass velvet display case under spotlight, no people")
        elif re.search(r"协议|合同|婚书|文件", p):
            parts.append("macro close-up of a formal legal contract document and fountain pen on dark desk, no people")
        elif re.search(r"手机|微信|短信", p):
            parts.append("close-up of a glowing smartphone screen on dark table, no people")
        else:
            parts.append("atmospheric environment and prop close-up shot, no people")
    else:
        has_two = bool(re.search(r"双人|左侧人物|右侧人物|对峙|two-shot", p, re.I))
        has_group = bool(re.search(r"多人戏剧|群像|ensemble", p, re.I))
        m_lr = re.search(r"左侧人物[：:](.+?)[；;]\s*右侧人物[：:](.+?)(?:，戏剧光影|，no text|$)", p)
        left_seg = m_lr.group(1) if m_lr else p
        right_seg = m_lr.group(2) if m_lr else p
        if has_two and male_hit and fem_hit:
            if re.search(r"囚衣|铁链|孝服|战袍|铠甲|战甲", p):
                left_is_fem = bool(re.search(r"女性|少女|女主|女配|女将|王妃|公主|夫人|小姐|裙|孝服", left_seg))
                fem_seg = left_seg if left_is_fem else right_seg
                male_seg = right_seg if left_is_fem else left_seg
                parts.append(
                    f"two-shot confrontation between an {ethnicity} man in {_wardrobe_for_seg(male_seg, False)} "
                    f"and an {ethnicity} woman in {_wardrobe_for_seg(fem_seg, True)}"
                )
            else:
                attire = "elaborate traditional Chinese hanfu robes" if is_ancient else "tailored dark business suit and formal evening coat"
                parts.append(f"dramatic two-shot confrontation between a handsome {ethnicity} man and a poised {ethnicity} woman in {attire}")
        elif has_two and male_hit and not fem_hit:
            attire = _wardrobe_for_seg(p, False) if is_ancient else "tailored dark business suits"
            parts.append(f"dramatic two-shot confrontation between two {ethnicity} men in {attire}")
        elif has_group:
            attire = "traditional Chinese court attire" if is_ancient else "formal business suits and modest evening gown"
            parts.append(f"tense three-person dramatic confrontation of {ethnicity} actors in {attire}")
        elif male_hit and not fem_hit:
            age_s = "50-year-old dignified" if re.search(r"五十岁|五十多岁|长者|威严长辈|严父|长老|老局长", p) else "28-year-old sharp-featured handsome"
            parts.append(f"portrait of one {age_s} {ethnicity} man in {_wardrobe_for_seg(p, False)}, intense gaze")
        elif fem_hit:
            age_s = "46-year-old regal" if re.search(r"四十五岁|四十八岁|主母|老夫人", p) else "25-year-old poised"
            parts.append(f"portrait of one {age_s} {ethnicity} woman in {_wardrobe_for_seg(p, True)}, expressive resolute eyes")
        else:
            parts.append(f"dramatic {ethnicity} protagonist in modest formal attire")

    if re.search(r"暴雨|雨夜", p):
        parts.append("rainy night neon reflections")
    elif re.search(r"风雪|大雪", p):
        parts.append("falling snow atmosphere")
    wardrobe_guard = "cinematic costume design" if re.search(r"囚衣|铁链|战损|染血|孝服|战袍|铠甲|战甲", p) else "modest formal wardrobe"
    tail_guard = f"dramatic rim lighting, {wardrobe_guard}, no watermark, no logo, no text"
    head_str = ", ".join(parts)
    max_head = max(120, 448 - len(tail_guard) - 2)
    if len(head_str) > max_head:
        head_str = head_str[:max_head].rsplit(",", 1)[0].rstrip()
    return f"{head_str}, {tail_guard}"


def _clean_pollinations_image_bytes(raw: bytes, target_w: int, target_h: int, requested_h: int) -> bytes:
    """物理裁除 Pollinations 偶发底部 48px 角标水印区并无损输出标准 PNG 字节流。"""
    with Image.open(io.BytesIO(raw)) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        if requested_h > target_h and h > 160:
            keep_h = max(64, int(round(h * (target_h / float(requested_h)))))
            rgb = rgb.crop((0, 0, w, min(h, keep_h)))
        else:
            # 兜底切除最底端 3.2% 水印带并按原尺寸平滑居中重构
            rgb = rgb.crop((0, 0, w, max(64, int(h * 0.966))))
        if rgb.size != (target_w, target_h):
            rgb = rgb.resize((target_w, target_h), Image.Resampling.LANCZOS)
        out_buf = io.BytesIO()
        rgb.save(out_buf, format="PNG")
        return out_buf.getvalue()


async def _fetch_image_preemptible(url: str, timeout_s: int, request: Request) -> tuple[bytes, str]:
    """上游阻塞拉图期间每 0.3s 监测客户端断连，一旦断连 ≤0.35s 立即抢占释放 _ASYNC_IMAGE_LOCK！"""
    fut = asyncio.ensure_future(asyncio.to_thread(_http_get, url, timeout_s))
    while not fut.done():
        done, _ = await asyncio.wait({fut}, timeout=0.3)
        if done:
            return fut.result()
        if await request.is_disconnected():
            fut.cancel()
            raise HTTPException(status_code=499, detail="客户端已取消生图请求")
    return await fut


@app.post("/v1/images/generations")
async def images_generations(req: ImageRequest, request: Request) -> JSONResponse:
    """转发到 Pollinations：自动提炼精简英文提示词防崩塌 + safe=true 防擦边 + 底部出血裁边 100% 物理净除水印 + 自适应退避。"""
    global _IMAGE_NEXT_AT
    width, height = _parse_size(req.size)
    req_height = min(1536, ((height + 48) // 16) * 16) if height >= 512 else height
    primary_model = _normalize_image_model(req.model)
    prompt = (req.prompt or "").strip()[:1000]
    if not prompt:
        raise HTTPException(status_code=400, detail="prompt 不能为空")
    send_prompt = _compact_pollinations_prompt(prompt)

    started = time.time()
    last_error = ""
    attempts: list[str | None] = []
    for cand_m in (primary_model, "flux", "turbo", None):
        if cand_m not in attempts:
            attempts.append(cand_m)
    base_seed = req.seed if req.seed is not None else random.randint(1, 10**8)

    async with _ASYNC_IMAGE_LOCK:
        for idx, candidate in enumerate(attempts):
            if await request.is_disconnected():
                raise HTTPException(status_code=499, detail="客户端已取消生图请求")
            wait_gap = _IMAGE_NEXT_AT - time.time()
            if wait_gap > 0:
                if wait_gap > 110:
                    last_error = f"免费生图冷却剩余 {int(wait_gap)}s"
                    break
                while True:
                    rem = _IMAGE_NEXT_AT - time.time()
                    if rem <= 0:
                        break
                    if await request.is_disconnected():
                        raise HTTPException(status_code=499, detail="客户端已取消生图排队")
                    await asyncio.sleep(min(0.4, rem))

            actual_seed = base_seed + idx
            params: dict[str, Any] = {
                "width": width,
                "height": req_height,
                "seed": actual_seed,
                "nologo": "true",
                "safe": "true",
            }
            if candidate:
                params["model"] = candidate
            url = POLLINATIONS_IMAGE.format(prompt=urllib.parse.quote(send_prompt, safe="")) + "?" + urllib.parse.urlencode(params)

            try:
                raw, ctype = await _fetch_image_preemptible(url, 75, request)
            except HTTPException:
                raise
            except urllib.error.HTTPError as exc:
                raw_err_b = exc.read()[:300]
                detail = raw_err_b.decode("utf-8", "ignore")
                if "\x00" in detail or "JFIF" in detail or "PNG" in detail[:16]:
                    detail = "上游免费通道当前档位配额繁忙"
                last_error = f"HTTP {exc.code}: {detail[:160]}"
                retry_match = re.search(r"Retry after\s+(\d+)s", detail, re.I)
                if exc.code == 402:
                    # Pollinations 匿名通道 IP 桶限速约 15s/张：推进 15.5s 冷却窗口后重试一次即可稳拿 200 OK
                    _IMAGE_NEXT_AT = time.time() + 15.5
                    if idx < len(attempts) - 1 and (time.time() - started + 15.5) < 95:
                        continue
                    break
                if exc.code == 429:
                    wait_s = int(retry_match.group(1)) + 2 if retry_match else 12
                    _IMAGE_NEXT_AT = time.time() + min(35, wait_s)
                    if idx < len(attempts) - 1 and (time.time() - started + wait_s) < 75:
                        continue
                    break
                if exc.code in (500, 502, 503, 504):
                    wait_s = min(10, int(retry_match.group(1)) + 2) if retry_match else 2 * (idx + 1)
                    _IMAGE_NEXT_AT = max(_IMAGE_NEXT_AT, time.time() + wait_s)
                    continue
                break
            except Exception as exc:  # noqa: BLE001
                last_error = f"{type(exc).__name__}: {exc}"
                _IMAGE_NEXT_AT = max(_IMAGE_NEXT_AT, time.time() + 2.0)
                continue

            if not raw or len(raw) < 2048 or "image" not in ctype.lower():
                last_error = f"返回非有效图片（{ctype}, {len(raw)}B）"
                _IMAGE_NEXT_AT = max(_IMAGE_NEXT_AT, time.time() + 2.0)
                continue

            try:
                clean_png = await asyncio.to_thread(_clean_pollinations_image_bytes, raw, width, height, req_height)
            except Exception:  # noqa: BLE001
                clean_png = raw

            _IMAGE_NEXT_AT = time.time() + 15.5
            _IMAGE_STATE.update(
                {
                    "last_ok": time.strftime("%H:%M:%S"),
                    "last_error": None,
                    "last_model": candidate or "default",
                    "last_ms": int((time.time() - started) * 1000),
                }
            )
            return JSONResponse(
                {
                    "created": int(time.time()),
                    "model": candidate or "default",
                    "seed": actual_seed,
                    "ref_locked": False,
                    "data": [{"b64_json": base64.b64encode(clean_png).decode("ascii"), "revised_prompt": send_prompt}],
                }
            )

    _IMAGE_STATE["last_error"] = last_error[:200]
    raise HTTPException(status_code=502, detail=f"Pollinations 出图失败：{last_error}")


# ------------------------------------------------------------------ 语音（多语种自适应 + 舞台情绪韵律映射）


class SpeechRequest(BaseModel):
    model: str | None = "edge-tts"
    input: str
    voice: str | None = "alloy"
    response_format: str | None = "mp3"
    speed: float | None = 1.0


def _detect_tts_lang(text: str) -> str:
    if re.search(r"[\uac00-\ud7af\u3130-\u318f]", text):
        return "ko"
    if re.search(r"[\u0e00-\u0e7f]", text):
        return "th"
    if re.search(r"[\u3040-\u30ff\u31f0-\u31ff]", text):
        return "ja"
    has_cjk = bool(re.search(r"[\u4e00-\u9fff]", text))
    if not has_cjk and len(re.findall(r"[A-Za-z]", text)) >= 2:
        return "en"
    return "zh"


def _edge_voice_and_offset(voice: str | None, text: str = "") -> tuple[str, float, int, str]:
    v = (voice or "").strip()
    v_low = v.lower()
    lang = _detect_tts_lang(text)
    lang_map = LANG_VOICE_MAP.get(lang, DEFAULT_VOICE_MAP)
    fem_fb, male_fb = LANG_FALLBACK_PAIR.get(lang, LANG_FALLBACK_PAIR["zh"])
    slot = v_low if v_low in DEFAULT_VOICE_MAP else ("alloy" if not v else "")
    if slot:
        resolved = lang_map.get(slot, DEFAULT_VOICE_MAP[slot])
        r_spd, r_pit = (ROLE_PROSODY_OFFSET.get(lang) or {}).get(slot, (1.0, 0))
        fb_v = male_fb if slot in {"onyx", "echo", "fable"} else fem_fb
        return resolved, r_spd, r_pit, fb_v
    if v_low == "ko-kr-hyunsuneural":
        v = "ko-KR-HyunsuMultilingualNeural"
    want_male = any(k in v_low for k in ("yunjian", "yunxi", "yunyang", "guy", "eric", "christopher", "keita", "daichi", "naoki", "injoon", "hyunsu", "bongjin", "niwat", "male"))
    return v, 1.0, 0, (male_fb if want_male else fem_fb)


def _edge_voice(voice: str | None, text: str = "") -> str:
    return _edge_voice_and_offset(voice, text)[0]


_STAGE_HINT_WORDS = re.compile(
    r"^(?:"
    r"(?:(?:内心)?(?:OS|独白|心声)|旁白|画外(?:音)?|闪回|回忆|前世|电话(?:那头|音)?|微信(?:语音|消息)?|短信|冷笑|苦笑|轻笑|嗤笑|嘲讽|讥讽|哽咽|哭腔|哭声|泣声|抽泣|愤怒|暴怒|震怒|气愤|恼怒|怒(?:吼|道|喝|声)?|咆哮|厉喝|厉声|低声|压低(?:声音)?|沙哑|哑声|冷声|沉声|轻声|柔声|颤抖|颤声|阴冷|慌张|喘息|绝望|崩溃|咬牙(?:切齿)?|挑眉|抬眸|转身|停顿|叹气|耳语|威严|伪善|急切|惊恐|尖叫)(?:[\u4e00-\u9fa5，,。！!？?\s]{0,4})"
    r"|(?:心の声|モノローグ|泣き声|怒り|震え声|冷笑|ささやき|속마음|독백|울먹이며|분노|비웃음|떨리는\s*목소리|เสียงในใจ|ร้องไห้|โกรธ|เสียงสั่น)"
    r"|(?:os|v\.?o\.?)(?:[\s:：]+[\u4e00-\u9fa5A-Za-z ]{1,6})?"
    r"|(?:voice[-\s]?over|off[-\s]?screen|flashback|phone|aside|thought|coldly|softly|whisper(?:ing|s)?|angrily|furious(?:ly)?|shouting|screaming|sigh(?:s|ing)?|laugh(?:s|ing)?|chuckle(?:s)?|sob(?:s|bing)?|trembling|quivering|panting|gasping|sarcastic(?:ally)?|pause|beat)(?![A-Za-z0-9\-_])(?:\s+[A-Za-z]{1,12})?"
    r")$",
    re.I,
)
_DIGIT_MAP = str.maketrans("0123456789", "零一二三四五六七八九")


def _extract_emotion_prosody(raw_text: str) -> tuple[float, int, str]:
    """从舞台提示括号（含圆括号与方括号）中提取情绪韵律微调参数 (speed_mul, pitch_hz, volume_str)。"""
    parens = " ".join(re.findall(r"[（(\[]([^）)\]]{1,22})[）)\]]", raw_text or ""))
    if not parens:
        return 1.0, 0, "+0%"
    if re.search(r"怒吼|咆哮|怒喝|厉喝|厉声|尖叫|怒道|愤怒|暴怒|震怒|气愤|恼怒|怒声|怒り|분노|โกรธ|shouting|screaming|angrily|furious", parens, re.I):
        return 1.07, 8, "+16%"
    if re.search(r"哽咽|哭腔|哭声|泣声|抽泣|颤抖|颤声|叹气|绝望|崩溃|泣き声|震え声|울먹|떨리는|ร้องไห้|เสียงสั่น|sobbing|trembling|quivering|sigh", parens, re.I):
        return 0.91, -6, "-8%"
    if re.search(r"低声|压低|耳语|沙哑|哑声|冷声|沉声|冷笑|嗤笑|嘲讽|讥讽|伪善|阴冷|ささやき|비웃음|whisper|softly|coldly|sarcastic", parens, re.I):
        return 0.93, -7, "-18%"
    if re.search(r"轻声|柔声|苦笑|轻笑", parens, re.I):
        return 0.94, -3, "-8%"
    if re.search(r"急切|惊恐|慌张|喘息|panting|gasping", parens, re.I):
        return 1.10, 6, "+8%"
    return 1.0, 0, "+0%"


def _clean_tts_text(text: str) -> str:
    """精准剥离句首旁白/OS头与舞台情绪提示括号（圆括号+方括号），英文采用半角标点，100% 保护剧情括号。"""
    s = html.unescape(text or "").replace("\u3000", " ").strip()
    if not s:
        return ""
    lang = _detect_tts_lang(s)
    pause_comma = ", " if lang == "en" else (" " if lang == "th" else "，")

    m_os = re.match(
        r"^(?:(?:旁白|画外音|解说|解说员|讲述人|说书人|系统|系统提示|系统警告|系统播报|AI主脑|新闻播报|新闻主播|主持人|广播|Narrator|System|Voiceover|VO)"
        r"|(?:[（(\[]\s*(?:OS|VO|内心OS|独白)\s*[）)\]]\s*)?(?:我|[\u4e00-\u9fa5\u3040-\u30ff\uac00-\ud7af\u0e00-\u0e7fA-Za-z .'\-]{1,24})(?:\s*[（(\[](?:内心)?(?:OS|独白|心声|旁白|回忆|闪回|电话那头|心の声|속마음|เสียงในใจ|aside|thought)[）)\]])?(?:\s*[（(\[][^）)\]\n]{1,20}[）)\]])?)\s*[：:]\s*(.+)$",
        s,
        re.I,
    )
    if m_os:
        s = m_os.group(1).strip()

    def _replace_paren(match: re.Match[str]) -> str:
        inner = match.group(1).strip()
        if not inner:
            return ""
        if _STAGE_HINT_WORDS.match(inner):
            start, end = match.span()
            return pause_comma if (start > 0 and end < len(s)) else ""
        if match.group(0).startswith("["):
            return match.group(0)
        return f"{pause_comma}{inner}{pause_comma}" if (match.start() > 0 and match.end() < len(s)) else inner

    s = re.sub(r"[（(\[]([^）)\]]*)[）)\]]", _replace_paren, s)
    if lang == "en":
        s = re.sub(r",\s*,+", ", ", s)
        s = re.sub(r",\s*(?=[.!?;])", "", s).strip(" ,")
    elif lang == "th":
        s = re.sub(r"\s{2,}", " ", s).strip(" ，,")
    else:
        s = re.sub(r"[，,]{2,}", "，", s)
        s = re.sub(r"[，,]\s*(?=[。！？!?；;])", "", s).strip(" ，")
        s = re.sub(r"(?<!\d)((?:19|20)\d{2})年", lambda m: m.group(1).translate(_DIGIT_MAP) + "年", s)
    return s or text.strip()


def _resolve_offline_profile(voice: str | None) -> tuple[str, float, float, str, str]:
    v = (voice or "alloy").strip().lower()
    if v in OFFLINE_VOICE_PROFILES:
        g, p_same, p_cross, eq = OFFLINE_VOICE_PROFILES[v]
        return g, p_same, p_cross, eq, v
    if any(k in v for k in ("yunjian", "yunyang", "yunje", "wanlung", "guy", "christopher", "keita", "injoon", "bongjin", "niwat", "pattara", "benjamin", "charles", "male")):
        g, p_same, p_cross, eq = OFFLINE_VOICE_PROFILES["onyx"]
        return g, p_same, p_cross, eq, "onyx"
    if any(k in v for k in ("yunxi", "yunxia", "eric", "daichi", "naoki", "hyunsu", "alex")):
        g, p_same, p_cross, eq = OFFLINE_VOICE_PROFILES["echo"]
        return g, p_same, p_cross, eq, "echo"
    if any(k in v for k in ("xiaoyi", "xiaobei", "jenny", "aoi", "jimin", "achara", "anna")):
        g, p_same, p_cross, eq = OFFLINE_VOICE_PROFILES["nova"]
        return g, p_same, p_cross, eq, "nova"
    if any(k in v for k in ("xiaomo", "hsiaochen", "xiaoni", "hiugaai", "michelle", "shiori", "seohyeon", "premwadee", "bella")):
        g, p_same, p_cross, eq = OFFLINE_VOICE_PROFILES["shimmer"]
        return g, p_same, p_cross, eq, "shimmer"
    g, p_same, p_cross, eq = OFFLINE_VOICE_PROFILES["alloy"]
    return g, p_same, p_cross, eq, "alloy"


def _build_atempo_chain(tempo: float) -> list[str]:
    t = max(0.5, min(2.6, round(tempo, 3)))
    if abs(t - 1.0) <= 0.015:
        return []
    if t > 1.75 or t < 0.60:
        half = round(t ** 0.5, 3)
        return [f"atempo={half}", f"atempo={half}"]
    return [f"atempo={t}"]


_HANGUL_LEAD = ["g", "kk", "n", "d", "tt", "r", "m", "b", "pp", "s", "ss", "", "j", "jj", "ch", "k", "t", "p", "h"]
_HANGUL_VOWEL = ["a", "ae", "ya", "yae", "eo", "e", "yeo", "ye", "o", "wa", "wae", "oe", "yo", "u", "wo", "we", "wi", "yu", "eu", "ui", "i"]
_HANGUL_TAIL = ["", "k", "k", "k", "n", "n", "n", "t", "l", "k", "m", "p", "l", "l", "p", "l", "m", "p", "p", "t", "t", "ng", "t", "t", "k", "t", "p", "t"]
_KANA_ROMAJI = {
    "あ": "a", "い": "i", "う": "u", "え": "e", "お": "o",
    "か": "ka", "き": "ki", "く": "ku", "け": "ke", "こ": "ko",
    "さ": "sa", "し": "shi", "す": "su", "せ": "se", "そ": "so",
    "た": "ta", "ち": "chi", "つ": "tsu", "て": "te", "と": "to",
    "な": "na", "に": "ni", "ぬ": "nu", "ね": "ne", "の": "no",
    "は": "ha", "ひ": "hi", "ふ": "fu", "へ": "he", "ほ": "ho",
    "ま": "ma", "み": "mi", "む": "mu", "め": "me", "も": "mo",
    "や": "ya", "ゆ": "yu", "よ": "yo",
    "ら": "ra", "り": "ri", "る": "ru", "れ": "re", "ろ": "ro",
    "わ": "wa", "を": "o", "ん": "n",
    "が": "ga", "ぎ": "gi", "ぐ": "gu", "げ": "ge", "ご": "go",
    "ざ": "za", "じ": "ji", "ず": "zu", "ぜ": "ze", "ぞ": "zo",
    "だ": "da", "ぢ": "ji", "づ": "zu", "で": "de", "ど": "do",
    "ば": "ba", "び": "bi", "ぶ": "bu", "べ": "be", "ぼ": "bo",
    "ぱ": "pa", "ぴ": "pi", "ぷ": "pu", "ぺ": "pe", "ぽ": "po",
    "ゃ": "ya", "ゅ": "yu", "ょ": "yo", "っ": "", "ー": "",
}
_THAI_RTGS = {
    "ก": "ka", "ข": "kha", "ฃ": "kha", "ค": "kha", "ฅ": "kha", "ฆ": "kha", "ง": "nga",
    "จ": "cha", "ฉ": "cha", "ช": "cha", "ซ": "sa", "ฌ": "cha", "ญ": "ya",
    "ฎ": "da", "ฏ": "ta", "ฐ": "tha", "ฑ": "tha", "ฒ": "tha", "ณ": "na",
    "ด": "da", "ต": "ta", "ถ": "tha", "ท": "tha", "ธ": "tha", "น": "na",
    "บ": "ba", "ป": "pa", "ผ": "pha", "ฝ": "fa", "พ": "pha", "ฟ": "fa", "ภ": "pha", "ม": "ma",
    "ย": "ya", "ร": "ra", "ล": "la", "ว": "wa", "ศ": "sa", "ษ": "sa", "ส": "sa", "ห": "ha", "ฬ": "la", "อ": "a", "ฮ": "ha",
    "ะ": "a", "า": "a", "ำ": "am", "ิ": "i", "ี": "i", "ึ": "ue", "ื": "ue", "ุ": "u", "ู": "u",
    "เ": "e", "แ": "ae", "โ": "o", "ใ": "ai", "ไ": "ai", "ั": "a",
}


def _phonetic_romanize_fallback(text: str, lang: str) -> str:
    """当本机 Windows 未安装韩语/日语/泰语离线语音包且云端限流时，转写为自然音节供英语神经网络声线朗读，杜绝静音 502。"""
    out: list[str] = []
    for ch in text:
        code = ord(ch)
        if 0xAC00 <= code <= 0xD7A3:
            s_idx = code - 0xAC00
            l_idx = s_idx // 588
            v_idx = (s_idx % 588) // 28
            t_idx = s_idx % 28
            out.append(_HANGUL_LEAD[l_idx] + _HANGUL_VOWEL[v_idx] + _HANGUL_TAIL[t_idx] + " ")
        elif 0x30A1 <= code <= 0x30F6:
            hira = chr(code - 0x60)
            out.append(_KANA_ROMAJI.get(hira, " ") + " ")
        elif 0x3041 <= code <= 0x3096 or ch == "ー":
            out.append(_KANA_ROMAJI.get(ch, " ") + " ")
        elif 0x0E00 <= code <= 0x0E7F:
            if ch in _THAI_RTGS:
                out.append(_THAI_RTGS[ch])
            elif 0x0E47 <= code <= 0x0E4E:
                continue
            else:
                out.append(" ")
        elif ch in "。、！？「」『』":
            out.append({"。": ". ", "、": ", ", "！": "! ", "？": "? "}.get(ch, " "))
        else:
            out.append(ch)
    res = re.sub(r"\s+", " ", "".join(out)).strip()
    return res if len(res) >= 2 else "Hello."


_SAPI_SEM = threading.Semaphore(2)


def _windows_sapi_mp3(text: str, voice: str | None, speed: float | None, emo_vol: str = "+0%") -> tuple[bytes, str]:
    """多语种自适应 WinRT OneCore / SAPI5 离线合成（支持 zh-*/en-*/ja-*/ko-*/th-* 原生发音人 + 缺语言包音节转写兜底）。"""
    spd = max(0.7, min(1.6, float(speed or 1.0)))
    lang = _detect_tts_lang(text)
    lang_prefix = {"en": "en-*", "ja": "ja-*", "ko": "ko-*", "th": "th-*"}.get(lang, "zh-*")
    want_gender, p_same, p_cross, eq_flt, profile_name = _resolve_offline_profile(voice)
    prefer_yaoyao = "1" if profile_name in {"nova", "shimmer"} else "0"
    fallback_roman = _phonetic_romanize_fallback(text, lang) if lang in {"ko", "ja", "th"} else text

    with tempfile.TemporaryDirectory(prefix="freegate_tts_") as td:
        td_path = Path(td)
        txt_file = td_path / "input.txt"
        rom_file = td_path / "roman.txt"
        wav_file = td_path / "speech.wav"
        mp3_file = td_path / "speech.mp3"
        txt_file.write_text(text, encoding="utf-8")
        rom_file.write_text(fallback_roman, encoding="utf-8")

        safe_txt_ps = str(txt_file).replace("'", "''")
        safe_rom_ps = str(rom_file).replace("'", "''")
        safe_wav_ps = str(wav_file).replace("'", "''")

        ps_script = td_path / "speak.ps1"
        ps_code = f"""
$ErrorActionPreference = 'Stop'
$text = [System.IO.File]::ReadAllText('{safe_txt_ps}', [System.Text.Encoding]::UTF8)
$romanText = [System.IO.File]::ReadAllText('{safe_rom_ps}', [System.Text.Encoding]::UTF8)
$wantMale = '{want_gender}' -eq 'male'
$preferYaoyao = '{prefer_yaoyao}' -eq '1'
$langGlob = '{lang_prefix}'
$usedGender = 'female'
$done = $false

try {{
    [void][Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType = WindowsRuntime]
    [void][Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType = WindowsRuntime]
    Add-Type -AssemblyName System.Runtime.WindowsRuntime
    $asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {{ $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' }})[0]
    $synth = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
    $allVoices = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices
    $pool = @($allVoices | Where-Object {{ $_.Language -like $langGlob }})
    $speakBody = $text
    if ($pool.Count -eq 0 -and $langGlob -ne 'zh-*') {{
        $speakBody = $romanText
        $pool = @($allVoices | Where-Object {{ $_.Language -like 'en-*' }})
    }} elseif ($pool.Count -eq 0) {{
        $pool = @($allVoices | Where-Object {{ $_.Language -like 'zh-*' }})
    }}
    if ($pool.Count -gt 0) {{
        $chosen = $null
        if ($wantMale) {{
            $chosen = $pool | Where-Object {{ $_.Gender -eq [Windows.Media.SpeechSynthesis.VoiceGender]::Male -or $_.DisplayName -match 'Kangkang|Yun|David|Mark|George|Ichiro' }} | Select-Object -First 1
        }} else {{
            $femList = @($pool | Where-Object {{ $_.Gender -eq [Windows.Media.SpeechSynthesis.VoiceGender]::Female -or $_.DisplayName -match 'Xiaoxiao|Yaoyao|Huihui|Zira|Hazel|Haruka|Heami' }})
            if ($preferYaoyao) {{
                $chosen = $femList | Where-Object {{ $_.DisplayName -match 'Yaoyao|Xiaoyi|Xiaomo|Hazel' }} | Select-Object -First 1
                if (-not $chosen -and $femList.Count -gt 1) {{ $chosen = $femList[1] }}
            }}
            if (-not $chosen -and $femList.Count -gt 0) {{ $chosen = $femList[0] }}
        }}
        if (-not $chosen) {{ $chosen = $pool[0] }}
        $synth.Voice = $chosen
        $usedGender = if ($chosen.Gender -eq [Windows.Media.SpeechSynthesis.VoiceGender]::Male -or $chosen.DisplayName -match 'Kangkang|David|Mark|George|Ichiro') {{ 'male' }} else {{ 'female' }}
        $op = $synth.SynthesizeTextToStreamAsync($speakBody)
        $task = $asTask.MakeGenericMethod([Windows.Media.SpeechSynthesis.SpeechSynthesisStream]).Invoke($null, @($op))
        $stream = $task.GetAwaiter().GetResult()
        $size = [uint32]$stream.Size
        $reader = New-Object Windows.Storage.Streams.DataReader($stream.GetInputStreamAt(0))
        $loadOp = $reader.LoadAsync($size)
        $loadTask = $asTask.MakeGenericMethod([uint32]).Invoke($null, @($loadOp))
        [void]$loadTask.GetAwaiter().GetResult()
        $bytes = New-Object byte[]($size)
        $reader.ReadBytes($bytes)
        [System.IO.File]::WriteAllBytes('{safe_wav_ps}', $bytes)
        $reader.Dispose(); $stream.Dispose(); $synth.Dispose()
        if ($size -gt 1024) {{ $done = $true }}
    }}
}} catch {{
    $done = $false
    $usedGender = 'female'
}}

if (-not $done) {{
    $usedGender = 'female'
    Add-Type -AssemblyName System.Speech
    $sapi = New-Object System.Speech.Synthesis.SpeechSynthesizer
    $installed = @($sapi.GetInstalledVoices())
    $voices = @($installed | Where-Object {{ $_.VoiceInfo.Culture.Name -like $langGlob }})
    $speakBody = $text
    if ($voices.Count -eq 0) {{
        $speakBody = $romanText
        $voices = @($installed | Where-Object {{ $_.VoiceInfo.Culture.Name -like 'en-*' }})
        if ($voices.Count -eq 0) {{ $voices = $installed }}
    }}
    $vPick = $null
    if ($wantMale) {{
        $vPick = $voices | Where-Object {{ $_.VoiceInfo.Gender -eq 'Male' -or $_.VoiceInfo.Name -match 'Kangkang|David|Mark' }} | Select-Object -First 1
    }} else {{
        $fems = @($voices | Where-Object {{ $_.VoiceInfo.Gender -eq 'Female' -or $_.VoiceInfo.Name -match 'Huihui|Yaoyao|Zira' }})
        if ($preferYaoyao) {{
            $vPick = $fems | Where-Object {{ $_.VoiceInfo.Name -match 'Yaoyao' }} | Select-Object -First 1
            if (-not $vPick -and $fems.Count -gt 1) {{ $vPick = $fems[1] }}
        }}
        if (-not $vPick -and $fems.Count -gt 0) {{ $vPick = $fems[0] }}
    }}
    if (-not $vPick -and $voices.Count -gt 0) {{ $vPick = $voices[0] }}
    if ($vPick) {{
        $sapi.SelectVoice($vPick.VoiceInfo.Name)
        $usedGender = if ($vPick.VoiceInfo.Gender -eq 'Male' -or $vPick.VoiceInfo.Name -match 'Kangkang|David|Mark') {{ 'male' }} else {{ 'female' }}
    }}
    $sapi.Rate = 0
    $sapi.SetOutputToWaveFile('{safe_wav_ps}')
    $sapi.Speak($speakBody)
    $sapi.Dispose()
}}
Write-Output "GENDER:$usedGender"
"""
        ps_script.write_text(ps_code, encoding="utf-8-sig")
        with _SAPI_SEM:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-Sta", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(ps_script)],
                capture_output=True,
                text=True,
                timeout=52,
                encoding="utf-8",
                errors="ignore",
            )
        if proc.returncode != 0 or not wav_file.exists() or wav_file.stat().st_size < 1024:
            err = (proc.stderr or proc.stdout or "wav 生成失败").strip()[:160]
            raise RuntimeError(f"Windows 离线语音失败：{err}")

        actual_gender = "male" if "GENDER:male" in (proc.stdout or "") else "female"
        # 避免原生英文男声被二次降调失真
        if actual_gender == want_gender and lang != "zh" and actual_gender == "male":
            pitch_ratio = 1.0
        else:
            pitch_ratio = p_same if actual_gender == want_gender else p_cross
        tempo_comp = (1.0 / pitch_ratio) * spd

        af_parts = ["aresample=24000"]
        if abs(pitch_ratio - 1.0) > 0.015:
            af_parts.append(f"asetrate={int(round(24000 * pitch_ratio))}")
            af_parts.append("aresample=24000")
        af_parts.extend(_build_atempo_chain(tempo_comp))
        if eq_flt:
            af_parts.append(eq_flt)
        af_parts.append("dynaudnorm=f=150:g=7:p=0.86")
        if emo_vol.startswith("+"):
            af_parts.append("volume=1.18,alimiter=limit=0.92:level=0")
        elif emo_vol in {"-18%", "-8%"}:
            af_parts.append("volume=0.72" if emo_vol == "-18%" else "volume=0.86")

        ff_cmd = [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(wav_file),
            "-af", ",".join(af_parts),
            "-ar", "24000", "-ac", "1",
            "-codec:a", "libmp3lame", "-qscale:a", "3", str(mp3_file),
        ]
        ff_proc = subprocess.run(
            ff_cmd,
            capture_output=True,
            text=True,
            timeout=20,
            encoding="utf-8",
            errors="ignore",
        )
        if ff_proc.returncode != 0 or not mp3_file.exists():
            raise RuntimeError(f"ffmpeg 音频塑形失败：{(ff_proc.stderr or '')[:160]}")
        return mp3_file.read_bytes(), f"{profile_name}:{actual_gender}:{lang}"


@app.post("/v1/audio/speech")
async def audio_speech(req: SpeechRequest) -> Response:
    started = time.time()
    raw_input = req.input or ""
    emo_spd_mul, emo_pitch_hz, emo_vol = _extract_emotion_prosody(raw_input)
    text = _clean_tts_text(raw_input)
    if not text:
        raise HTTPException(status_code=400, detail="input 不能为空")
    lang = _detect_tts_lang(text)
    if len(text) < 2:
        text = text + ("." if lang == "en" else (" " if lang == "th" else "。"))

    voice, role_spd_mul, role_pitch_hz, fb_voice = _edge_voice_and_offset(req.voice, text=text)
    eff_spd = max(0.7, min(1.6, float(req.speed or 1.0) * emo_spd_mul * role_spd_mul))
    total_pitch_hz = max(-20, min(20, int(emo_pitch_hz + role_pitch_hz)))
    last_error = ""
    if time.time() >= float(_TTS_STATE.get("edge_disabled_until") or 0):
        try:
            import edge_tts

            rate = f"{int((eff_spd - 1.0) * 100):+d}%" if abs(eff_spd - 1.0) > 0.01 else "+0%"
            pitch_str = f"{total_pitch_hz:+d}Hz"

            async def _fetch_edge_audio(v_use: str, use_prosody: bool = True) -> tuple[bytes, list[dict[str, Any]]]:
                buf = io.BytesIO()
                wb_list: list[dict[str, Any]] = []
                comm = (
                    edge_tts.Communicate(text, v_use, rate=rate, pitch=pitch_str, volume=emo_vol)
                    if use_prosody and (total_pitch_hz != 0 or emo_vol != "+0%")
                    else edge_tts.Communicate(text, v_use, rate=rate)
                )
                async for chunk in comm.stream():
                    ctype_k = chunk.get("type")
                    if ctype_k == "audio":
                        buf.write(chunk["data"])
                    elif ctype_k == "WordBoundary" and len(wb_list) < 160:
                        s_sec = round(float(chunk.get("offset") or 0) / 10_000_000.0, 3)
                        d_sec = round(float(chunk.get("duration") or 0) / 10_000_000.0, 3)
                        w_txt = str(chunk.get("text") or "")
                        if w_txt:
                            wb_list.append({"s": s_sec, "e": round(s_sec + max(0.03, d_sec), 3), "t": w_txt})
                return buf.getvalue(), wb_list

            used_voice = voice
            try:
                audio, word_bounds = await _fetch_edge_audio(voice, True)
            except Exception:
                try:
                    audio, word_bounds = await _fetch_edge_audio(voice, False)
                except Exception:
                    if fb_voice and fb_voice != voice:
                        used_voice = fb_voice
                        audio, word_bounds = await _fetch_edge_audio(fb_voice, True)
                    else:
                        raise

            if len(audio) >= 1024:
                _TTS_STATE.update(
                    {
                        "consecutive_edge_failures": 0,
                        "edge_disabled_until": 0.0,
                        "edge_tts_healthy": True,
                        "_last_probe_ts": time.time(),
                        "last_backend": f"edge-tts:{used_voice}",
                        "last_error": None,
                        "last_ms": int((time.time() - started) * 1000),
                    }
                )
                resp_headers = {"X-TTS-Backend": f"edge-tts:{used_voice}"}
                if word_bounds:
                    wb_b64 = base64.b64encode(json.dumps(word_bounds, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).decode("ascii")
                    if len(wb_b64) <= 6144:
                        resp_headers["X-TTS-Word-Boundaries"] = wb_b64
                return Response(
                    content=audio,
                    media_type="audio/mpeg",
                    headers=resp_headers,
                )
            last_error = f"edge-tts 音频过小（{len(audio)}B）"
        except Exception as exc:  # noqa: BLE001
            last_error = f"{type(exc).__name__}: {exc}"
            if any(k in last_error for k in ("403", "Handshake", "ConnectError", "ClientConnectorError", "TimeoutError")):
                now_f = time.time()
                _TTS_STATE["edge_tts_healthy"] = False
                _TTS_STATE["_last_probe_ts"] = now_f
                if now_f - float(_TTS_STATE.get("_last_fail_ts") or 0.0) > 0.8:
                    fails = int(_TTS_STATE.get("consecutive_edge_failures") or 0) + 1
                    _TTS_STATE["consecutive_edge_failures"] = fails
                    _TTS_STATE["_last_fail_ts"] = now_f
                    if fails >= 4:
                        _TTS_STATE["edge_disabled_until"] = now_f + 30.0

    try:
        audio, prof = await asyncio.to_thread(_windows_sapi_mp3, text, req.voice, eff_spd, emo_vol)
        if len(audio) >= 512:
            _TTS_STATE.update(
                {
                    "last_backend": f"windows-native:{prof}",
                    "last_error": last_error or None,
                    "last_ms": int((time.time() - started) * 1000),
                }
            )
            return Response(
                content=audio,
                media_type="audio/mpeg",
                headers={"X-TTS-Backend": f"windows-native:{prof}"},
            )
    except Exception as sapi_exc:  # noqa: BLE001
        last_error = f"{last_error} | {sapi_exc}"

    _TTS_STATE["last_error"] = last_error[:200]
    raise HTTPException(status_code=502, detail=f"语音合成失败：{last_error}")


# ------------------------------------------------------------------ 文本（全题材感知本地骨架 + 首尾锚定采样）


class ChatMessage(BaseModel):
    role: str
    content: Any = ""


class ChatRequest(BaseModel):
    model: str | None = "free-writer"
    messages: list[ChatMessage] = []
    temperature: float | None = 0.8
    max_tokens: int | None = 2048
    stream: bool | None = False


def _plain(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(
            part.get("text", "") for part in content if isinstance(part, dict) and part.get("type") == "text"
        )
    return str(content or "")


GENRE_PACKS: dict[str, dict[str, Any]] = {
    "angst_revenge": {
        "names": [("苏晚", "傅斯年", "沈知夏"), ("温阮", "顾景深", "林薇")],
        "appearances": (
            "二十五岁东亚清冷决绝女性，利落黑高定风衣，眼神从隐忍转为锋利气场全开",
            "三十岁东亚矜贵冷峻男性，深黑三件套西装，后期眼眶泛红失控追悔",
            "二十四岁东亚精致伪善女配，白色皮草礼服配闪耀耳坠，神情慌乱心虚",
            "五十岁东亚威严首富长辈，深灰定制唐装，护短霸气",
        ),
        "locations": ["医院走廊", "半山婚房客厅", "民政局台阶", "机场VIP通道", "慈善拍卖晚宴", "集团董事会", "画廊聚光灯下", "暴雨别墅门前", "发布会现场", "顶层露台"],
        "beats": [
            ("心死决裂", "{loc}", "{p}看着偏袒旁人的{r}，平静摘下婚戒放在冰冷桌面", "{p}：签字吧，这三年替身太太的戏我演够了！"),
            ("冷血逼迫", "{loc}", "{r}笃定{p}离了自己寸步难行，居高临下推过协议", "{r}：走出这道门，三天之内你就会哭着回来求我。"),
            ("悄然转身", "{loc}", "{p}当场签下名字转身走入雨幕，手机彻底注销清零", "{p}（内心OS）：从今往后，山高水长再不相欠！"),
            ("华丽归来", "{loc}", "三年后国际拍卖晚宴聚光灯亮起，{p}以神秘首席设计师身份惊艳登场", "{w}：怎么可能？！压轴大师竟然是当年被赶出家门的前妻？！"),
            ("当众打脸", "{loc}", "{w}企图污蔑抄袭，{p}反手投出原始创作手稿与专利钢印", "{p}：拿着我三年前废稿充门面的人，也配谈原创？"),
            ("前夫破防", "{loc}", "{r}死死攥住{p}手腕眼底猩红，声音颤抖近乎哀求", "{r}：当年是我瞎了眼……晚晚，再给我一次弥补的机会好不好？"),
            ("强势划界", "{loc}", "{p}冷淡抽回手后退半步，保镖上前一步拦住{r}", "{p}：傅总请自重，迟来的深情比草都贱。"),
            ("身份揭晓", "{loc}", "首富家族车队齐至，当众宣布{p}唯一继承人身份震撼全场", "{w}：她竟然是顶级豪门找回来的亲生千金？！"),
            ("彻底清算", "{loc}", "{p}将当年陷害录音移交法务，伪善对手当场瘫软", "{p}：欠我的每一笔债，今天连本带利一并清算！"),
            ("留钩收尾", "{loc}", "庆功宴后台{p}接通越洋视频，屏幕里酷似{r}的萌宝奶声开口", "{p}：乖宝别闹……千万别让外人看见你的脸！"),
        ],
    },
    "suspense": {
        "names": [("林默", "陈队", "苏禾"), ("陆沉", "周法医", "林胖子")],
        "appearances": (
            "二十七岁东亚冷峻青年男性，深黑立领冲锋风衣，眼神敏锐冷静洞察细节",
            "三十八岁东亚硬朗刑侦队长，深灰夹克配对讲耳麦，神情威严果断",
            "二十四岁东亚知情线索人，深蓝连帽外套，神色紧张攥着旧物",
            "四十五岁东亚神秘幕后嫌疑人，金丝眼镜配黑雨伞，城府极深",
        ),
        "locations": ["雨夜旧公寓走廊", "封锁案发现场", "刑侦支队审讯室", "地下监控机房", "废弃钟楼档案库", "暴雨天台边缘", "证物检验室", "午夜末班地铁", "迷雾江边码头", "暗门密室"],
        "beats": [
            ("致命来电", "{loc}", "走廊声控灯逐盏熄灭，{p}手机骤然亮起失踪三年的熟悉尾号", "{p}：这串号码三年前就注销了，门外到底是谁？！"),
            ("诡异线索", "{loc}", "{p}在门缝下捡起染血怀表，表盖内侧刻着倒计时暗码", "{p}（内心OS）：指针停在零点十五分，凶手正在暗处盯着我！"),
            ("封锁对峙", "{loc}", "{r}带队拉起警戒线封锁出口，目光如炬审视在场的{p}", "{r}：案发前最后收到死者定位的人是你，跟我们走一趟！"),
            ("盲点破局", "{loc}", "{p}指着现场监控帧率跳变残影，当场推翻伪造的不在场证明", "{p}：看镜子里的反光！这段录像被人抽掉了关键十二秒！"),
            ("内鬼浮现", "{loc}", "档案馆电源突然被切断，黑影从通风井闪身扑向核心卷宗", "{w}：小心身后！警局内部有人在同步监听我们的频道！"),
            ("绝地反制", "{loc}", "{p}提前调包假卷宗引蛇出洞，紫外灯照出嫌疑人袖口荧光粉末", "{p}：碰过原始证物袋的人，袖口都会留下隐形追踪剂！"),
            ("审讯交锋", "{loc}", "强光灯下{p}将还原录音拍在审讯桌，嫌疑人心理防线骤然崩塌", "{r}：铁证如山，说出你背后的保护伞到底是谁！"),
            ("惊天反转", "{loc}", "破译加密U盘最后一层密码，名单首位竟指向十年前悬案主办人", "{w}：怎么会……当年签结案报告的人就是幕后操盘手？！"),
            ("雷霆收网", "{loc}", "警笛划破暴雨夜空，{p}与{r}联手在码头截停逃亡快艇", "{p}：跑了十年，今天就是你伏法的终点！"),
            ("留钩收尾", "{loc}", "归档证物箱底层忽然响起震动，另一部一模一样的旧手机亮起新消息", "{p}：等等……第零号规则刚刚更新，真正的游戏还没结束？！"),
        ],
    },
    "wargod": {
        "names": [("萧战", "秦苍", "苏倾城"), ("林凡", "赵天豪", "唐老")],
        "appearances": (
            "二十八岁东亚铁血硬朗青年男性，挺拔修身玄黑风衣，剑眉星目气场凛冽",
            "三十五岁东亚跋扈世家家主，暗金丝绒西装，神情狂妄阴鸷",
            "二十五岁东亚明艳高贵女性，墨绿丝绸礼服，眼神震惊崇敬",
            "六十岁东亚泰斗名宿，藏青中山装手持紫檀手杖，满脸敬畏",
        ),
        "locations": ["盛世拍卖行大厅", "江城机场外", "云顶庄园正门", "古玩街鉴宝台", "豪门寿宴主厅", "武道演武场", "顶层至尊包厢", "集团广场前", "暗阁藏宝室", "跨江大桥"],
        "beats": [
            ("王者归来", "{loc}", "{p}推开封尘三年的大门缓步踏入，脚下青砖寸寸龟裂全场骤静", "{p}：五年期满，当年欠我林家的血债该还了！"),
            ("狗眼看人", "{loc}", "{r}带着保镖嚣张拦路嘲讽，随手甩出一张支票企图羞辱", "{r}：不知天高地厚的小子，睁大眼看看这里是谁的地盘！"),
            ("一眼看穿", "{loc}", "{p}指尖轻叩压轴古器底座，震落外层伪造包浆露出真容", "{p}：拿民国高仿赝品充镇店之宝，你们秦家就这点眼力？"),
            ("泰斗折服", "{loc}", "{w}匆忙赶到看清器物底部暗印，当众向{p}躬身行大礼", "{w}：神乎其技！这枚龙纹令牌竟真是传说中的北境主帅印！"),
            ("雷霆震慑", "{loc}", "{r}恼羞成怒挥手命打手一拥而上，{p}负手一步震退众人", "{p}：凭这群土鸡瓦狗，也配拦我的路？"),
            ("底牌亮出", "{loc}", "门外百辆黑色礼宾车整齐停靠，全城权贵齐声恭迎{p}掌印", "{w}：快跪下！站在你们面前的是镇守国门的最高统帅！"),
            ("反派崩溃", "{loc}", "{r}双腿一软面如死灰跌跪在地，冷汗湿透后背", "{r}：怎么可能……你明明只是一个无名学徒！"),
            ("霸气清算", "{loc}", "{p}收回家族祖宅地契，冷眼俯视悔青肠子的众人", "{p}：今日起江城重新洗牌，有异议者尽管上前一步！"),
            ("尘埃落定", "{loc}", "{p}携故人登临云顶高台俯瞰万家灯火，万众瞩目", "{w}：隐忍五年一朝亮剑，这江城的天彻底变了！"),
            ("留钩收尾", "{loc}", "京都加急密函破空送达，封印十年的禁地名单浮出水面", "{p}：京都那群老家伙终于坐不住了吗……备车，进京！"),
        ],
    },
    "romance": {
        "names": [("苏晚", "傅斯年", "林小雨"), ("温阮", "顾景深", "许南")],
        "appearances": (
            "二十五岁东亚温婉干练女性，米白小香风外套配黑长微卷发，眼神清澈坚定",
            "三十岁东亚冷峻矜贵男性，剪裁合体的深黑高定西装大衣，鼻梁高挺气场护短",
            "二十三岁东亚灵动闺蜜女性，浅杏针织开衫，神情惊喜助攻",
            "五十二岁东亚豪门长辈，深紫真丝旗袍配珍珠耳饰，气度威严",
        ),
        "locations": ["民政局屋檐下", "豪门家宴厅", "半山别墅客厅", "总裁办休息间", "书房落地窗前", "慈善晚宴露台", "旋转楼梯口", "雨夜车内", "画廊展厅", "花园长廊"],
        "beats": [
            ("开场钩子", "{loc}", "大雨倾盆中{p}攥着刚领的红本，{r}撑黑伞将外衣披在她肩上", "{p}：说好了，只做一年契约夫妻，到期两清！"),
            ("霸气护短", "{loc}", "势利亲戚在家宴上故意打翻茶盏刁难，{r}当众握住{p}的手护在身后", "{r}：我傅家明媒正娶的太太，轮得到谁来立规矩？"),
            ("心动暗涌", "{loc}", "{p}替{r}包扎指节擦伤，两人呼吸交错气氛骤然升温", "{w}：天哪，这眼神拉丝的程度哪里像假结婚！"),
            ("正面撑腰", "{loc}", "前任追到现场企图羞辱挽回，{r}直接亮出集团最高授权书打脸", "{r}：看清楚，她现在拥有我名下全部副卡与否决权。"),
            ("旧物揭秘", "{loc}", "{p}偶然打开{r}上锁的书房抽屉，翻出一本画满自己十年前侧影的旧速写本", "{p}（内心OS）：原来十年前图书馆替我解围的少年，竟然一直都是他？"),
            ("误会拉扯", "{loc}", "家族联姻施压文件曝光，{p}强忍酸涩递出提前签好的解除协议", "{p}：既然有人拿项目逼你，我现在退出还来得及。"),
            ("真情摊牌", "{loc}", "{r}当面将解除协议撕成两半，眼底发红将{p}困在落地窗前", "{r}：什么临时起意？这场婚约，我蓄谋整整十年了！"),
            ("联手反击", "{loc}", "{w}赶来送上幕后挑拨者的录音，{p}与{r}十指紧扣并肩亮相", "{w}：挑拨离间的录音全在U盘里，全场媒体都在等真相！"),
            ("双向奔赴", "{loc}", "聚光灯下{r}单膝为{p}戴上祖传婚戒，全场掌声雷动", "{p}：这一回，换我坚定选你。"),
            ("留钩收尾", "{loc}", "甜蜜相拥之际，{p}手机收到一封匿名老照片，竟牵出两家十年前的约定", "{p}：等等……照片背面怎么写着我们两个人的生辰？"),
        ],
    },
    "comedy": {
        "names": [("林知夏", "周予安", "林小宇"), ("苏念", "陆景行", "陈果")],
        "appearances": (
            "三十六岁保养极佳的冻龄辣妈讲师，知性白衬衫配金丝眼镜，气场飒爽",
            "三十八岁儒雅幽默的青年教授父亲，卡其风衣配温和笑意，护妻狂魔",
            "十九岁阳光叛逆男大学生，连帽卫衣配耳机，表情瞳孔地震",
            "二十二岁古灵精怪同班学姐，马尾帆布包，看热闹不嫌事大",
        ),
        "locations": ["大学阶梯教室", "校园一食堂", "教研室走廊", "图书馆角落", "社团招新广场", "辅导员办公室", "校门口奶茶店", "篮球场看台", "宿舍楼下", "公开课讲台"],
        "beats": [
            ("开场掉马", "{loc}", "公开课新任特聘讲师刚转身，后排{w}手里的冰美式啪嗒掉在地上", "{w}（内心OS）：救命！讲台上点名的特聘教授怎么是我亲妈？！"),
            ("约法三章", "{loc}", "{p}与{r}把{w}堵在走廊角落低声约法三章假装不认识", "{p}：在校期间请叫我林老师，谁敢说漏嘴扣光生活费！"),
            ("食堂社死", "{loc}", "食堂打饭偶遇，{r}肌肉记忆顺手把排骨夹进{w}碗里引来全桌围观", "{r}：咳……我是看这位同学骨骼清奇，鼓励他多补钙！"),
            ("反套路破局", "{loc}", "校园恶霸借故刁难讹诈，{p}推了推眼镜直接调出高清物理轨迹测算打脸", "{p}：碰瓷之前没学过抛物线动量守恒吗？重修！"),
            ("弹幕吃瓜", "{loc}", "围观同学纷纷猜测三人神秘关系，乌龙传闻越传越离谱", "{w}：别瞎猜了！那真是我亲爸亲妈，户口本一页的那种！"),
            ("默契配合", "{loc}", "竞赛答辩遭对手恶意截胡数据，一家三口开启加密家庭暗号绝地反击", "{p}（内心OS）：敢欺负我儿子？今天让你见识一下国家级课题组的实力！"),
            ("高燃护犊", "{loc}", "{r}当众亮出原始实验时间戳与专利证书，全场瞬间反转沸腾", "{r}：不好意思，他引用的那篇顶刊论文，一作正好鄙人。"),
            ("温情和解", "{loc}", "散场后三人在夕阳校道并肩散步，隔阂在笑声中彻底消融", "{w}：其实……跟爸妈当校友，好像还挺酷的。"),
            ("全校轰动", "{loc}", "校庆表彰大会上三人同台领奖，大屏放出童年合照引爆欢呼", "{p}：重新介绍一下，这是我们家最得意的作品。"),
            ("留钩收尾", "{loc}", "刚松一口气，校长笑眯眯宣布下学期由{p}担任{w}寝室的驻楼导师", "{w}：等等——驻楼导师？！我现在申请转专业还来得及吗？！"),
        ],
    },
    "ancient": {
        "names": [("沈知微", "萧执", "青禾"), ("谢云舒", "裴砚之", "春桃"), ("苏清晏", "顾长渊", "陆九")],
        "appearances": (
            "二十岁古装东亚女性，素雅宋制织金襦裙，发髻簪玉步摇，眼神清冷决绝",
            "二十八岁古装东亚男性，玄色暗纹锦袍，束冠佩剑，神情冷峻威压",
            "十八岁古装东亚少女，青色侍女服饰，怀抱檀木账册匣，神色急切",
            "五十岁古装威严长者，深紫暗纹绸袍，束冠蓄须，目光威严深沉",
        ),
        "locations": ["侯府正堂", "雕花回廊", "书房暗阁", "祠堂大殿", "庭院风雪", "茶楼雅间", "城门长街", "偏殿烛火", "藏书阁楼", "曲水亭台"],
        "beats": [
            ("开场钩子", "{loc}", "{p}当众掀开红盖头，亮出藏在袖中的婚书残页", "{p}：这桩替嫁的局，今日该摊开了。"),
            ("矛盾升级", "{loc}", "{r}冷脸起身逼近，满堂宾客屏息凝视", "{r}：踏进这道门，就由不得你反悔。"),
            ("信息揭露", "{loc}", "{p}在旧账册夹层中翻出被抹去的私印", "{p}：原来三年前的真正死因，全写在这里。"),
            ("正面交锋", "{loc}", "{p}与{r}隔案对峙，烛火映出两人紧绷神色", "{r}：凭一页孤证，你也想扳倒我？"),
            ("暗流涌动", "{loc}", "{p}借敬茶之机试探口风，不动声色引蛇出洞", "{p}（内心OS）：他袖口暗纹，竟与当年刺客一模一样。"),
            ("关键转折", "{loc}", "{w}冒雪捧着檀木匣闯入，跪地呈上铁证", "{w}：慢着！当年经手之人留了亲笔供状！"),
            ("反击时刻", "{loc}", "{p}当众展开供状，逐条揭穿{r}的伪装", "{p}：看清楚了，真正鸠占鹊巢的人是谁！"),
            ("余波再起", "{loc}", "堂外忽传铁骑踏雪声，掌印权贵带人围院", "{r}：你以为赢了我，就能走出这座侯府？"),
            ("结果落定", "{loc}", "{r}脸色骤变后退半步，满堂众人哗然倒戈", "{w}：满府上下都被蒙在鼓里整整三年！"),
            ("留钩收尾", "{loc}", "{p}翻到密信末页，竟看见刻着自己生辰的玉牌", "{p}：为何连我的身世，也在局中？"),
        ],
    },
    "scifi": {
        "names": [("林澈", "韩牧野", "苏零"), ("周烬", "陆沉舟", "夏星")],
        "appearances": (
            "二十五岁东亚青年男性，深灰机能战术风衣，短发利落，腕戴全息倒计时手环",
            "三十四岁东亚男性，黑色指挥官制服，金属边框眼镜，神色冷酷克制",
            "二十二岁东亚年轻女性，白色实验外套，手持加密存储核心，神情紧绷",
            "四十五岁东亚男性，深灰防卫总长制服，目光锐利克制",
        ),
        "locations": ["避难所控制室", "隔离气闸门", "地下能源舱", "观测塔落地窗", "废弃街区", "数据核心室", "升降梯井道", "地表警戒线", "低温休眠舱", "信号发射台"],
        "beats": [
            ("开场钩子", "{loc}", "全城倒计时归零警报骤响，{p}腕表亮起唯一直通密令", "{p}：名单上为什么只有我们三个活人？"),
            ("矛盾升级", "{loc}", "{r}下令封锁气闸通道，将{p}堵在隔离门前", "{r}：交出密钥，否则谁也别想离开底层。"),
            ("信息揭露", "{loc}", "{p}接入终端，调出上一轮循环被删改的监控", "{p}：这不是第一次末日，我们已经循环九次了。"),
            ("正面交锋", "{loc}", "{p}与{r}在红光警报下正面对峙，互不退让", "{r}：知道真相只会让你死得更快。"),
            ("危机逼近", "{loc}", "氧气读数急速跌落，{p}强行破译二级防火墙", "{p}（内心OS）：还剩最后六十秒，必须赌一把！"),
            ("关键转折", "{loc}", "{w}撞开侧门冲入，亮出原始实验日志芯片", "{w}：别信他的倒计时，系统时间是伪造的！"),
            ("反击时刻", "{loc}", "{p}将芯片插入主控台，全屏公开{r}的篡改记录", "{p}：真正启动清洗程序的人，就是你！"),
            ("系统异变", "{loc}", "穹顶全息幕布闪烁裂纹，隐藏坐标浮现", "{r}：你们根本不知道打开气闸会放出什么！"),
            ("结果落定", "{loc}", "防卫队员调转立场控制{r}，隔离门缓缓开启", "{w}：外面的大气指数，从来都是正常的！"),
            ("留钩收尾", "{loc}", "{p}推门望向地表天空，倒计时竟重新跳回第十日", "{p}：等等……天上那座一模一样的基地是什么？"),
        ],
    },
    "fantasy": {
        "names": [("顾斩", "沈夜白", "阿璃"), ("牧云", "玄冥司主", "白铃")],
        "appearances": (
            "二十岁东亚少年，黑色立领作战长衣，眼底泛淡金灵纹，手握古刀刀柄",
            "三十岁东亚男性，暗金纹黑袍，长发半束，气场阴鸷压迫",
            "十九岁东亚少女，月白国风短衫配银饰，手持古卷图录，眼神灵动急切",
            "五十岁国风白发刀客，灰布长衫背负剑匣，不怒自威",
        ),
        "locations": ["雨夜天桥", "守夜司暗厅", "古巷结界内", "钟楼顶端", "封印地宫", "霓虹旧街口", "残破神祠", "天台边缘", "断剑祭坛", "迷雾江畔"],
        "beats": [
            ("开场钩子", "{loc}", "城市上空裂开血色阵纹，{p}掌心刀印骤然灼烧发光", "{p}：藏了十年的封印，今晚破了。"),
            ("矛盾升级", "{loc}", "{r}踏空落下封住退路，威压震碎四周路灯", "{r}：把契约交出来，饶你不死。"),
            ("信息揭露", "{loc}", "{p}识破阵眼铭文，竟与失踪师父留下的刀谱同源", "{p}：设下百鬼噬城阵的人，竟出自本门！"),
            ("正面交锋", "{loc}", "{p}拔刀横挡，与{r}灵力碰撞激起气浪", "{r}：凭你刚觉醒的微末灵力，也配拦我？"),
            ("灵力觉醒", "{loc}", "{p}指尖拭过刀锋，沉寂已久的真名印记寸寸亮起", "{p}（内心OS）：这一刀，斩的便是你这伪神！"),
            ("关键转折", "{loc}", "{w}展开万妖古卷投射金光，锁住{r}的命门破绽", "{w}：攻他左肩旧伤，那是他强夺灵核的反噬！"),
            ("反击时刻", "{loc}", "{p}借势一刀斩碎阵眼，{r}的伪装彻底崩裂", "{p}：今日起，这座城由我来守！"),
            ("暗影反扑", "{loc}", "碎裂阵眼中探出一只巨瞳，锁定{p}胸口印记", "{r}：主上已经醒了，你们一个都逃不掉！"),
            ("结果落定", "{loc}", "漫天黑雾消散，{r}重伤败退遁入裂隙", "{w}：结界稳住了，但他只是幕后之人的弃子。"),
            ("留钩收尾", "{loc}", "古卷自动翻开最后一页，浮现出{p}自己的名字与悬赏令", "{p}：第一顺位猎杀目标……竟然是我自己？"),
        ],
    },
    "modern": {
        "names": [("苏晚", "陈修远", "林小雨"), ("沈知夏", "傅斯年", "许南"), ("江野", "顾振声", "温阮")],
        "appearances": (
            "二十七岁东亚女性，黑色长发微卷，剪裁利落的米白西装风衣，眼神冷静坚定",
            "三十四岁东亚男性，深色高定三件套西装，背头短发，神情倨傲强势",
            "二十二岁东亚女性，简约浅蓝衬衫，怀抱牛皮纸证据袋，神情紧张却坚定",
            "五十岁东亚男性，深灰双排扣西装，集团元老沉稳威严",
        ),
        "locations": ["宴会厅中央", "集团顶层走廊", "总裁办公室", "地下车库", "发布会现场", "董事会长桌前", "玻璃幕墙前", "雨夜街头", "档案室门口", "电梯轿厢内"],
        "beats": [
            ("开场钩子", "{loc}", "{p}在聚光灯下摘下工牌摔在桌面，全场瞬间安静", "{p}：这份替罪协议，我一个字都不会签。"),
            ("矛盾升级", "{loc}", "{r}带着法务围住去路，当众向{p}施压发难", "{r}：离了我这里，整个行业没人敢用你。"),
            ("信息揭露", "{loc}", "{p}调出云端备份流水，发现一笔被隐藏的海外转账", "{p}：真正掏空项目账目的人，终于露尾巴了。"),
            ("正面交锋", "{loc}", "{p}与{r}隔着办公桌正面对峙，寸步不让", "{r}：没有原始签字凭据，谁会信你？"),
            ("暗线布局", "{loc}", "{p}按下手机隐藏录音键，冷静设套引{r}自曝", "{p}（内心OS）：再多说一句，你的底牌就全漏光了。"),
            ("关键转折", "{loc}", "{w}推门而入，把加盖公章的原件投上大屏", "{w}：原始合同在我这里，全程都有录音！"),
            ("反击时刻", "{loc}", "{p}逐页展示铁证，当众拆穿{r}的栽赃布局", "{p}：现在，该向董事会解释的人是你。"),
            ("困兽之斗", "{loc}", "{r}伸手去拔投影电源，被安保当场拦下", "{r}：立刻关掉屏幕！谁准你们放进来的！"),
            ("结果落定", "{loc}", "{r}脸色惨白瘫坐椅中，全场风向彻底逆转", "{w}：调查组已经在门外等着带人了。"),
            ("留钩收尾", "{loc}", "{p}收到一条加密彩信，照片里竟是三年前失踪的至亲", "{p}：幕后真正操控这一切的人……还没露面。"),
        ],
    },
}

SCENE_COUNT_MAX = 16
_INSTRUCTION_NOISE = re.compile(
    r"^(【(?:创作要求|结构要求|呈现要求|趋势参考|题材方向|拟定剧名)】|小说素材|故事素材|Original\s*Material|小说标题|剧集标题|题材方向|拟定剧名|创作要求|结构要求|呈现要求|趋势参考|"
    r"语言要求|全程使用简体中文|CRITICAL\s+LANGUAGE\s+RULE|单集完整短剧结构|上一集结尾留钩|原稿已出场核心角色名单|请从原稿中提取|请把下面的小说素材|"
    r"题材|类型|视觉风格|风格|单集总时长|时长|集数|章节总数|硬性要求|只输出|输出|要求|当前改编进度|前情提要|"
    r"请围绕.{0,30}创作|仅提取题材与叙事趋势|P\.?S\.?[：:]|作者有话|求月票|求首订)",
    re.I,
)


def _detect_genre_pack(genre: str, title: str, text: str) -> dict[str, Any]:
    merged = f"{genre} {title} {text[:320]}"
    if re.search(r"古装|古风|宫斗|后宫|清宫|古偶|仙侠|武侠|种田|宅斗|权谋|替嫁|边关|女相|宫廷|王爷|侯府|世子|嫡女|太后|皇后|贵妃|皇上|朕|本宫", merged):
        return GENRE_PACKS["ancient"]
    if re.search(r"虐恋|火葬场|追妻|带球跑|假死|流产|离婚|前夫|白月光|替身|真假千金|假千金|重生复仇|虐渣", merged):
        return GENRE_PACKS["angst_revenge"]
    if re.search(r"悬疑|推理|刑侦|扫黑|卧底|失踪|心理|凶案|无限流|规则怪谈|惊悚|来电", merged):
        return GENRE_PACKS["suspense"]
    if re.search(r"战神|兵王|鉴宝|神医|都市异能|男频逆袭|龙王", merged):
        return GENRE_PACKS["wargod"]
    if re.search(r"喜剧|家庭|校园错位|穿书|反套路|沙雕", merged):
        return GENRE_PACKS["comedy"]
    if re.search(r"先婚后爱|甜宠|纯爱|契约|隐婚|双向奔赴|年代情感", merged):
        return GENRE_PACKS["romance"]
    if re.search(r"科幻|末日|倒计时|星际|未来|废土|机甲", merged):
        return GENRE_PACKS["scifi"]
    if re.search(r"玄幻|奇幻|修仙|灵气|斩神|万妖|异兽|漫剧", merged):
        return GENRE_PACKS["fantasy"]
    return GENRE_PACKS["modern"]


def _extract_material_block(user_text: str) -> str:
    body = html.unescape(user_text or "").replace("\u3000", " ")
    # 精确匹配行首「小说素材：」标签（取最后一次出现，防止误匹配首句“请把下面的小说素材改编成…”导致整段系统指令泄露！）
    mat_Anchors = list(re.finditer(r"(?:^|\n)\s*(?:小说素材|故事素材|Original\s*Material)\s*[：:]\s*\n?", body, flags=re.I))
    if mat_Anchors:
        body = body[mat_Anchors[-1].end() :]
    for tail in ("\n创作要求", "\n硬性要求", "\n只输出如下结构", "\n只输出合法"):
        end = body.find(tail)
        if end > 0:
            body = body[:end]
    cleaned_lines = [
        ln for ln in body.splitlines()
        if not _INSTRUCTION_NOISE.search(ln.strip())
    ]
    return "\n".join(cleaned_lines).strip()


def _extract_clean_material_sentences(user_text: str) -> list[str]:
    body = _extract_material_block(user_text)
    clean: list[str] = []
    in_flashback = False
    for raw_line in body.splitlines():
        line = re.sub(r"^(?:#{1,6}\s+)?[\[【]?第\s*\d+\s*章[^\]】\n]*[\]】]?\s*", "", raw_line).strip()
        if not line or re.match(r"^[=\-*_~—]{3,}", line) or _INSTRUCTION_NOISE.search(line):
            continue
        if re.match(r"^[\[【]?\s*(?:回忆结束|闪回结束|回到现实|现实)\s*[\]】]?$", line):
            in_flashback = False
            continue
        if re.match(r"^[\[【]\s*(?:回忆|闪回|前世|三年前|五年前|十年前)[^\]】]{0,16}[\]】]$", line):
            in_flashback = True
            continue
        if any(kw in line for kw in ("不得复写任何已有作品", "不得复制原作", "前3秒强钩子", "台词口语化", "全程使用简体中文", "严禁将“旁白")):
            continue
        fb_pfx = "【闪回】" if in_flashback else ""
        for sent in re.split(r"(?<=[。！？!?])|(?<=\.)\s+", line):
            s = re.sub(r"(小说标题|题材|视觉风格|单集总时长|章节总数|语言要求)\s*[：:].*$", "", sent).strip(" ，、；;")
            if len(s) >= 6 and not _INSTRUCTION_NOISE.search(s):
                clean.append(f"{fb_pfx}{s}" if (fb_pfx and not s.startswith("【闪回】")) else s)
    return clean


_APPO_PREFIX_FG_RE = re.compile(
    r"^(?:继母|生母|嫡母|养母|生父|养父|嫡妹|庶妹|继妹|表妹|堂妹|嫡姐|庶姐|表姐|闺蜜|侍女|贴身侍女|丫鬟|小厮|管家|前夫|前男友|未婚夫|未婚妻|白月光|新娘|新郎|首富|财阀|总裁|副总|特助|女助理|院长|太医|镇北王|摄政王|靖王|王爷|世子|侯爷|监军|宗门长老|长老|掌门|首席珠宝设计师|首席设计师|夫人|老夫人|少年|少女|神医|战神|宗主|少主|真千金|假千金|大小姐|二小姐)"
)
_NON_NAME_VERB_FG_RE = re.compile(
    r"(?:假意|上前|退后|垂下|抬起|唇角|嘴角|指尖|修长|神色|目光|眼神|脸色|面色|眉头|瞳孔|转身|缓步|疾步|猛地|重重|轻轻|冷冷|淡淡|微微|忽然|突然|连忙|拭泪|拍在|扣住|攥住|把玩|迎上|滑落|开口|劝道|嘲讽|冷笑|救我|万丈|红唇|身旁|声音|车灯|大门|风雪|雷云|全场|走廊)"
)


def _clean_fg_cand_name(raw_nm: str) -> str:
    cand = raw_nm.strip()
    cand = re.sub(r"(?:[低沉厉冷颤哑轻柔怒笑哭喝问叹斥骂喊说]声)?(?:劝道|怒道|说道|冷道|笑道|喝道|问道|叹道|斥道|骂道|哭道|喊道|开口|[道说问喊叫斥骂])$", "", cand)
    cand = re.sub(r"(?:冷笑一声|冷笑|沉声|低声|颤声)$", "", cand)
    stripped_appo = _APPO_PREFIX_FG_RE.sub("", cand).strip()
    if len(stripped_appo) >= 2:
        cand = stripped_appo
    if not cand or len(cand) < 2 or len(cand) > 14 or _INSTRUCTION_NOISE.search(cand):
        return ""
    if re.match(r"^[\u4e00-\u9fa5]+$", cand):
        if cand[0] in set("我你他她它咱在从向往把被将让给对朝连和与及这那每某众群各救"):
            return ""
        if cand[-1] in set("上下里内外前后旁边中底间处声着了过吗呢吧啊的得地步泪眼手我"):
            return ""
        if _NON_NAME_VERB_FG_RE.search(cand):
            return ""
    if cand in _BAD_ROLE_WORDS or cand.lower() in {"the", "she", "her", "his", "him", "and", "but", "with", "from", "into", "when", "then"}:
        return ""
    return cand


def _extract_real_names_from_material(material_text: str) -> list[str]:
    names: list[str] = []
    clan_pat = re.compile(
        r"(?:^|[，。！？；、“”\s])(?:继母|生母|嫡母|庶母|养母|主母|嫡妹|庶妹|贴身侍女|丫鬟|镇北王|摄政王|世子|王爷|侯爷|家主|宗门)?([\u4e00-\u9fa5](?:父|母|氏|老|爷|少|总|队)|[\u4e00-\u9fa5]{1,2}(?:老夫人|太妃|太后|王爷|侯爷|世子|将军|夫人|长老))"
    )
    for mc in clan_pat.finditer(material_text):
        cn = _clean_fg_cand_name(mc.group(1))
        if cn and cn not in names:
            names.append(cn)
    pat = re.compile(
        r"(?:(?:^|[\n。！？!?；])[\s\u3000]*([\u4e00-\u9fa5]{2,4}|[\u3040-\u30ff]{2,8}|[\uac00-\ud7af]{2,5}|[\u0e00-\u0e7f]{2,14}|[A-Z][a-zA-Z]{1,12})\s*(?:[（(][^）)\n]{1,20}[）)])?\s*[：:])"
        r"|(?:(?:^|[，。！？；\s“”「」])(?:轮椅上的|盖头滑落，|失踪五年的首席珠宝设计师|首席珠宝设计师|首席设计师|宗门长老|少年|少女|镇北王|摄政王|监军|首富|未婚夫|白月光|继母|嫡母|嫡妹|庶妹|侍女|世子|王爷|侯爷|总裁|前夫)?([\u4e00-\u9fa5]{2,3})(?=将|把|一身|身披|满身|挽着|撑着|踏着|手捧|居高临下|数着|递来|利落|浑身|垂下|上前|神色|缓步|快步|推门|推开|重重|冷笑|沉声|转身|猛地|猛然|缓缓|低声|怒道|说道|劝道|开口|抬头|仰头|掀开|握住|攥着|擦去|盯着|看着|扫过|抽出|撕碎|递过|接过|挡在|扶起|挑眉|蹙眉|冷声|厉声|淡淡|叹了口气|负手|立于))"
        r"|(?:(?:^|[\n.,!?;:\"\s])([A-Z][a-z]{2,12})(?=\s+(?:slammed|stepped|looked|whispered|snapped|pushed|signed|stood|turned|smiled|frowned|said|asked|glared|threw|held|grabbed)\b))"
    )
    for m in pat.finditer(material_text):
        cand = _clean_fg_cand_name(m.group(1) or m.group(2) or m.group(3) or "")
        if cand and cand not in names:
            names.append(cand)
        if len(names) >= 8:
            break
    return names


def _extract_novel_dialogues(material_text: str, first_person_name: str = "", known_names: list[str] | None = None) -> list[str]:
    found: list[str] = []
    k_names = [n for n in (known_names or []) if n]
    for raw_ln in material_text.splitlines():
        ln = raw_ln.strip()
        if not ln or re.match(r"^(?:P\.?S\.?|注|备注|作者)[：:]", ln, re.I):
            continue
        sys_box = re.match(r"^【\s*(系统(?:提示|警告|播报)?|AI主脑)\s*[：:]\s*(.+?)】$", ln)
        if sys_box:
            item = f"系统提示：{sys_box.group(2).strip()[:320]}"
            if item not in found:
                found.append(item)
            continue
        m_col = re.match(
            r"^(我|[\u4e00-\u9fa5\u3040-\u30ff\uac00-\ud7af\u0e00-\u0e7fA-Za-z]{2,14})(\s*[（(][^）)\n]{1,20}[）)])?\s*[：:]\s*(.+)$",
            ln,
        )
        if m_col:
            spk = m_col.group(1).strip()
            tag = (m_col.group(2) or "").strip()
            content = m_col.group(3).strip()[:320]
            if re.search(r"心里想|暗想|心道|心想|默念", spk) and not tag:
                tag = "（内心OS）"
            spk = re.sub(
                r"(?:低声|压低声音|颤声|冷声|沉声|厉声|柔声|轻声|咬牙|冷笑一声|冷笑|苦笑|怒吼|哽咽|缓缓|猛地)*(?:怒道|说道|冷道|笑道|喝道|问道|叹道|斥道|骂道|哭道|喊道|开口|低语|心里想|暗想|心道|心想|默念|[道说问喊叫斥骂笑叹])$",
                "",
                spk,
            ).strip()
            if content.startswith(("“", "\"", "「")) and len(content) >= 2 and content[-1] in {"”", "\"", "」"}:
                content = content[1:-1].strip()
            if spk == "我" and first_person_name:
                spk = first_person_name
            if spk in {"旁白", "画外音", "解说", "解说员", "讲述人", "说书人", "新闻播报", "新闻主播", "系统", "系统提示", "系统警告", "系统播报", "AI主脑", "Narrator", "System"}:
                hdr = "系统提示" if ("系统" in spk or "AI" in spk or spk == "System") else "旁白"
                item = f"{hdr}：{content}"
            elif _clean_fg_cand_name(spk) and len(content) >= 2:
                os_mark = "（内心OS）" if re.search(r"OS|内心|心声|独白|aside|thought", tag, re.I) else ""
                item = f"{_clean_fg_cand_name(spk)}{os_mark}：{content}"
            else:
                continue
            if item not in found:
                found.append(item)
            continue

        for m_q in re.finditer(r"[“「‘『\"]([^”」’』\"\n]{2,120})[”」’』\"]", ln):
            quote = m_q.group(1).strip()
            if len(quote) < 4 and not re.search(r"[。！？!?…]", quote):
                continue
            pre_ctx = ln[: m_q.start()]
            post_ctx = ln[m_q.end() : m_q.end() + 42]
            spk = ""
            # 1) 优先在引语前分句中按最近出场已知角色匹配主语
            last_sent_pre = re.split(r"[。！？!?；\n]", pre_ctx)[-1]
            best_pos = -1
            for kn in k_names:
                idx_k = last_sent_pre.rfind(kn)
                if idx_k > best_pos:
                    # 排除“迎上萧执的目光”这类宾语定语位置
                    after_kn = last_sent_pre[idx_k + len(kn) : idx_k + len(kn) + 4]
                    if not after_kn.startswith(("的目光", "的视线", "的手", "身前", "面前")):
                        best_pos = idx_k
                        spk = kn
            # 2) 引语后置主语（如：“把婚书签了。”沈父将一纸烫金婚书重重拍在…）
            if not spk and post_ctx:
                first_post = re.split(r"[。！？!?；\n]", post_ctx)[0]
                for kn in k_names:
                    idx_p = first_post.find(kn)
                    if 0 <= idx_p <= 10:
                        spk = kn
                        break
                if not spk:
                    m_post_nm = re.match(r"^\s*([\u4e00-\u9fa5]{2,3})(?:将|把|重重|猛地|冷笑|沉声|低声|缓缓|道|说|问|喝|斥)", first_post)
                    if m_post_nm:
                        spk = _clean_fg_cand_name(m_post_nm.group(1))
            if spk == "我" and first_person_name:
                spk = first_person_name
            item = f"{spk}：{quote}" if spk else quote
            if item not in found:
                found.append(item)
    return found


def _pick_int(text: str, key: str, default: int) -> int:
    match = re.search(key + r"[：:]\s*(\d+)", text)
    return int(match.group(1)) if match else default


def _local_story_json(user_text: str) -> str:
    duration = max(15, min(600, _pick_int(user_text, r"单集总时长", 60)))
    ep_match = re.search(r"第\s*(\d+)\s*集", user_text)
    ep_num = int(ep_match.group(1)) if ep_match else 1
    match = re.search(r"scenes 数组长度严格等于\s*(\d+)", user_text)
    scene_count = int(match.group(1)) if match else max(3, min(SCENE_COUNT_MAX, round(duration / 8)))
    scene_count = max(1, min(SCENE_COUNT_MAX, scene_count))

    title_match = re.search(r"小说标题[：:]\s*(.+)", user_text)
    title = (title_match.group(1).strip() if title_match else "无名剧本")[:24] or "无名剧本"
    genre_match = re.search(r"题材[：:]\s*(.+)", user_text)
    genre = (genre_match.group(1).strip() if genre_match else "都市悬疑")[:20]

    pack = _detect_genre_pack(genre, title, user_text)
    mat_block = _extract_material_block(user_text)
    sentences = _extract_clean_material_sentences(user_text)
    extracted_names = _extract_real_names_from_material(mat_block)

    default_trio = list(pack["names"][sum(ord(c) for c in title) % len(pack["names"])])
    has_first_person = len(re.findall(r"(?:^|[，。！？\n])\s*我(?:[^们]|$)", mat_block)) >= 2
    fp_name = ""
    if has_first_person:
        m_self = re.search(r"我(?:的名字)?(?:叫|是|名叫|本名)([\u4e00-\u9fa5]{2,3})(?=[，。！？、\s]|$)", mat_block)
        if m_self and m_self.group(1).strip() not in _BAD_ROLE_WORDS:
            fp_name = m_self.group(1).strip()
        else:
            fp_name = default_trio[0]
    final_names: list[str] = []
    if fp_name:
        final_names.append(fp_name)
    for en in extracted_names:
        if en not in final_names:
            final_names.append(en)
    if not final_names:
        for dn in default_trio[:3]:
            if dn not in final_names:
                final_names.append(dn)

    orig_dialogues = _extract_novel_dialogues(mat_block, first_person_name=fp_name or final_names[0], known_names=final_names)

    base, rest = divmod(duration, scene_count)
    durations = [base + (1 if i < rest else 0) for i in range(scene_count)]

    protagonist = final_names[0]
    rival = final_names[1] if len(final_names) > 1 else protagonist
    witness = final_names[2] if len(final_names) > 2 else rival
    fem_cands = [nm for nm in final_names if re.search(r"[晚薇瑶柔嫣汐雪宁雨姝妍婉清荷棠璃音月桃禾微妤娇娆茵岚沁凝露霜蕊满果阮念南欢枝缈兰花姐妹妃娘氏母]$", nm)]
    male_cands = [nm for nm in final_names if nm not in fem_cands and re.search(r"[凛渊霆川辰轩峰雄刚震坤骁澈珩墨寒烈斯年修远景深琛泽枭默毅凯鹏宇浩博耀昂铮牧野执斩叙白行朗谦恒建军强伟杰涛磊超勇斌辉队哥叔伯爷父]$", nm)]
    apps = pack["appearances"]
    locations = pack["locations"]
    beats = pack["beats"]

    def _pick_unprefixed_fg_speaker(q_body: str, act_s: str, s_i: int) -> str:
        addr = {nm for nm in final_names if q_body.startswith(nm) or (len(nm) >= 2 and q_body[:6].startswith(nm[-2:]))}
        pool = [nm for nm in final_names if nm not in addr] or list(final_names)
        if re.search(r"弃女|妾身|本宫|臣妾|奴婢|老身|本小姐|老娘|姐姐我|妹妹我", q_body):
            f_hit = [nm for nm in pool if nm in fem_cands]
            if f_hit:
                return f_hit[0]
        if re.search(r"本王|本世子|本侯|老夫|本座|朕|老子|小爷|在下", q_body):
            m_hit = [nm for nm in pool if nm in male_cands]
            if m_hit:
                return m_hit[0]
        for nm in pool:
            if nm in act_s:
                return nm
        return pool[s_i % min(2, len(pool))]

    is_en_story = bool(re.search(r"[A-Za-z]{4,}", mat_block) and len(re.findall(r"[\u4e00-\u9fff]", mat_block)) <= 4)
    en_locations = ["Executive Suite", "Glass Corridor", "Rainy Entrance", "Penthouse Hall", "Boardroom"]

    def _clip_fg_act(txt: str) -> str:
        s_t = txt.strip(" ，。！？：:,.")
        if re.search(r"[A-Za-z]{4,}", s_t) and not re.search(r"[\u4e00-\u9fff]", s_t):
            if len(s_t) <= 108:
                return s_t
            c_t = s_t[:108]
            sp_i = c_t.rfind(" ")
            return (c_t[:sp_i] if sp_i >= 40 else c_t).rstrip(" ,;:-")
        return s_t[:54]

    scenes = []
    for idx in range(scene_count):
        # 首尾锚定分位映射：无论 6 场还是 8 场，末场 100% 落在 beats[-1]（留钩收尾）与原稿章末高潮！
        beat_idx = round(idx * (len(beats) - 1) / max(1, scene_count - 1))
        beat, loc_tpl, action_tpl, line_tpl = beats[beat_idx]
        loc = en_locations[idx % len(en_locations)] if is_en_story else loc_tpl.format(loc=locations[(beat_idx + ep_num - 1) % len(locations)])
        action = action_tpl.format(p=protagonist, r=rival, w=witness)
        if sentences:
            s_idx = round(idx * (len(sentences) - 1) / max(1, scene_count - 1)) if len(sentences) > scene_count else min(idx, len(sentences) - 1)
            raw_sent = sentences[s_idx]
            fb_lead = "【闪回】" if raw_sent.startswith("【闪回】") else ""
            body_sent = raw_sent[4:] if fb_lead else raw_sent
            snippet = re.sub(r"[“「‘『\"][^”」’』\"]*[”」’』\"]", "", body_sent).strip(" ，。！？：:")
            snippet = re.sub(r"^(?:[\u4e00-\u9fa5]{1,4}|[A-Z][a-zA-Z]{1,14})(?:\s*[（(][^）)]*[）)])?\s*[：:]\s*", "", snippet)
            snippet = _clip_fg_act(snippet)
            if has_first_person and fp_name:
                snippet = re.sub(r"(?:^|(?<=[，\s]))我(?=[^们])", fp_name, snippet)
            if len(snippet) >= 6:
                action = f"{fb_lead}{snippet}"
        dialogue = line_tpl.format(p=protagonist, r=rival, w=witness)
        if orig_dialogues:
            if len(orig_dialogues) >= scene_count:
                d_idx = min(len(orig_dialogues) - 1, round(idx * (len(orig_dialogues) - 1) / max(1, scene_count - 1)))
                d = orig_dialogues[d_idx]
                dialogue = d if ("：" in d or ":" in d) else f"{_pick_unprefixed_fg_speaker(d, action, idx)}：{d}"
            elif idx < len(orig_dialogues):
                d = orig_dialogues[idx]
                dialogue = d if ("：" in d or ":" in d) else f"{_pick_unprefixed_fg_speaker(d, action, idx)}：{d}"
            else:
                # 原稿对白少于场次数时，忠实转为原稿环境旁白或无声反应镜，绝不硬塞无关悬疑/离婚模板台词！
                is_en_mat = is_en_story or bool(re.search(r"[A-Za-z]{4,}", action) and not re.search(r"[\u4e00-\u9fff]", action))
                clean_act_narr = re.sub(r"^【闪回】", "", action).strip()
                dialogue = (f"Narrator: {clean_act_narr}" if is_en_mat else f"旁白：{clean_act_narr}") if len(clean_act_narr) >= 8 else ""
        elif len(sentences) >= 2:
            is_en_mat = is_en_story or bool(re.search(r"[A-Za-z]{4,}", action) and not re.search(r"[\u4e00-\u9fff]", action))
            clean_act_narr = re.sub(r"^【闪回】", "", action).strip()
            dialogue = (f"Narrator: {clean_act_narr}" if is_en_mat else f"旁白：{clean_act_narr}") if len(clean_act_narr) >= 8 else ""
        scenes.append(
            {
                "beat": f"Beat {idx + 1}" if is_en_story else beat,
                "location": loc,
                "duration": durations[idx],
                "action": action,
                "dialogue": dialogue,
            }
        )

    roles = ["Lead", "Rival", "Key Supporting", "Supporting", "Elder", "Witness"] if is_en_story else ["主角", "核心对手", "关键人物", "重要配角", "权威长辈", "知情配角"]
    char_objs = [
        {
            "name": nm,
            "role": roles[i] if i < len(roles) else ("Supporting" if is_en_story else "配角"),
            "appearance": "" if is_en_story else apps[i % len(apps)],
        }
        for i, nm in enumerate(final_names[:6])
    ]

    raw_cliff = (scenes[-1]["dialogue"] or scenes[-1]["action"]) if scenes else (f"{protagonist} uncovers a hidden truth." if is_en_story else f"{protagonist}发现幕后另有隐情。")
    clean_cliff = re.sub(r"^(?:[\u4e00-\u9fa5A-Za-z]{1,12})(?:\s*[（(][^）)]+[）)])?\s*[：:]\s*", "", raw_cliff.splitlines()[-1]).strip()

    story = {
        "title": title,
        "logline": (
            f"{protagonist} confronts {rival} in a high-stakes {genre} showdown with a dramatic twist."
            if is_en_story
            else f"围绕《{title}》展开：{protagonist}与{rival}在{genre}旋涡中正面碰撞，联手{witness}迎来高能反转。"
        ),
        "mainConflict": (
            f"{protagonist} faces off against {rival} at a decisive turning point."
            if is_en_story
            else f"{protagonist}在关键抉择中直面{rival}的局势博弈，步步破局。"
        ),
        "hook": _clip_fg_act(scenes[0]["action"]) if scenes else f"{protagonist}开场遭遇致命变局。",
        "endingCliffhanger": _clip_fg_act(clean_cliff) or (f"{protagonist} uncovers a hidden truth." if is_en_story else f"{protagonist}发现幕后另有隐情。"),
        "characters": char_objs,
        "scenes": scenes,
    }
    return json.dumps(story, ensure_ascii=False)


# ------------------------------------------------------------------ AI Horde 真模型

HORDE_API = "https://aihorde.net/api/v2"
HORDE_ANON_KEY = "0000000000"
HORDE_CLIENT = "h5director:2.5:local"
HORDE_MAX_LENGTH = 512
HORDE_PREFER = (
    "qwen3-14b",
    "qwen3.5-9b",
    "qwen3.6-35b",
    "qwen",
    "gemma-4-31b",
    "cydonia",
    "rocinante",
    "nemomix",
    "magnum",
    "skyfall",
    "hermes",
)
_HORDE_LOCK = threading.Lock()
_HORDE_STATE: dict[str, Any] = {
    "last_ok": None,
    "last_error": None,
    "last_model": None,
    "last_ms": None,
    "last_batches": [],
    "last_beats": None,
    "last_need": None,
}


def _is_good_text_model(name: str) -> bool:
    low = name.strip().lower()
    if not low:
        return False
    if any(bad in low for bad in ("thinking", "debug", "tiny", "mini", "nano", "vision", "embed", "reward")):
        return False
    if re.search(r"(?:^|[-_/ ])\d+(?:\.\d+)?m(?:$|[-_/ .])", low):
        return False
    if re.search(r"(?:^|[-_/ ])e[1-6]b(?:$|[-_/ .])", low):
        return False
    cleaned = re.sub(r"-a\d+(?:\.\d+)?b\b", "", low)
    sizes = [float(x) for x in re.findall(r"(?:^|[-_/ ])(\d+(?:\.\d+)?)b(?:$|[-_/ .a-z])", cleaned)]
    if sizes and max(sizes) < 7.0:
        return False
    return True


def _horde_req(path: str, body: dict[str, Any] | None = None, timeout: int = 25) -> tuple[int, Any]:
    headers = {
        "User-Agent": UA,
        "Content-Type": "application/json",
        "Accept": "application/json",
        "apikey": HORDE_ANON_KEY,
        "Client-Agent": HORDE_CLIENT,
    }
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(HORDE_API + path, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", "replace")
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, {"message": raw[:300]}


def _horde_models(limit: int = 6) -> list[str]:
    code, data = _horde_req("/status/models?type=text", timeout=12)
    if code != 200 or not isinstance(data, list):
        return []
    picked: list[tuple[int, float, str]] = []
    for m in data:
        if not isinstance(m, dict) or (m.get("count") or 0) <= 0:
            continue
        raw_name = str(m.get("name") or "")
        if not _is_good_text_model(raw_name):
            continue
        eta = float(m.get("eta") or 999)
        if eta > 75:
            continue
        low = raw_name.strip().lower()
        rank = next((i for i, kw in enumerate(HORDE_PREFER) if kw in low), len(HORDE_PREFER))
        picked.append((rank, eta, raw_name))
    picked.sort(key=lambda x: (x[0], x[1]))
    return [name for _, _, name in picked[:limit]]


def _repair_truncated_json(text: str) -> dict[str, Any] | None:
    start = text.find("{")
    if start < 0:
        return None
    body = text[start:]
    for cut in range(len(body) - 1, 0, -1):
        if body[cut] not in ("}", '"', "]"):
            continue
        head = body[: cut + 1]
        depth_stack: list[str] = []
        in_str = False
        esc = False
        for ch in head:
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch in "{[":
                depth_stack.append(ch)
            elif ch in "}]":
                if depth_stack:
                    depth_stack.pop()
        if in_str or not depth_stack:
            continue
        tail = head.rstrip()
        while tail and tail[-1] in ",:":
            tail = tail[:-1].rstrip()
            if tail.endswith('"'):
                key_start = tail.rfind('"', 0, len(tail) - 1)
                if key_start > 0:
                    tail = tail[:key_start].rstrip().rstrip(",").rstrip()
        closing = "".join("}" if b == "{" else "]" for b in reversed(depth_stack))
        try:
            obj = json.loads(tail + closing)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj:
            return obj
    return None


def _extract_json(text: str | None) -> dict[str, Any] | None:
    if not text:
        return None
    cleaned = re.sub(r"<(?:think|thought)>.*?</(?:think|thought)>", "", str(text), flags=re.S | re.I)
    for close_tag in ("</think>", "</thought>"):
        if close_tag in cleaned.lower():
            idx_c = cleaned.lower().rfind(close_tag)
            cleaned = cleaned[idx_c + len(close_tag) :]
    if "<think>" in cleaned.lower() or "<thought>" in cleaned.lower():
        cleaned = re.sub(r"<(?:think|thought)>.*?(?=\{)", "", cleaned, flags=re.S | re.I)
    cleaned = cleaned.strip()
    decoder = json.JSONDecoder()
    pos = 0
    while True:
        brace = cleaned.find("{", pos)
        if brace < 0:
            break
        try:
            obj, _ = decoder.raw_decode(cleaned, brace)
            if isinstance(obj, dict) and obj:
                return obj
        except json.JSONDecodeError:
            pass
        pos = brace + 1
    return _repair_truncated_json(cleaned)


HORDE_BEATS_PER_CALL = 5
HORDE_TOTAL_BUDGET_S = 55
BEAT_STAGES = ["起：进入情境", "承：情绪升温", "转：突发阻力", "紧：正面逼近", "收：留下悬念"]


def _horde_core(
    title: str,
    genre: str,
    material: str,
    scene_count: int,
    budget_s: int = 38,
    beat_from: int = 1,
    beat_to: int = 0,
    context: str = "",
) -> dict[str, Any] | None:
    models = _horde_models()
    if not models:
        _HORDE_STATE["last_error"] = "no >=7B low-eta horde model online"
        return None

    beat_to = beat_to or max(3, min(HORDE_BEATS_PER_CALL, scene_count))
    beats_wanted = max(1, beat_to - beat_from + 1)
    continued = beat_from > 1
    prompt = (
        "### Instruction:\n"
        "你是专业竖屏短剧编剧。严格只输出一个合法 JSON 对象，保持与输入素材相同的语言，禁止解释。\n"
        f"题材：{genre}\n剧名：{title}\n"
        f"故事素材：{material[:680]}\n"
        + (f"前文节拍（顺着推进，勿重复）：{context[:260]}\n" if continued else "")
        + (
            f"请输出 JSON，仅含字段 beats（长度为 {beats_wanted} 的数组，每项含 scene 短地点、action 可拍摄动作、line 角色名：台词），"
            f"对应第 {beat_from}~{beat_to} 场（共 {scene_count} 场）。\n"
            if continued
            else "请输出 JSON，字段包括：title(剧名)、hook(开场3秒强钩子)、logline(一句话主线)、"
            "conflict(核心人物对抗冲突)、cliffhanger(集末反转悬念)、"
            "characters(3~6个真实角色数组，禁止把旁白/微信消息当角色，每项含 name 姓名、role 明确性别与身份、appearance 契合题材年代的详细服饰外貌)、"
            f"beats(长度为 {beats_wanted} 的数组，每项含 scene 短地点、action 画面动作、line 角色名：高张力台词或角色名（内心OS）：独白)。\n"
        )
        + "严格保留素材中的所有关键人物姓名、精彩原著台词与时代背景，禁止编造与素材无关的名字。\n"
        "### Response:\n{"
    )
    body: dict[str, Any] = {
        "prompt": prompt,
        "params": {
            "max_context_length": 2048,
            "max_length": HORDE_MAX_LENGTH,
            "temperature": 0.72,
            "top_p": 0.9,
            "rep_pen": 1.08,
            "stop_sequence": ["### Instruction", "### Response", "\n\n\n"],
        },
        "models": models,
        "trusted_workers": False,
    }

    started = time.time()
    with _HORDE_LOCK:
        code, data = _horde_req("/generate/text/async", body, timeout=18)
        if code not in (200, 202) or not isinstance(data, dict) or not data.get("id"):
            msg = (data or {}).get("message") if isinstance(data, dict) else str(data)
            _HORDE_STATE["last_error"] = f"submit {code}: {str(msg)[:160]}"
            return None
        job_id = data["id"]
        text = ""
        worker_model = None
        while time.time() - started < budget_s:
            time.sleep(2.2)
            scode, sdata = _horde_req(f"/generate/text/status/{job_id}", timeout=15)
            if scode != 200 or not isinstance(sdata, dict):
                continue
            if sdata.get("faulted"):
                _HORDE_STATE["last_error"] = "horde faulted"
                return None
            if float(sdata.get("wait_time") or 0) > budget_s + 15:
                _HORDE_STATE["last_error"] = f"queue wait too high ({sdata.get('wait_time')}s)"
                return None
            gens = sdata.get("generations") or []
            if sdata.get("done") and gens:
                text = str(gens[0].get("text") or "")
                worker_model = gens[0].get("model")
                break
        else:
            _HORDE_STATE["last_error"] = f"timeout {budget_s}s"
            return None

    obj = _extract_json(text if text.lstrip().startswith("{") else "{" + text)
    if not obj:
        _HORDE_STATE["last_error"] = "json extract failed"
        return None
    _HORDE_STATE.update(
        {
            "last_ok": time.strftime("%H:%M:%S"),
            "last_error": None,
            "last_model": worker_model,
            "last_ms": int((time.time() - started) * 1000),
        }
    )
    obj["_model"] = worker_model
    return obj


def _clean(value: Any, limit: int, fallback: str) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip().rstrip("，,、；;：:")
    if not text or text in {"结束", "无", "待定", "略"}:
        return fallback
    return text[:limit]


def _merge_story(core: dict[str, Any], base: dict[str, Any], durations: list[int]) -> dict[str, Any]:
    story = json.loads(json.dumps(base, ensure_ascii=False))
    story["title"] = _clean(core.get("title"), 24, story["title"])
    story["hook"] = _clean(core.get("hook"), 80, story["hook"])
    story["logline"] = _clean(core.get("logline") or core.get("log_line"), 120, story["logline"])
    story["mainConflict"] = _clean(core.get("conflict") or core.get("mainConflict"), 120, story["mainConflict"])
    story["endingCliffhanger"] = _clean(
        core.get("cliffhanger") or core.get("endingCliffhanger"), 90, story["endingCliffhanger"]
    )

    chars = [
        c for c in (core.get("characters") or [])
        if isinstance(c, dict) and c.get("name") and str(c.get("name")).strip() not in _BAD_ROLE_WORDS
    ]
    if chars:
        roles = ["主角", "核心对手", "关键人物", "重要配角", "权威长辈", "神秘人物"]
        merged = []
        seen_names: set[str] = set()
        for i, c in enumerate(chars[:6]):
            tpl = story["characters"][i % len(story["characters"])]
            nm = _clean(c.get("name"), 12, tpl["name"])
            if nm in seen_names:
                continue
            seen_names.add(nm)
            merged.append(
                {
                    "name": nm,
                    "role": _clean(c.get("role"), 18, roles[i] if i < len(roles) else "配角"),
                    "appearance": _clean(c.get("appearance") or c.get("look"), 90, tpl["appearance"]),
                }
            )
        story["characters"] = merged

    beats = [b for b in (core.get("beats") or []) if isinstance(b, dict) and (b.get("action") or b.get("description"))]
    if beats:
        names = [c["name"] for c in story["characters"]] or ["林默"]
        fem_m = [nm for nm in names if re.search(r"[晚薇瑶柔嫣汐雪宁雨姝妍婉清荷棠璃音月桃禾微妤娇娆茵岚沁凝露霜蕊满果阮念南欢枝缈兰花姐妹妃娘氏母]$", nm)]
        male_m = [nm for nm in names if nm not in fem_m and re.search(r"[凛渊霆川辰轩峰雄刚震坤骁澈珩墨寒烈斯年修远景深琛泽枭默毅凯鹏宇浩博耀昂铮牧野执斩叙白行朗谦恒建军强伟杰涛磊超勇斌辉队哥叔伯爷父]$", nm)]
        scenes = []
        total = len(durations)
        nb = len(beats)
        starts = [round(i * total / nb) for i in range(nb + 1)]
        starts[0], starts[-1] = 0, total
        owner: list[int] = []
        for i in range(nb):
            owner.extend([i] * max(0, starts[i + 1] - starts[i]))
        while len(owner) < total:
            owner.append(nb - 1)

        for idx, dur in enumerate(durations):
            bi = owner[idx]
            src = beats[bi]
            step = idx - starts[bi]
            steps = max(1, starts[bi + 1] - starts[bi])
            tpl = story["scenes"][idx] if idx < len(story["scenes"]) else story["scenes"][-1]
            action = _clean(src.get("action") or src.get("description"), 75, tpl["action"])
            if steps > 1:
                stage = BEAT_STAGES[min(step, len(BEAT_STAGES) - 1)]
                action = f"{action}｜{stage}（{step + 1}/{steps}）"
            raw_line = str(src.get("line") or src.get("dialogue") or "").strip()
            line = _clean(raw_line, 65, tpl["dialogue"]) if step == 0 else tpl["dialogue"]
            if line and "：" not in line and ":" not in line:
                chosen_spk = next((nm for nm in names if nm in action), names[0])
                if re.search(r"弃女|妾身|臣女|本宫|奴婢|老身|本小姐", line) and fem_m:
                    chosen_spk = fem_m[0]
                elif re.search(r"本王|本世子|老夫|本座|朕|老子", line) and male_m:
                    chosen_spk = male_m[0]
                line = f"{chosen_spk}：{line}"
            scenes.append(
                {
                    "beat": tpl["beat"],
                    "location": _clean(src.get("scene") or src.get("location"), 20, tpl["location"]),
                    "duration": dur,
                    "action": action,
                    "dialogue": line,
                }
            )
        story["scenes"] = scenes
        story["hook"] = story["hook"] or scenes[0]["action"][:65]
    return story


def _story_json(user_text: str) -> tuple[str, str]:
    base = json.loads(_local_story_json(user_text))
    durations = [s["duration"] for s in base["scenes"]]
    title_match = re.search(r"小说标题[：:]\s*(.+)", user_text)
    genre_match = re.search(r"题材[：:]\s*(.+)", user_text)
    clean_sents = _extract_clean_material_sentences(user_text)
    material = " ".join(clean_sents)[:700] if clean_sents else f"围绕《{base['title']}》创作强冲突反转原创短剧。"

    title = _clean(title_match.group(1) if title_match else "", 24, "无名剧本")
    genre = _clean(genre_match.group(1) if genre_match else "", 20, "都市悬疑")
    need = len(durations)

    core = None
    batches: list[str] = []
    _HORDE_STATE.update({"last_batches": batches, "last_beats": None, "last_need": need})
    started_all = time.time()
    try:
        core = _horde_core(
            title=title,
            genre=genre,
            material=material,
            scene_count=need,
            budget_s=36,
            beat_from=1,
            beat_to=min(HORDE_BEATS_PER_CALL, need),
        )
        if core:
            beats = [b for b in (core.get("beats") or []) if isinstance(b, dict) and (b.get("action") or b.get("description"))]
            batches.append(f"b1:+{len(beats)}")
            guard = 0
            empty = 0
            has_chars = bool([c for c in (core.get("characters") or []) if isinstance(c, dict) and c.get("name")])
            while (
                (beats or has_chars)
                and len(beats) < need
                and guard < 2
                and empty < 1
                and time.time() - started_all < HORDE_TOTAL_BUDGET_S
            ):
                guard += 1
                ctx = " / ".join(_clean(b.get("action") or b.get("description"), 36, "") for b in beats[-HORDE_BEATS_PER_CALL:])
                nxt = _horde_core(
                    title=title,
                    genre=genre,
                    material=material,
                    scene_count=need,
                    budget_s=24,
                    beat_from=len(beats) + 1,
                    beat_to=min(len(beats) + HORDE_BEATS_PER_CALL, need),
                    context=ctx,
                )
                more = (
                    [b for b in (nxt.get("beats") or []) if isinstance(b, dict) and (b.get("action") or b.get("description"))]
                    if nxt
                    else []
                )
                batches.append(f"b{guard + 1}:{'none' if nxt is None else '+%d' % len(more)}")
                if not more:
                    empty += 1
                    continue
                beats.extend(more)
            core["beats"] = beats[:need]
            _HORDE_STATE["last_beats"] = len(core["beats"])
    except Exception as exc:  # noqa: BLE001
        _HORDE_STATE["last_error"] = f"{type(exc).__name__}: {exc}"[:160]

    valid_beats = len((core or {}).get("beats") or [])
    valid_chars = len([c for c in ((core or {}).get("characters") or []) if isinstance(c, dict) and c.get("name")])
    if not core or (valid_beats == 0 and valid_chars == 0):
        return json.dumps(base, ensure_ascii=False), "template"

    merged = _merge_story(core, base, durations)
    return json.dumps(merged, ensure_ascii=False), f"horde:{core.get('_model') or 'unknown'}"


@app.post("/v1/chat/completions")
def chat_completions(req: ChatRequest) -> JSONResponse:
    user_text = "\n".join(_plain(m.content) for m in req.messages if m.role == "user")
    if (req.max_tokens or 2048) <= 512 and user_text.strip().lower() == "ping":
        return JSONResponse(
            {
                "id": f"chatcmpl-ping-{int(time.time())}",
                "object": "chat.completion",
                "created": int(time.time()),
                "model": req.model or "free-writer",
                "x_generator": "ping",
                "choices": [{"index": 0, "message": {"role": "assistant", "content": "OK"}, "finish_reason": "stop"}],
            }
        )
    if (req.model or "").strip() == "local-writer":
        content, source = _local_story_json(user_text), "template"
    else:
        content, source = _story_json(user_text)
    return JSONResponse(
        {
            "id": f"chatcmpl-{source.split(':')[0]}-{int(time.time())}",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": req.model or "free-writer",
            "x_generator": source,
            "choices": [
                {"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}
            ],
            "usage": {"prompt_tokens": len(user_text), "completion_tokens": len(content), "total_tokens": 0},
        }
    )


class VideoGenRequest(BaseModel):
    model: str | None = "free-i2v"
    prompt: str | None = ""
    image: str | None = None
    image_url: str | None = None
    duration: float | None = 4.5


def _render_local_i2v_mp4(img_src: str, prompt: str, duration: float) -> bytes:
    """本机免 Key 动态图生视频合成引擎：基于首帧参考图执行 30fps 双层景深微视差与光影呼吸渲染（供离线/免Key体验混合I2V闭环）。"""
    dur = max(1.5, min(10.0, float(duration or 4.5)))
    frames = max(30, int(round(dur * 30)))
    raw_img: bytes
    s = (img_src or "").strip()
    if s.startswith("data:image") and "," in s:
        raw_img = base64.b64decode(s.split(",", 1)[1])
    elif s.startswith(("http://", "https://")):
        raw_img, _ = _http_get(s, 30)
    else:
        raise ValueError("缺少有效首帧参考图 image")

    with tempfile.TemporaryDirectory(prefix="fg_i2v_") as td:
        in_png = Path(td) / "ref.png"
        out_mp4 = Path(td) / "i2v.mp4"
        in_png.write_bytes(raw_img)
        # 动态呼吸推拉 + 运镜方向感知 + 微摆视差 + 柔和胶片光晕脉冲 + BT.709 高清矩阵
        p_txt = prompt or ""
        fast_motion = bool(re.search(r"猛|耳光|爆|闪|枪|剑|逃|追|震", p_txt))
        is_pull_out = bool(re.search(r"广角拉开|拉远|拉开|远景|wide", p_txt, re.I))
        is_pan = bool(re.search(r"横移|越肩|跟随|pan", p_txt, re.I))
        amp_x = 18 if fast_motion else 10
        amp_y = 14 if fast_motion else 8
        if is_pull_out:
            z_expr = f"1.16-0.12*sin(PI*on/{frames}/2)+0.012*sin(on*0.20)"
            x_expr = f"iw/2-(iw/zoom/2)+{amp_x}*sin(on*0.08)"
        elif is_pan:
            z_expr = f"1.10+0.04*sin(PI*on/{frames})"
            x_expr = f"(iw-iw/zoom)*(0.20+0.60*on/{frames})"
        else:
            z_expr = f"1.04+0.11*sin(PI*on/{frames}/2)+0.015*sin(on*0.22)"
            x_expr = f"iw/2-(iw/zoom/2)+{amp_x}*sin(on*0.09)"
        vf = (
            f"scale=2160:3840:flags=lanczos,"
            f"zoompan=z='{z_expr}':"
            f"x='{x_expr}':"
            f"y='0.37*(ih-ih/zoom)+{amp_y}*cos(on*0.08)':d={frames}:s=1080x1920:fps=30,"
            f"eq=contrast=1.02:saturation=1.03,"
            f"vignette=PI/7,"
            f"scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"
        )
        proc = subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(in_png),
                "-vf", vf,
                "-c:v", "libx264", "-threads", "4", "-preset", "veryfast", "-crf", "18",
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
                "-pix_fmt", "yuv420p", "-t", f"{dur:.2f}", "-movflags", "+faststart",
                str(out_mp4),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode != 0 or not out_mp4.exists():
            raise RuntimeError(f"free-i2v 合成失败：{(proc.stderr or '')[:180]}")
        return out_mp4.read_bytes()


@app.post("/v1/videos/generations")
async def videos_generations(req: VideoGenRequest) -> JSONResponse:
    started = time.time()
    img_in = req.image or req.image_url or ""
    if not img_in.strip():
        raise HTTPException(status_code=400, detail="图生视频需要提供首帧参考图 image")
    async with _ASYNC_VIDEO_SEM:
        try:
            mp4_bytes = await asyncio.to_thread(_render_local_i2v_mp4, img_in, req.prompt or "", float(req.duration or 4.5))
            _VIDEO_STATE.update({"last_ok": time.strftime("%H:%M:%S"), "last_error": None, "last_ms": int((time.time() - started) * 1000)})
        except Exception as exc:  # noqa: BLE001
            _VIDEO_STATE["last_error"] = str(exc)[:180]
            raise HTTPException(status_code=502, detail=f"本地免Key图生视频失败：{exc}") from exc
    return JSONResponse(
        {
            "id": f"vid_{int(time.time())}",
            "object": "video.generation",
            "created": int(time.time()),
            "model": req.model or "free-i2v",
            "backend": "local-cinematic-motion",
            "status": "succeeded",
            "data": [{"b64_json": base64.b64encode(mp4_bytes).decode("ascii")}],
        }
    )


@app.get("/v1/models")
def list_models() -> dict[str, Any]:
    items = [{"id": m, "object": "model", "owned_by": "pollinations", "capability": "image"} for m in IMAGE_MODELS]
    items += [
        {"id": k, "object": "model", "owned_by": "freegate-tts", "capability": "tts"}
        for k in DEFAULT_VOICE_MAP
    ]
    items.append({"id": "edge-tts", "object": "model", "owned_by": "freegate-tts", "capability": "tts"})
    items.append({"id": "free-writer", "object": "model", "owned_by": "aihorde-or-local", "capability": "text"})
    items.append({"id": "local-writer", "object": "model", "owned_by": "freegate-local", "capability": "text"})
    items.append({"id": "free-i2v", "object": "model", "owned_by": "freegate-video", "capability": "video"})
    return {"object": "list", "data": items}


@app.get("/health")
async def health(probe_tts: int = 0) -> dict[str, Any]:
    import importlib.util

    now_t = time.time()
    cool = max(0, int(round(_IMAGE_NEXT_AT - now_t)))
    tts_cool = max(0, int(round(float(_TTS_STATE.get("edge_disabled_until") or 0.0) - now_t)))
    edge_ok = importlib.util.find_spec("edge_tts") is not None

    if probe_tts and edge_ok and tts_cool <= 0:
        last_probe = float(_TTS_STATE.get("_last_probe_ts") or 0.0)
        if _TTS_STATE.get("edge_tts_healthy") is not True or (now_t - last_probe > 60.0):
            async with _ASYNC_TTS_PROBE_LOCK:
                now_t = time.time()
                tts_cool = max(0, int(round(float(_TTS_STATE.get("edge_disabled_until") or 0.0) - now_t)))
                if tts_cool <= 0 and (_TTS_STATE.get("edge_tts_healthy") is not True or (now_t - float(_TTS_STATE.get("_last_probe_ts") or 0.0) > 60.0)):
                    try:
                        import edge_tts

                        async def _micro_probe() -> int:
                            total_b = 0
                            comm = edge_tts.Communicate("好。", "zh-CN-XiaoxiaoNeural")
                            async for ch in comm.stream():
                                if ch.get("type") == "audio":
                                    total_b += len(ch.get("data") or b"")
                                    if total_b >= 256:
                                        break
                            return total_b

                        got_b = await asyncio.wait_for(_micro_probe(), timeout=3.5)
                        if got_b >= 256:
                            _TTS_STATE["edge_tts_healthy"] = True
                            _TTS_STATE["consecutive_edge_failures"] = 0
                            _TTS_STATE["edge_disabled_until"] = 0.0
                        else:
                            _TTS_STATE["edge_tts_healthy"] = False
                            _TTS_STATE["edge_disabled_until"] = time.time() + 90.0
                    except Exception:  # noqa: BLE001
                        _TTS_STATE["edge_tts_healthy"] = False
                        _TTS_STATE["edge_disabled_until"] = time.time() + 90.0
                    finally:
                        _TTS_STATE["_last_probe_ts"] = time.time()
                        tts_cool = max(0, int(round(float(_TTS_STATE.get("edge_disabled_until") or 0.0) - time.time())))

    tts_pub = {k: v for k, v in _TTS_STATE.items() if not k.startswith("_")}
    healthy_bool = bool(edge_ok and tts_cool <= 0 and _TTS_STATE.get("edge_tts_healthy") is True)
    return {
        "ok": True,
        "version": "3.7",
        "image": {**_IMAGE_STATE, "cooldown_remaining_s": cool},
        "tts": {**tts_pub, "edge_cooldown_remaining_s": tts_cool, "edge_tts_installed": edge_ok, "edge_tts_healthy": healthy_bool},
        "text": _HORDE_STATE,
        "video": _VIDEO_STATE,
    }


if __name__ == "__main__":
    import argparse
    import uvicorn

    parser = argparse.ArgumentParser(description="Mirror Director FreeGate Service")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=9110)
    cli_args = parser.parse_args()
    uvicorn.run(app, host=cli_args.host, port=cli_args.port, log_level="warning")
