# API 速查（以当前代码为准）

后端默认地址 `http://<host>:7860`（`main.py` 中 `HOST`/`PORT` 环境变量可覆盖）。

## 通用约定

- 成功响应统一：`{ "success": true, "message": "...", "data": { ... } }`
- 失败：FastAPI `HTTPException` → `{ "detail": "错误信息" }`（未捕获异常由全局 handler 返回 500 `{success:false,message,error}`）
- 鉴权：请求头 `Authorization: Bearer <JWT>`（`utils/dependencies.py:get_current_user`）；除 `GET /`、`GET /health`、`POST /api/v1/auth/register`、`POST /api/v1/auth/login` 外均需鉴权
- 上传接口为 `multipart/form-data`；视频最大 `upload.max_file_size`（默认 1GB），格式 `mp4,avi,mov,mkv,flv,wmv`；音频格式 `mp3,wav,m4a,aac,ogg,flac,opus`
- 视频/音频临时文件写入 `upload.temp_dir`（`./temp`），处理完在 finally 中删除

---

## 0. 健康检查（`routers/health.py`）
| 方法 | 路径 | 返回 |
|------|------|------|
| GET | `/` | `{message, status: "running"}` |
| GET | `/health` | `{status: "healthy"}` |

## 1. 用户认证（`routers/auth.py`，前缀 `/api/v1/auth`）
| 方法 | 路径 | 鉴权 | 请求 | 响应 `data` |
|------|------|------|------|-------------|
| POST | `/register` | 否 | `{phone: 11位数字, password: 长度≥6}` | `{user_id, phone, nickname}`（默认昵称 `"momo"`）；重复手机号 / 格式错误 → 400 |
| POST | `/login` | 否 | `{phone, password}` | `{access_token, token_type: "bearer", user: {user_id, phone, nickname, has_onboarded, has_seen_guide}}`；错误 → 401 |
| GET | `/profile` | 是 | — | `{user_id, phone, nickname, memory, has_onboarded, has_seen_guide, created_at}` |
| PUT | `/profile` | 是 | `{nickname?, password?, memory?, has_onboarded?, has_seen_guide?}`（至少一项） | 同上（更新后的用户字段） |

实现：`services/auth_service.py`（bcrypt 哈希、JWT 生成）；JWT 载荷 `{user_id, phone, exp}`，默认 7 天（`config.jwt.access_token_expire_minutes`）。

## 2. 引导问题（`routers/guide.py`，前缀 `/api/v1/guide`，全部需 JWT）
| 方法 | 路径 | 请求 | 响应 `data` |
|------|------|------|-------------|
| POST | `/initial` | `{weather?: string}`（可为空对象） | `{question, layer: 1, description: "第一层：环境关联式情绪事件探索"}` |
| POST | `/follow-up` | `{previous_question, user_response, question_layer: 1|2|3, conversation_history?: [{question, answer}], face_emotion?: {overall_emotions: {...}, total_detections?}, voice_emotion?: string}` | 若 `question_layer < 3`：`{question, layer: next_layer, description}`；若 `>=3`：`{question: null, layer: null, finished: true, description}` |

实现：`services/guide_question_service.py`
- Layer 2 = 情绪体验细化描绘，Layer 3 = 情绪认知与分类（可给 a/b/c 选项）
- `initial` 会读取 `current_user.memory` 作为 user_profile；环境信息（当前时间/星期/时段/天气）自动拼进 prompt
- 面部情绪取占比 top1-2，连同语音情绪一起作为「情绪参考」写入追问 prompt
- **错误/限流**：LLM 429 或模型不可用时会走**离线兜底问题**（仍返回 success=true）；其他错误返回 HTTP 500；`guide.py` 会把包含 429/限流字样的错误映射为 HTTP 429

