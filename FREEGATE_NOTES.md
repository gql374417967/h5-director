# 免费模型接入进度笔记（2026-08-20）

## 网络实测（本机直连能力）
可达：`pollinations.ai` / `image.pollinations.ai` / `text.pollinations.ai` / `api.siliconflow.cn` / `modelscope.cn` / `openoneapi.com`
超时：`router.huggingface.co` / `api-inference.huggingface.co` / `www.google.com`（无系统代理，env proxies 为空）

## 免费能力结论
| 能力 | 提供方 | 状态 |
| --- | --- | --- |
| 图片 | image.pollinations.ai `GET /prompt/{prompt}` | 免 Key 可用，返回 image/jpeg |
| 文本 | text.pollinations.ai | **402 Payment Required**，匿名 legacy 已废弃，不可用 |
| TTS | 微软 edge-tts（pip 包 7.2.8） | 免 Key 可用，中文 `zh-CN-XiaoxiaoNeural` 1.6s 出 36KB mp3 |

`image.pollinations.ai/models` 只返回 `["sana"]`，但实测 `turbo`、`flux` 均可用：
- `turbo` 2.5s / 53KB（默认，推荐）
- `flux` 45.3s / 49KB
- `sana` 约 93s / 38KB

## 本地网关 freegate.py
路径 `h5-director/freegate.py`，监听 `127.0.0.1:9110`，OpenAI 兼容：
- `GET  /health`
- `GET  /v1/models`
- `POST /v1/images/generations` → 转 Pollinations，返回 `b64_json`
- `POST /v1/audio/speech` → edge-tts，返回 `audio/mpeg`
- `POST /v1/chat/completions` → 本地模板改编引擎 `local-writer`（无外部文本模型时的兜底）

启动：`python freegate.py`（工作目录 `h5-director`）。

## 前端接线
`app.js` 模型配置页新增免费网关卡片与 `data-action="fill-free"` 按钮，一键把四张卡填成：
- URL 全部 `http://127.0.0.1:9110/v1`
- 模型：text=`local-writer`、image=`turbo`、video=`turbo`、tts=`zh-CN-XiaoxiaoNeural`
- Key 全部 `free`（网关不校验，Key 仍只存内存）

填完仍需点“保存配置”，因为保存分支负责写 `state.modelConfigs` 与 `sessionKeys`。

## 端到端实测结果（proj_1787214263_cf7c0106）
1. 一键填入免费网关 → 保存配置：四卡全填、0 校验错误，Key 只进内存
2. 小说改编：`✅ 由文本模型生成`，不再模板兜底；6 场景，duration 合计 30s
3. 一键出片：19/19 步 100% 完成，耗时 16:24:42 → 16:29:15（约 4.5 分钟）
   - 6 张画面全部 `（model）` 真实出图，单张 45s 左右
   - 配音 edge-tts，片段渲染 + 合成由 ffmpeg 完成
   - `storage/media/proj_1787214263_cf7c0106/output/final.mp4`
     ffprobe 核实：25.17s、1080x1920、h264 25fps、aac 44.1kHz 立体声
4. 前端播放器 `src=/media/.../output/final.mp4` 正常，带下载链接
5. localStorage 仅 `mirror-director-mvp` 一个键，未包含 api_key

## 已知边界
- `local-writer` 是本地模板引擎，不是真 LLM：结构合规、人名合理，但剧情深度有限；
  换成真文本模型只需在模型配置页改 URL/模型/Key，其余链路不动。
- Pollinations `turbo` 出图约 45s/张，30s 短剧（6 镜）总耗时约 4.5 分钟。
- 网关不校验 Key，仅本机监听 127.0.0.1，不要暴露到公网。
