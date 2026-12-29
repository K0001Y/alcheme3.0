# 架构与代码地图

## 1. 总体架构（三列：前端 → 后端 FastAPI → 外部服务）

```
前端 (React Native / Expo)
  ├─ pages: auth → onboarding → guide → video-session → video-result
  │         → limited-journal → suggestion-result → ritual-interactive → (tabs)/index
  ├─ services/*.ts  ──HTTP──▶  FastAPI (main.py, /api/v1/*)
  └─ AppContext + AsyncStorage（token、onboard 状态、每日会话标记、心情历史）

后端 (FastAPI)
  ├─ routers/     (参数校验/鉴权/HTTP 异常/临时文件清理)
  ├─ services/    (LLM、ASR、YOLO、诗搜索 业务逻辑)
  ├─ models/      (SQLAlchemy User、Pydantic schemas、DB 连接)
  └─ utils/       (JWT 编解码、get_current_user 依赖)

外部服务
  ├─ MySQL            users 表（含 memory 文本）
  ├─ OpenAI 兼容 LLM  引导问题/建议/摘要/限定日记/诗句兜底
  ├─ DashScope ASR    语音转文字 + 语音情绪
  ├─ ModelScope       文生图（手账卡片，异步任务）
  ├─ 诗搜索 API        今日一句（可选，失败降级 LLM 兜底）
  └─ 本地 YOLO 权重    视频面部情绪
```

## 2. 后端模块地图（`backend/`）

### 2.1 入口与配置
| 文件 | 职责 | 要点 |
|------|------|------|
| `main.py` | FastAPI 应用 | CORS 全放开；注册 8 个 router；`startup_event` 里 `init_database()` + 创建 temp 目录；全局异常处理返回 `{success,message,error}`；`uvicorn` 默认 `0.0.0.0:7860`（环境变量 `HOST`/`PORT`） |
| `config.py` | 配置单例 `ConfigLoader` | `get_config()` 全局获取；优先读 `config.yml`（不存在用默认结构）；支持环境变量覆盖敏感项（见 `conventions.md`）；配置块：openai / modelscope_image / poem_search / speech_to_text / upload / database / jwt |
| `config.example.yml` | 配置模板 | 复制为 `config.yml` 使用（`config.yml` 被 gitignore） |
| `prompts.py` | 提示词常量 | `SUGGESTION_PROMPT`、`LIMITED_JOURNAL_PROMPT` 被实际使用；`DEFAULT/EMOTION/SUMMARY/KEYWORDS/QUESTION_GENERATION` 为早期/兼容用；`get_prompt(type)` 分发 |

### 2.2 路由层（`routers/`，统一返回 `{success, message, data}`，错误用 HTTPException detail）
| 文件 | 前缀 | 端点 | 说明 |
|------|------|------|------|
| `health.py` | — | `GET /`、`GET /health` | 根路径与健康检查 |
| `auth.py` | `/api/v1/auth` | `POST /register`、`POST /login`、`GET /profile`、`PUT /profile` | 注册默认昵称 "momo"；登录发 JWT；profile 含 `memory/has_onboarded/has_seen_guide` |
| `guide.py` | `/api/v1/guide` | `POST /initial`、`POST /follow-up` | 需 JWT；429 限流时返回 HTTP 429；`question_layer>=3` 返回 `finished:true` |
| `video.py` | `/api/v1/video` | `POST /process`、`POST /transcribe`、`POST /emotion` | 需 JWT；multipart 上传 `video`；`/process` 一次完成转录+语音情绪+面部情绪（面部失败不阻断）；`/transcribe` 里旧 OpenAI 处理段已注释；finally 删除临时文件 |
| `voice.py` | `/api/v1/voice` | `POST /process`、`POST /transcribe` | 需 JWT；音频格式 `mp3,wav,m4a,aac,ogg,flac,opus`；`/transcribe` 复用 `/process` |
| `suggestion.py` | `/api/v1/suggestion` | `POST /generate` | 需 JWT；返回 `main_content/actionable_suggestions/video_keywords` |
| `memory.py` | `/api/v1/memory` | `POST /events`、`GET /events`、`POST /daily` | 需 JWT；事件记忆写本地 JSON（`backend/memory/user_{id}.json`）；`/daily` 生成当日摘要 + 更新长期画像 → 合并写 `users.memory` 并把当日摘要追加到本地 `daily_summaries`（保留 30 条） |
| `journal.py` | `/api/v1/journal` | `POST /limited`、`GET /limited/task/{task_id}` | 需 JWT；LLM 生成 `summary_text + image_prompt` → 今日一句（搜索/LLM 兜底）→ ModelScope 异步文生图 → 轮询任务 |
| `__init__.py` | — | — | 导出 8 个 router |