## 3. 视频处理（`routers/video.py`，前缀 `/api/v1/video`，全部需 JWT）
| 方法 | 路径 | 请求（multipart） | 响应 `data` |
|------|------|-------------------|-------------|
| POST | `/process` **（前端主用）** | `video` 文件 | `{transcription, voice_emotion, face_emotion, face_emotion_meta}` |
| POST | `/transcribe` | `video` 文件, `prompt_type` 表单字段（默认 "default"，未实际使用） | `{transcription, emotion}`（emotion 即语音情绪；旧 OpenAI 处理代码已注释） |
| POST | `/emotion` | `video` 文件 | `{emotion_stats: {video_name, total_frames, fps, duration, processed_frames, emotion_stats: {overall_emotions: {label: count}, total_detections}}}` |

`/process` 细节：
- 步骤：保存视频 → `VideoService.extract_audio`（wav 16kHz 单声道）→ `SpeechToTextService.transcribe_audio` → `VideoService.analyze_video_emotion`（失败仅 warning，不阻断）
- `face_emotion` = `{overall_emotions: {...}, total_detections}`（无检测结果时为 `{"overall_emotions": {}, "total_detections": 0}` 结构）
- `face_emotion_meta` = `{total_frames, fps, duration, processed_frames, total_detections, unique_emotions, sample_every_n_frames: 20, confidence_threshold: 0.3}`
- `voice_emotion` 取自 DashScope 返回的 `annotations[].emotion`（可能为 null）

实现：`services/speech_to_text.py`、`services/video_service.py`。情绪标签集合：`angry, disgust, fear, happy, neutral, sad, surprise`。

## 4. 语音处理（`routers/voice.py`，前缀 `/api/v1/voice`，全部需 JWT）
| 方法 | 路径 | 请求（multipart） | 响应 `data` |
|------|------|-------------------|-------------|
| POST | `/process` | `audio` 文件（`audio` 字段名，可空校验后 422） | `{transcription, voice_emotion}` |
| POST | `/transcribe` | 同 `/process`（直接复用） | 同上 |

实现：`services/speech_to_text.py`。前端 `voiceService.processVoice` 字段名 `audio`、0 默认 m4a。

## 5. 建议生成（`routers/suggestion.py`，前缀 `/api/v1/suggestion`，需 JWT）
| 方法 | 路径 | 请求 | 响应 `data` |
|------|------|------|-------------|
| POST | `/generate` | `{transcription: string, emotion_tags?: string[]}` | `{main_content: string, actionable_suggestions: string[], video_keywords: string[]}`；限流兜底时额外带 `"offline": true` |

实现：`services/suggestion_service.py` + `prompts.py:SUGGESTION_PROMPT`
- 输出解析容错（标题缺失时按第一个 "1." 列表切分等）
- `main_content` 为空时用 `_fallback_empathy` 兜底（基于 emotion_tags 或文本片段）

## 6. 用户记忆（`routers/memory.py`，前缀 `/api/v1/memory`，全部需 JWT）
| 方法 | 路径 | 请求 | 响应 `data` |
|------|------|------|-------------|
| POST | `/events` | `{responses: [string, string]（必须 2 个）, importance_label: string（非空）, emotion_tags?: string[], occurred_at?: datetime}` | `{items: [UserMemoryItem]}`（新建的那一条） |
| GET | `/events?limit=20` | — | `{items: [UserMemoryItem]}`（按 created_at 倒序，取前 limit） |
| POST | `/daily` | `{conversation_history: [{question, answer, layer, voice_emotion?, face_emotion?}], mood_type?: string, occurred_at?: datetime}` | `{daily_summary, long_profile, updated_memory, date}` |

- `/events`：LLM 生成 ≤50 字 summary（失败降级 `responses[0][:30]...`）→ 存 `backend/memory/user_{user_id}.json` 的 `items`（本地自增 id，type 固定 "treasured"）
- `/daily`：LLM 生成 1-3 句当日摘要（≤80 字）→ 再让 LLM 更新「长期画像」（4~8 行要点，≤350 字）→ `_merge_layered_memory` 合并进 `users.memory`（上限 2200 字、保留 14 天近期摘要）→ `AuthService.update_user_info(memory=...)`；同时把当日摘要追加到本地 JSON 的 `daily_summaries`（保留最近 30 条）
- `UserMemoryItem`：`{id, summary, responses, importance_label, emotion_tags, occurred_at, created_at}`

