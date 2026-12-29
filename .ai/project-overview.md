# 项目概览（产品 · 流程 · 技术栈 · 运行）

## 1. 产品定位

Alcheme 是一个 **AI 情绪健康练习工具**（"AI 情绪炼金"）：
- **三层递进式情绪引导**：事件探索（Layer 1）→ 感受细化（Layer 2）→ 情绪认知/分类（Layer 3）
- **多模态情绪识别**：视频面部情绪（YOLO 本地模型）+ 语音情绪（DashScope ASR 返回）+ 文字内容（LLM）
- **个性化输出**：限定日记（今日一句诗 + AI 手账卡片图）、情绪调节建议、推荐视频关键词、炼金仪式互动
- **长期记忆**：每日会话摘要写入 `users.memory`，反哺下一次引导问题（个性化）
- **情绪日历**：首页展示每日心情记录（本地保存），可查看历史详情

## 2. 核心用户流程（当前前端实际实现）

```
认证 auth.tsx（注册/登录）
  → onboarding.tsx（4 步首次档案：当前情绪/近一周波动/困扰问题/期望目标 → 写入 users.memory 的「【首次档案】」）
  → guide.tsx（21 天成长目标时间线引导页 → markGuideSeen）
  → video-session.tsx（核心会话，见下）
  → video-result.tsx（会话总结页；自动调用 /memory/daily 写当日记忆）
  → limited-journal.tsx（进入即调 /journal/limited 生成「今日一句」+ 手账图 task；轮询出图；可下载到相册）
  → suggestion-result.tsx（点「生成建议」调 /suggestion/generate 后进入；展示建议/小事/关键词）
  → ritual-interactive.tsx（「击碎情绪原石」互动仪式）
  → 返回首页 (tabs)/index.tsx 情绪日历
```

### video-session.tsx 三层会话细节
1. `videoService.getInitialQuestion('晴天', token)` → Layer 1 问题
2. 自动调用摄像头录制 → `videoService.processVideo(uri, token)`（一次上传，返回 `transcription + voice_emotion + face_emotion(+meta)`）
3. 生成 `ConversationRecord { question, answer, layer, voiceEmotion, faceEmotion, faceEmotionMeta }`，追加到 history
4. 若 `layer < 3` → `videoService.getFollowUpQuestion(prevQ, answer, layer, token, faceEmotion, voiceEmotion)` 拿下一题（传入本段面部/语音情绪用于调整追问）；否则跳 `/video-result?history=<JSON>`
5. 出错会 `completeDailySession()` 并回首页

### 其他页面
- `(tabs)/index.tsx`：情绪日历（月视图），点击有记录的日期 → `/moment-detail`（展示当天心情类型 + Suggestion 数据）
- `(tabs)/profile.tsx`：个人资料、昵称/密码编辑、退出登录等设置
- `(tabs)/_layout.tsx`：底部 Tab（主页、中间悬浮录制按钮 → `/video-session`、我的）
- `voice-session.tsx` / `voice-result.tsx`：语音版流程（`/api/v1/voice/process` 替代视频，无面部情绪）。**当前无任何页面链接到它们**，属于已实现未接入主流程。
- `ritual-interactive.tsx`：按路由参数 `emotion` 切换三个动画组件（默认 `anger`；`calm` → CalmAnimation；其余 → PositiveAnimation）。目前只有 suggestion-result 无参跳转 → 默认 anger。

## 3. 技术栈

### 后端（`backend/`）
- Python 3.12（`pyproject.toml`），包管理 **uv**；FastAPI + Uvicorn
- 数据库：MySQL（SQLAlchemy ORM + pymysql），连接池默认 5
- LLM：**LangChain**（`langchain-openai` 的 `ChatOpenAI` + `ChatPromptTemplate`），统一走 `config.openai`（支持 DeepSeek 兼容 `base_url` 如 ModelScope 推理）
- 语音转写：阿里云 **DashScope**（`dashscope.MultiModalConversation.call`，模型 `qwen3-asr-flash`，同时返回语音情绪 annotation）
- 视频处理：`moviepy` 提音频（16kHz 单声道 wav）；`ultralytics YOLO` + `opencv` 做面部情绪（3 个本地权重，每 20 帧采样）
- 文生图：ModelScope 异步图像生成 API（`Qwen/Qwen-Image`，1024x1536）
- 诗搜索：可配置的外部搜索 API（`poem_search`），失败时 LLM 兜底
- 认证：JWT（python-jose HS256，默认 7 天），bcrypt 密码哈希（passlib）

