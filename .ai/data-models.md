# 数据模型与存储

## 1. MySQL 数据库

- 连接：`mysql+pymysql://{user}:{password}@{host}:{port}/{database}?charset=utf8mb4`（`models/database.py`，密码做 URL 编码）
- 初始化：`main.py` 启动时 `init_database()` 建引擎、`SessionLocal`、`Base.metadata.create_all`（新库自动建表）
- 依赖注入：`get_db()` 产出 Session（`Depends(get_db)`）

### 表 `users`（`models/user.py`）
| 字段 | 类型 | 说明 |
|------|------|------|
| `id` | BigInteger PK autoincrement | 用户 ID |
| `phone` | String(20) unique, index | 手机号（11 位数字校验在 AuthService） |
| `nickname` | String(100)，默认 `"momo"` | 昵称 |
| `password_hash` | String(255) | bcrypt 哈希 |
| `memory` | Text nullable | **用户长期记忆/画像（分层文本，见 §2）** |
| `has_onboarded` | Boolean 默认 False | 是否完成首次档案 |
| `has_seen_guide` | Boolean 默认 False | 是否已看过 21 天目标引导 |
| `created_at` / `updated_at` | DateTime server_default now() | 创建/更新时间 |

### 迁移脚本
- `migrations/add_has_onboarded_has_seen_guide.sql`：给已有 users 表加 `has_onboarded`、`has_seen_guide`
- `run_migration_add_onboard_guide.py`：执行上述 ALTER（重复列忽略）
- `run_backfill_onboard_guide.py`：批量 UPDATE 老用户两标记为 1

## 2. `users.memory` 分层文本格式（后端 memory.py 自定义约定）

由 `routers/memory.py` 的 `_split_layered_memory` / `_build_layered_memory` / `_merge_layered_memory` 维护，结构：

```
【首次档案】...（onboarding 写入，或其它无 header 的前置内容）
【长期画像】
- 要点1
- 要点2
【近期摘要】
- 2026-01-01：当日摘要
- 2026-01-02：当日摘要
```

- 常量：`PROFILE_HEADER = "【长期画像】"`、`RECENT_HEADER = "【近期摘要】"`、`LEGACY_HEADER = "【长期记忆】"`（旧格式兼容：视为近期摘要）
- `/api/v1/memory/daily` 的写入逻辑：
  1. LLM 生成当日摘要（≤80字）
  2. LLM 更新长期画像（4~8 行 `- ` 要点，≤350字，失败保留旧值）
  3. `_merge_layered_memory`：按天去重（同日替换），`keep_days=14` 天，`max_chars=2200`；超长先丢最旧摘要，再截断长期画像到 600 字
- 读取方：`/api/v1/guide/initial` 把 `current_user.memory` 整体作为 `user_profile` 注入 prompt；`/api/v1/memory/daily` 的长期画像更新 prompt 也会读取它

## 3. 本地文件存储

### 3.1 用户记忆事件 JSON（`routers/memory.py`）
- 路径：`backend/memory/user_{user_id}.json`（`backend/memory/` 被 gitignore，首次 import 时自动 `mkdir`）
- 结构：
```json
{
  "user_id": 1,
  "items": [
    {
      "id": 1,
      "type": "treasured",
      "summary": "AI生成的50字内摘要",
      "responses": ["第一轮回答", "第二轮回答"],
      "importance_label": "第三轮回答（重要度标签）",
      "emotion_tags": ["happy"],
      "occurred_at": "ISO时间或null",
      "created_at": "ISO时间"
    }
  ],
  "daily_summaries": [
    { "date": "YYYY-MM-DD", "summary": "当日摘要", "created_at": "ISO时间" }
  ]
}
```
- `daily_summaries` 仅保留最近 30 条（`/memory/daily` 写入，读写失败不影响主流程）

### 3.2 临时上传目录
- `config.upload.temp_dir` 默认 `./temp`（即 `backend/temp/`），启动时创建
- 视频/音频文件名为 `uuid4().ext`，处理完 finally 删除

### 3.3 YOLO 权重（不入 git）
```
backend/weights/Yolo-FaceEmotionAI/models/yolo11n-seg.pt   # 人脸分割/检测
backend/weights/YOLO/modelA_yolo11s_96.pt                  # 情绪模型 A (imgsz=96)
backend/weights/YOLO/modelB_yolo11s_128.pt                 # 情绪模型 B (imgsz=128)
```
`video_service.py` 硬编码这三个路径并懒加载缓存。推理：每 20 帧取 1 帧 → 分割模型 class_id==0 的框 → 裁剪人脸 → A/B 概率平均 → 置信度 > 0.3 计入；标签 `['angry','disgust','fear','happy','neutral','sad','surprise']`。