### 2.3 服务层（`services/`）
| 文件 | 类/函数 | 说明 |
|------|---------|------|
| `openai_service.py` | `OpenAIService` | LangChain `ChatOpenAI` 通用封装。`process_text(prompt, transcription)`（单 human 消息，prompt 需含 `{transcription}` 占位符）；`process_text_with_system_message(system, user)`；`_invoke_with_fallback` 在 ModelScope 下对 DeepSeek 模型名做 429 回退；绑定 `extra_body={"enable_thinking": False}` |
| `guide_question_service.py` | `GuideQuestionService` | 内联 3 段 system prompt（INITIAL / FOLLOW_UP_LAYER2 / FOLLOW_UP_LAYER3）；`generate_initial_question(weather, user_profile)`、`generate_follow_up_question(prev_q, user_response, question_layer, history, face_emotion, voice_emotion)`；环境信息（时间/星期/时段）自动生成；情绪上下文格式化 `_format_emotion_context`；**429/模型不可用时返回离线兜底问题**（`_offline_initial_question` / `_offline_follow_up_question`），保证流程不卡死 |
| `suggestion_service.py` | `SuggestionService` | 用 `SUGGESTION_PROMPT` 生成并解析出 `main_content/actionable_suggestions/video_keywords`（`_parse_suggestion_output` 多种容错解析）；`main_content` 缺失时 `_fallback_empathy`；429 时 `_offline_suggestion` 返回固定结构并带 `offline: True` |
| `speech_to_text.py` | `SpeechToTextService` | `transcribe_audio(path, max_retries=2)` → `(transcription, error, emotion)`；音频 base64 data-uri 传 `dashscope.MultiModalConversation.call`（`result_format="message"`、`asr_options`）；情绪取自 `response.output.choices[0].message.annotations` 的 `emotion`；注意构造函数会设置全局 `dashscope.base_http_api_url` |
| `video_service.py` | `VideoService` + 模块级函数 | `extract_audio(video_path, out_dir)`（moviepy → wav 16kHz 单声道 pcm_s16le）；`analyze_video_emotion(video_path)`（YOLO：分割模型找 face box → A/B 两模型集成平均 → 置信度>0.3 才计入；每 20 帧采样）；`EMOTION_LABELS = [angry,disgust,fear,happy,neutral,sad,surprise]`；权重路径硬编码在 `backend/weights/...`（不入库）；模型首次调用懒加载并缓存到模块全局 |
| `poem_search_service.py` | `search_poem_line(cfg, anchor, summary_text)` | 组装 query（按场景关键词标签）→ GET/POST 搜索 API → 用 dot path/`text_fields` 抽候选 → `_pick_best_line` 选出最像诗句的一句；返回 `(poem, error, query)` |
| `auth_service.py` | `AuthService` | 手机号校验（11 位）、bcrypt 哈希、创建用户、认证、生成 token、`update_user_info`（nickname/password/memory/has_onboarded/has_seen_guide） |
| `__init__.py` | — | 导出 VideoService / SpeechToTextService / OpenAIService / GuideQuestionService / SuggestionService（memory/journal 直接 import 具体模块） |

### 2.4 数据模型层（`models/`）
| 文件 | 说明 |
|------|------|
| `database.py` | `Base`、`init_database()`（mysql+pymysql 引擎 + `SessionLocal` + `create_all`）、`get_db()` FastAPI 依赖 |
| `user.py` | `User` 表模型（表名 `users`），字段见 `data-models.md` |
| `schemas.py` | 所有请求/响应 Pydantic 模型（Register/Login/UpdateProfile/Guide/Suggestion/Memory/DailySession/LimitedJournal/Transcription…） |

### 2.5 工具层（`utils/`）
- `jwt.py`：`create_access_token(data)` / `decode_access_token(token)`（读 `config.jwt`）
- `dependencies.py`：`get_current_user`（HTTPBearer → 解码 → 查 User，401 处理）

### 2.6 其他后端文件
- `run_migration_add_onboard_guide.py`、`run_backfill_onboard_guide.py`、`migrations/*.sql`：users 表新增/回填 `has_onboarded`、`has_seen_guide`
- `upload_alcheme_models.py`、`upload_to_modelscope.py`、`batch_upload_models.py`、`上传说明.md`：上传 YOLO 权重到魔搭（ModelScope）的部署辅助脚本
- `docs/*.md`：旧版接口文档（auth/guide/suggestion/video），**已不完全反映现状**，以 `.ai/api-reference.md` 为准

