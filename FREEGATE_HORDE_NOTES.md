# freegate 免 Key 文本模型接入笔记（AI Horde）

实测日期：2026-08-21。目标：让「小说改编 → 剧本」用上真模型，而不是本地模板桩，
且不需要用户自备 API Key。

## 结论

AI Horde 是本机环境下**唯一**可用的免 Key 文本源，已接入 `freegate.py`，
模型 id 为 `free-writer`。实测端到端出稿 30.8s，返回
`x_generator = horde:aphrodite/TheDrummer/Cydonia-24B-v4.3`。

## 接入方式

- 匿名 apikey：`0000000000`；请求头必须带 `apikey` + `Client-Agent`
- 提交：`POST https://aihorde.net/api/v2/generate/text/async` → 202 + `{id}`
- 轮询：`GET https://aihorde.net/api/v2/generate/text/status/{id}` →
  `done=true` 时取 `generations[0].text`；`faulted=true` 直接放弃
- 在线模型清单：`GET /api/v2/status/models?type=text`

## 三条硬约束（违反任何一条都拿不到结果）

1. **`max_length > 512` → HTTP 403 `KudosUpfront`**。匿名账户没有 kudos 预付额度，
   代码里定为 `HORDE_MAX_LENGTH = 480`。
2. **不能并发**。3 路并发实测全部超时，匿名很可能限单并发；用 `_HORDE_LOCK` 串行。
3. **模型质量参差**。1B/3B 小模型（如 `koboldcpp/Llama-3.2-1B-Instruct`）会吐英文
   垃圾，必须走 `HORDE_PREFER` 白名单。实测能出高质量中文的：
   `Cydonia-24B-v4.3`、`Angelic_Eclipse-12B`、`Gemma-4-E4B` 系列。

## 480 token 装不下整份剧本 → 分工设计

单次生成放不下 8 个场景的完整剧本，所以只让 Horde 产出「创意内核」
（title / hook / logline / conflict / cliffhanger / characters / beats），
场景数、时长配平、字段契约仍由本地骨架 `_merge_story` 负责。
模型偷懒或少给字段都不会破坏后端契约。

### JSON 截断修复

即便压到 480 token，模型仍常被掐断在第 3 个 beat 中间，括号不平衡、严格解析必失败。
`_repair_truncated_json` 从尾部逐字符回退到最近的元素边界（完整 `}` 或字符串结尾 `"`），
砍掉残缺尾巴后补齐未闭合括号，取能解析出的最长前缀。
离线用真实截断样本验证：7 个字段 + 3 characters + 3 beats 全部抽出（末条 beat 仅有 scene，
action/dialogue 由模板补），边界用例 complete/multi/nojson/mid_string/mid_key 行为符合预期。

另外模型常连着吐好几个 JSON 对象，`json.loads` 整串会报 `Extra data`，
所以 `_extract_json` 用平衡括号法只取第一个完整对象。

## 可观测性

- `GET /health` 暴露 `horde` 状态：`last_ok / last_error / last_model / last_ms`
- `POST /v1/chat/completions` 返回体带 `x_generator`：
  `horde:<model>` 表示真模型出稿，`template` 表示降级到本地模板
- `model=local-writer` 强制纯模板，留作离线兜底

## 已排除的免费源（勿重复尝试）

- `text.pollinations.ai`：文本端点全线 402（图片端点仍可用）
- 需要 Key：huggingface、siliconflow、modelscope、deepseek、zhipu、dashscope、
  chatanywhere、naga、shuttleai、airforce
- Cloudflare 盾拦截：electronhub、zukijourney
- 本机没有 ollama / 本地推理服务

## 待办

- 前端 `app.js` 的「未检测到 Key」误报（Key 只存内存导致），以及降级到模板时应如实提示