## 7. 限定日记（`routers/journal.py`，前缀 `/api/v1/journal`，全部需 JWT）
| 方法 | 路径 | 请求 | 响应 `data` |
|------|------|------|-------------|
| POST | `/limited` | `{conversation_history: [{question, answer, layer}]}` | `{poem_text, summary_text, image_prompt, task_id, task_status: "PENDING"}` |
| GET | `/limited/task/{task_id}` | 路径参数 `task_id` | `{task_id, task_status, image_url}`（仅 `SUCCEED` 时有 `image_url` = `output_images[0]`） |

`/limited` 内部流程：
1. 拼 transcription → `OpenAIService.process_text(LIMITED_JOURNAL_PROMPT, transcription)` → 解析 JSON 得 `summary_text` + `image_prompt`（各带默认兜底文案）
2. 强制追加风格后缀 `style_suffix`（治愈奇幻绘画插画风、非摄影、无文字水印）
3. 强制内容锚点：`anchor` = 所有 answer 拼接后前 80 字，拼到 prompt 前；`_build_transport_constraints` 检测"自行车 vs 电动车/摩托"并加画面约束
4. 「今日一句」：`search_poem_line(cfg=poem_search, anchor, summary_text)` → 若无结果，`_try_llm_poem_line` 用 LLM（`POEM_LLM_SYSTEM_MESSAGE`）生成并 `_normalize_poem_line` 清洗
5. ModelScope 异步文生图：
   - 提交：`POST {modelscope_image.base_url}v1/images/generations`，header `X-ModelScope-Async-Mode: true`，body `{model, prompt, size}` → 返回 `task_id`
   - 查询：`GET {base_url}v1/tasks/{task_id}`，header `X-ModelScope-Task-Type: image_generation`
   - 配置缺省：`base_url` 默认 `https://api-inference.modelscope.cn/`，`model` 默认 `Qwen/Qwen-Image`，`size` 默认 `1024x1536`，`api_key` 缺省回退 `config.openai.api_key`
   - 提交失败 → HTTP 500
- 前端 `limited-journal.tsx` 每 2.5s 轮询 `GET /limited/task/{task_id}` 直到 `SUCCEED`/`FAILED`

---

## 附：前端调用关系速查

| 前端 service 方法 | 后端端点 |
|-------------------|----------|
| `authService.register / login / getProfile / updateProfile` | `/api/v1/auth/register`、`/login`、`/profile`（GET/PUT） |
| `videoService.getInitialQuestion` / `voiceService.getInitialQuestion` | `POST /api/v1/guide/initial` |
| `videoService.getFollowUpQuestion` / `voiceService.getFollowUpQuestion` | `POST /api/v1/guide/follow-up` |
| `videoService.processVideo` | `POST /api/v1/video/process` |
| `videoService.transcribeVideo` | `POST /api/v1/video/transcribe` |
| `videoService.analyzeVideoEmotion` | `POST /api/v1/video/emotion` |
| `voiceService.processVoice` | `POST /api/v1/voice/process` |
| `suggestionService.generateSuggestion` | `POST /api/v1/suggestion/generate` |
| `memoryService.createDailySessionMemory` | `POST /api/v1/memory/daily` |
| `journalService.createLimitedJournal` / `getLimitedJournalTask` | `POST /api/v1/journal/limited`、`GET /api/v1/journal/limited/task/{id}` |
| （前端暂未调用）`POST/GET /api/v1/memory/events` | 记忆事件 CRUD 后端已实现 |

## 旧文档与当前代码的主要差异（避免被误导）
- `backend/docs/video_api.md` / PRD 未体现 `/video/process`、`/voice/process` 及 `/journal/*` 新接口
- `/video/emotion` 返回的 `emotion_stats` 是**包装对象**（含 `video_name/total_frames/fps/duration/processed_frames/emotion_stats`），不是直接的情绪计数
- PRD 说「视频转写后直接生成建议」——当前前端流程改为先 `/journal/limited`（限定日记），在 `limited-journal` 页面再生成建议
- PRD 的「question_generation Prompt」在 `prompts.py` 中不被 GuideQuestionService 使用（其 prompt 内联在服务内）