## 4. Pydantic Schemas（`models/schemas.py`）

| 模型 | 字段 |
|------|------|
| `RegisterRequest` | `phone: str`；`password: str (min_length=6)` |
| `LoginRequest` | `phone`, `password` |
| `UpdateProfileRequest` | `nickname?`, `password?(≥6)`, `memory?`, `has_onboarded?`, `has_seen_guide?` |
| `UserInfo` / `UserInfoDetail` | `user_id, phone, nickname[, memory, has_onboarded, has_seen_guide, created_at]` |
| `AuthResponse` / `LoginResponse` | `success, message, data: dict` |
| `InitialQuestionRequest` | `weather?` |
| `FollowUpQuestionRequest` | `previous_question, user_response, question_layer: int, conversation_history?: list, face_emotion?: dict, voice_emotion?: str` |
| `QuestionResponse` / `SuggestionResponse` / `TranscriptionResponse` | `success, message, data?: dict`（通用包裹） |
| `SuggestionRequest` | `transcription: str`, `emotion_tags?: list` |
| `UserMemoryCreate` | `responses: List[str]`, `importance_label: str`, `emotion_tags?: List[str]`, `occurred_at?: datetime` |
| `UserMemoryItem` | `id, summary, responses, importance_label, emotion_tags?, occurred_at?, created_at` |
| `UserMemoryListResponse` | `success, message, data?`（`data.items`） |
| `DailyConversationTurn` | `question, answer, layer: int, voice_emotion?, face_emotion?` |
| `DailySessionMemoryRequest` | `conversation_history: List[DailyConversationTurn], mood_type?, occurred_at?` |
| `DailySessionMemoryResponse` | `success, message, data?`（`daily_summary/long_profile/updated_memory/date`） |
| `LimitedJournalTurn` | `question, answer, layer: int` |
| `LimitedJournalRequest` | `conversation_history: List[LimitedJournalTurn]` |
| `LimitedJournalResponse` / `LimitedJournalTaskResponse` | `success, message, data?` |

（注：`TranscriptionData`、`VideoTranscribeRequest`、`ErrorResponse` 为早期遗留定义）

## 5. 前端本地状态（AsyncStorage + Context）

`context/AppContext.tsx` 中 AsyncStorage keys：
| key | 内容 |
|-----|------|
| `@alcheme:token` | JWT |
| `@alcheme:user` | 用户信息 JSON |
| `@alcheme:mood_history` | `Record<YYYY-MM-DD, MoodRecord>`（情绪日历数据） |
| `@alcheme:has_onboarded` | `'true'/'false'` |
| `@alcheme:has_daily_session` | `'true'`（当日会话完成标记，`resetDailySession` 仅内存置 false，不删 key） |
| `@alcheme:has_seen_guide` | `'true'/'false'` |

类型：
```ts
interface MoodRecord {
  date: string;                       // YYYY-MM-DD
  moodType: 'good' | 'mid' | 'bad';
  suggestion: SuggestionResponse;     // { main_content, actionable_suggestions, video_keywords }
}
```

服务端字段 `has_onboarded` / `has_seen_guide` 优先：`restoreSession()` 会用 `getProfile` 返回值覆盖本地标记；`completeOnboarding` / `markGuideSeen` 也会尝试 PATCH 到服务端。

## 6. 页面间路由参数（非持久化）

| 跳转 | params | 说明 |
|------|--------|------|
| `/video-result`、`/voice-result` | `history`（JSON 字符串） | `ConversationRecord[]`：`{question, answer, layer, voiceEmotion, faceEmotion, faceEmotionMeta}` |
| `/limited-journal` | `history` | 同上 |
| `/suggestion-result` | `data`（JSON 字符串）`moodType`（good/mid/bad） | `data` 为 Suggestion 响应 data |
| `/moment-detail` | `day, month, year, moodType, suggestionData`(JSON) | 来自首页日历 `moodHistory` |
| `/ritual-interactive` | `emotion?`（`anger` / `calm` / 其它 → Positive） | 目前无传参，默认 `anger` |

`faceEmotion` 结构兼容两种：`{overall_emotions, total_detections}`（新 `/video/process`）与 `{emotion_stats: {overall_emotions, total_detections}}`（旧 `/video/emotion`）。