### 前端（`frontend/`）
- React Native **0.81.5** + **Expo ~54**（`react` 19.1.0），React Compiler 开启
- **Expo Router ~6** 文件路由（`app/` 目录），`typedRoutes` 开启
- 状态：React Context（`context/AppContext.tsx`）+ `@react-native-async-storage/async-storage`
- 动画/交互：`react-native-reanimated`、`expo-camera`（录制视频）、`expo-av`（音频/音效）、`expo-media-library`（存相册）、`react-native-view-shot`（手账卡片截图合成）、`react-native-svg`、`expo-linear-gradient`、`expo-blur` 等

## 4. 外部服务与配置

| 服务 | 用途 | 配置块（`config.example.yml`） | 关键项 |
|------|------|------------------------------|--------|
| OpenAI 兼容 LLM | 引导问题、建议、记忆摘要、限定日记文案、诗句兜底 | `openai` | `api_key`、`model`（示例 DeepSeek-V3.2）、`temperature`、`max_tokens`、`base_url` |
| DashScope ASR | 视频/音频转文字 + 语音情绪 | `speech_to_text` | `api_key`、`base_url`（新加坡/北京地域不同）、`model: qwen3-asr-flash` |
| ModelScope 文生图 | 手账卡片图（异步任务） | `modelscope_image`（可选，key 缺省回退 `openai.api_key`） | `base_url` 默认 `https://api-inference.modelscope.cn/`、`model: Qwen/Qwen-Image`、`size: 1024x1536` |
| 诗搜索 API | 限定日记「今日一句」 | `poem_search`（可选） | `base_url`、`method`、`items_path`、`text_fields`、`llm_model` |
| MySQL | 用户表 | `database` | host/port/database/user/password |
| JWT | 认证 | `jwt` | `secret_key`、`algorithm`、`access_token_expire_minutes`（10080=7天） |
| 本地 YOLO 权重 | 面部情绪 | 无配置（硬编码路径） | `backend/weights/Yolo-FaceEmotionAI/models/yolo11n-seg.pt`、`backend/weights/YOLO/modelA_yolo11s_96.pt`、`modelB_yolo11s_128.pt` |

## 5. 运行方式

### 后端
```bash
cd backend
uv sync                         # 安装依赖
cp config.example.yml config.yml  # 并填写密钥（config.yml 不入 git）
uv run main.py                  # 默认 0.0.0.0:7860；HOST/PORT 环境变量可覆盖
```
- 启动时：加载配置 → `init_database()`（建表）→ 创建 `config.upload.temp_dir`（默认 `./temp`）
- 无 `config.yml` 也可运行（使用默认结构 + 环境变量，见 `conventions.md`）

### 前端
```bash
cd frontend
npm install
npx expo run:ios / run:android / start --web   # package.json: ios / android / web / lint
```
- Native 的 API 地址来自 `frontend/app.config.js` → `expo.extra.apiBaseUrl`（当前写死为内网 IP `http://172.20.10.3:7860`）
- Web 端固定 `http://127.0.0.1:8000`（`services/api.ts`）

### 数据库初始化 / 迁移
- 新库：启动时 SQLAlchemy `Base.metadata.create_all` 自动建表（`users` 表）
- 老库加字段：`migrations/add_has_onboarded_has_seen_guide.sql` 或运行 `uv run run_migration_add_onboard_guide.py`
- 回填老用户为已完成档案/已看引导：`uv run run_backfill_onboard_guide.py`

### Docker（部署，魔搭创空间）
- 根目录 `Dockerfile`：基于 Python 3.10 镜像（注意与 pyproject 的 3.12 声明不一致），暴露 7860，`python -u main.py`；容器内用环境变量提供密钥