## 3. 前端模块地图（`frontend/`）

### 3.1 路由与页面（`app/`，Expo Router 文件路由）
| 文件 | 路由 | 职责与关键交互 |
|------|------|----------------|
| `_layout.tsx` | 根布局 | `AppProvider` 包裹；`Stack` 注册全部页面；**导航守卫**：未登录→`/auth`；未 onboard→`/onboarding`；未完成当日会话：`hasSeenGuide` 则直达 `/video-session`，否则先 `/guide`；已完成会话且处于 auth/onboarding/guide 时→`/(tabs)`。`inSessionFlow` 包含 video-session/video-result/suggestion-result/ritual-interactive/limited-journal |
| `auth.tsx` | `/auth` | 登录/注册切换表单 → `authService.login/register` → `useApp().login(token, user)` → `router.replace('/onboarding')` |
| `onboarding.tsx` | `/onboarding` | 4 步档案问卷（`mood` 单选 / `recent` 单选 / `issues` 多选 / `goal` 多选）→ 拼成 `【首次档案】...` 文本 `authService.updateProfile({memory})` → `completeOnboarding()` → `/guide` |
| `guide.tsx` | `/guide` | 21 天成长目标时间线（TIMELINE_DATA：第1天/7天/14天/21天）→ `markGuideSeen()` → `/video-session` |
| `(tabs)/_layout.tsx` | 底部 Tabs | 3 个 Tab：`index` 主页、`video-placeholder`（隐形 Tab，用悬浮按钮 `router.push('/video-session')`）、`profile` 我的 |
| `(tabs)/index.tsx` | 首页 | 情绪日历（月视图），从 `useApp().moodHistory` 读取冷暖标记；点击有记录的日子弹出气泡 → `/moment-detail`（传 `day/month/year/moodType/suggestionData`） |
| `(tabs)/profile.tsx` | 我的 | 用户信息展示、编辑昵称/密码（`authService.updateProfile`）、`resetDailySession()` 等设置、退出登录（`logout()` → `/auth`） |
| `(tabs)/video-placeholder.tsx` | — | 占位空组件（Tab 按钮被自定义悬浮按钮替换） |
| `video-session.tsx` | `/video-session` | **核心录制会话**：进入后初始化（`getInitialQuestion('晴天')`）→ expo-camera 自动录制 → `processVideo` → 记录 `ConversationRecord` → 若 layer<3 调 `getFollowUpQuestion(..., faceEmotion, voiceEmotion)` → 3 轮结束 `router.replace('/video-result', {history: JSON.stringify(history)})` |
| `video-result.tsx` | `/video-result` | 展示每轮 Q/A、语音情绪（`EMOTION_MAP` 中文映射）、面部情绪统计；`useEffect` 调 `memoryService.createDailySessionMemory(turns, token)` 写当日记忆并 `loadUserProfile()`；「限定日记」按钮 → `/limited-journal`（带 history） |
| `limited-journal.tsx` | `/limited-journal` | 进入即 `journalService.createLimitedJournal(turns)` → 展示今日一句（`poemText`/`summaryText`）+ 手账卡片（轮询 `getLimitedJournalTask` 每 2.5s 直到 `SUCCEED` 得 `imageUrl`）；`captureRef` 合日期水印 → `MediaLibrary` 存相册；「生成建议」→ 拼 transcription + emotionTags 调 `suggestionService.generateSuggestion` → `/suggestion-result`（传 `data` JSON + `moodType`） |
| `suggestion-result.tsx` | `/suggestion-result` | 展示 `main_content`、`actionable_suggestions`、`video_keywords`（可跳抖音搜索）；「炼金仪式」→ `router.push('/ritual-interactive')`；完成 → `saveMoodRecord({date, moodType, suggestion})` + `completeDailySession()` → `/(tabs)` |
| `ritual-interactive.tsx` | `/ritual-interactive` | 按 query `emotion`（默认 `anger`）分发：`AngerAnimation`（锤击原石→手收碎片→熔炉焚烧→瓶子→绿芽生长，6 phase）、`CalmAnimation`（吹风→收集→装瓶）、`PositiveAnimation`；用 `expo-av` 播放 `assets/threeanimation_v2/three_animations/sfx_*.mp3`；素材在 `assets/threeanimation_v2/three_animations` 与 `assets/threeanimation/three_animations` |
| `moment-detail.tsx` | `/moment-detail` | 历史某天详情：心情图/文案（`MOOD_DESCRIPTIONS`）+ 当日保存的 Suggestion 数据展示 |
| `voice-session.tsx` | `/voice-session` | 语音版三层会话：`voiceService.getInitialQuestion` → `expo-av` 录音 → `processVoice` → `getFollowUpQuestion(voiceEmotion)` → `/voice-result`。**无入口页面链接**（未接入主流程） |
| `voice-result.tsx` | `/voice-result` | 语音版会话总结（同 video-result，无面部情绪）；同样写 `/memory/daily`；跳 `/limited-journal` |
| `modal.tsx` | `/modal` | 模板 demo 页（无关主流程） |

### 3.2 服务层（`services/`）
| 文件 | 说明 |
|------|------|
| `api.ts` | `apiService`：封装 fetch。`API_BASE_URL`：Web 固定 `http://127.0.0.1:8000`；Native 取 `Constants.expoConfig.extra.apiBaseUrl`（`app.config.js` 当前 `http://172.20.10.3:7860`）。方法：`get/post/put/delete`（自动带 `Authorization: Bearer`）；`uploadFile(endpoint, file, fieldName='video', token, timeout=120000)`（FormData；视频接口传 180000） |
| `auth.ts` | `authService`：register / login / getProfile / updateProfile；含 User 等 TS 类型 |
| `video.ts` | `videoService`：getInitialQuestion / getFollowUpQuestion（可带 faceEmotion、voiceEmotion）/ transcribeVideo / processVideo（推荐，3 分钟超时）/ analyzeVideoEmotion |
| `voice.ts` | `voiceService`：getInitialQuestion / getFollowUpQuestion（仅 voiceEmotion）/ processVoice（字段名 `audio`，2 分钟超时） |
| `suggestion.ts` | `suggestionService.generateSuggestion(transcription, emotionTags, token)` |
| `memory.ts` | `memoryService.createDailySessionMemory(conversationHistory, token, moodType?, occurredAt?)` |
| `journal.ts` | `journalService.createLimitedJournal(turns, token)` / `getLimitedJournalTask(taskId, token)` |

### 3.3 全局状态（`context/AppContext.tsx`）
- 状态：`isLoggedIn`、`profileSynced`、`hasOnboarded`、`hasDailySession`、`hasSeenGuide`、`user`、`token`、`isLoading`、`moodHistory`（`Record<dateStr, MoodRecord>`）
- 方法：`login`、`logout`、`completeOnboarding`、`completeDailySession`、`resetDailySession`、`markGuideSeen`、`loadUserProfile`、`saveMoodRecord`
- 持久化：AsyncStorage（keys 见 `data-models.md`）；启动时 `restoreSession()` 会用 token 调 `getProfile` 同步服务端状态

### 3.4 其他前端目录
- `components/`：`themed-text.tsx`、`themed-view.tsx`、`toast.tsx`、`haptic-tab.tsx`、`hello-wave.tsx`、`parallax-scroll-view.tsx`、`external-link.tsx`、`ui/`（collapsible、icon-symbol）
- `constants/theme.ts`、`hooks/use-color-scheme.ts(.web)`、`hooks/use-theme-color.ts`
- `assets/`：
  - `images/`：`good-emo.png` / `mid-emo.png` / `bad-emo.png`（心情图）、icon/splash 等
  - `videos/`：`good.mp4` / `mid.mp4` / `bad.mp4`
  - `threeanimation_v2/`：仪式动画 PNG 序列 + 音效 mp3（`three_animations/`）、ios 预览资源与 `index.html`；`threeanimation/` 为旧版素材（部分仍在 ritual-interactive 使用：`calm_*` 等）
- `app.config.js`：Expo 配置（权限、插件、`extra.apiBaseUrl`）
- `tsconfig.json`：路径别名 `@/*` → `./*`；strict

## 4. 关键数据流（谁用谁）

```
视频文件 ──(/video/process)──▶ transcription + voice_emotion + face_emotion
   │                                │
   │                                ├─▶ /guide/follow-up（调整追问语气/方向）
   │                                ├─▶ /memory/daily（当日摘要 → users.memory）
   │                                └─▶ 前端拼 emotion_tags → /suggestion/generate
   │
三轮 conversation_history ──▶ /journal/limited（summary_text + image_prompt + poem + task_id）
                          └──▶ /suggestion/generate（main_content + actionable_suggestions + video_keywords）

users.memory（【首次档案】+【长期画像】+【近期摘要】）──▶ /guide/initial（user_profile 个性化）
```
