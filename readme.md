# Alcheme — AI 情绪炼金

Alcheme 是一款 AI 情绪健康练习工具：通过**三层递进式情绪引导**与**多模态情绪识别**（面部 / 语音 / 文字），生成限定日记手账、个性化情绪调节建议与炼金仪式互动，并把每次会话沉淀为长期记忆，反哺下一次对话。

## 核心功能

- **三层递进式情绪引导**：事件探索（Layer 1）→ 感受细化（Layer 2）→ 情绪认知（Layer 3）
- **多模态情绪识别**
  - 面部情绪：本地 YOLO 双模型集成（每 20 帧采样）
  - 语音情绪：阿里云 DashScope 转写同时返回情绪标注
  - 文本内容：LLM 结合上下文理解
- **限定日记**：AI 生成「今日一句」诗句 + 手账卡片图（ModelScope 异步文生图，1024x1536），可保存到相册
- **个性化建议**：`main_content` 主建议 + `actionable_suggestions` 可执行小事 + `video_keywords` 视频关键词
- **炼金仪式互动**：击碎情绪原石动画（愤怒 / 平静 / 积极三种动画）与音效
- **情绪日历**：月视图回顾每日心情记录
- **长期记忆**：`users.memory` 分层存储（首次档案 + 长期画像 + 近期摘要），用于个性化引导
- **韧性兜底**：LLM 限流 / 不可用时返回离线引导问题与固定结构建议，避免流程卡死

## 用户流程

```
认证 → 首次档案(onboarding) → 21 天成长目标(guide) → 视频录制会话(3 轮)
  → 会话总结(video-result，写入当日记忆) → 限定日记(limited-journal)
  → 个性化建议(suggestion-result) → 炼金仪式(ritual-interactive) → 首页情绪日历
```

## 技术栈

| 层 | 技术 |
|----|------|
| 前端 | React Native 0.81 + Expo ~54 + Expo Router ~6，TypeScript，Context API + AsyncStorage |
| 后端 | Python 3.12 + FastAPI + Uvicorn，SQLAlchemy + MySQL（pymysql），uv 包管理 |
| LLM | LangChain（`langchain-openai` 的 `ChatOpenAI`），OpenAI 兼容接口（支持 DeepSeek / ModelScope） |
| 语音 | 阿里云 DashScope SDK（`qwen3-asr-flash`，转写 + 语音情绪） |
| 视觉 | `ultralytics` YOLO + OpenCV（面部情绪），`moviepy` 提取音频（wav 16kHz） |
| 文生图 | ModelScope 异步图像生成 API（`Qwen/Qwen-Image`） |
| 认证 | JWT（python-jose HS256，默认 7 天）+ bcrypt 密码哈希 |

## 目录结构

```
alcheme3.0/
├── backend/                       # FastAPI 后端
│   ├── main.py                    # 入口（默认 0.0.0.0:7860）
│   ├── config.py                  # 配置加载（config.yml + 环境变量覆盖）
│   ├── config.example.yml         # 配置模板
│   ├── prompts.py                 # 提示词（建议 / 限定日记 / 兼容旧版）
│   ├── routers/                   # auth / guide / video / voice / suggestion / memory / journal / health
│   ├── services/                  # LLM / ASR / YOLO / 诗搜索 / 认证 业务逻辑
│   ├── models/                    # SQLAlchemy User、Pydantic schemas、数据库连接
│   ├── utils/                     # JWT 编解码、get_current_user 依赖
│   ├── migrations/                # 数据库迁移 SQL
│   ├── run_migration_add_onboard_guide.py
│   ├── run_backfill_onboard_guide.py
│   ├── upload_*_models.py         # 模型上传到 ModelScope 的辅助脚本
│   └── docs/                      # 旧版接口文档（部分已过时，以 .ai/api-reference.md 为准）
├── frontend/                      # React Native / Expo 应用
│   ├── app/                       # Expo Router 页面路由（文件即路由）
│   ├── services/                  # API 封装（api / auth / video / voice / memory / suggestion / journal）
│   ├── context/AppContext.tsx     # 全局状态与持久化
│   ├── components/ hooks/ constants/
│   ├── assets/                    # 图片、视频、仪式动画素材
│   └── app.config.js              # Expo 配置（含 extra.apiBaseUrl）
├── docs/                          # 系统流程图与输入输出说明
├── .ai/                           # AI 协作知识库（架构 / 接口 / 数据模型 / 开发约定）
├── Dockerfile                     # 容器部署（魔搭创空间）
├── PRD_产品需求文档.md
├── API密钥获取指南.md
└── readme.md
```

## 快速开始

### 环境要求

- Python 3.12 + [uv](https://docs.astral.sh/uv/)
- Node.js（Expo 54 推荐 20+）
- MySQL 8+
- 外部密钥：OpenAI 兼容 LLM API Key、阿里云 DashScope API Key、ModelScope API Key（可选）

### 1. 启动后端

```bash
cd backend
uv sync                             # 安装依赖
cp config.example.yml config.yml    # 编辑并填写密钥、数据库等配置
uv run main.py                      # 默认监听 0.0.0.0:7860（HOST / PORT 环境变量可覆盖）
```

启动时会自动建表（`users`）并创建临时目录 `./temp`。可用 `GET http://localhost:7860/health` 检查服务状态。

**面部情绪所需 YOLO 权重不在仓库内**，需放到以下路径（缺失时 `/api/v1/video/process` 会跳过面部情绪但不阻断，`/api/v1/video/emotion` 会报错）：

```
backend/weights/Yolo-FaceEmotionAI/models/yolo11n-seg.pt
backend/weights/YOLO/modelA_yolo11s_96.pt
backend/weights/YOLO/modelB_yolo11s_128.pt
```

### 2. 启动前端

```bash
cd frontend
npm install
npm run ios          # 或 npm run android / npm run web / npx expo start
```

- 真机 / 模拟器的 API 地址来自 `frontend/app.config.js` → `expo.extra.apiBaseUrl`（当前为内网地址，换网络环境后需修改）
- Web 端 API 地址固定在 `frontend/services/api.ts`（`http://127.0.0.1:8000`）；若后端使用默认 7860 端口，需统一其中一处
- 开发检查：`npm run lint`（expo lint）

## 配置说明

`backend/config.yml` 由 `config.example.yml` 复制而来（**不要提交到 git**）：

| 配置块 | 用途 | 关键项 |
|--------|------|--------|
| `openai` | OpenAI 兼容 LLM：引导问题、建议、记忆摘要、限定日记文案、诗句兜底 | `api_key`、`model`、`base_url`、`temperature`、`max_tokens` |
| `speech_to_text` | 阿里云 DashScope 语音转写 + 语音情绪 | `api_key`、`base_url`（新加坡 / 北京地域不同）、`model: qwen3-asr-flash` |
| `modelscope_image`（可选） | 手账卡片图（异步任务） | `base_url`、`model: Qwen/Qwen-Image`、`size: 1024x1536`；key 缺省回退 `openai.api_key` |
| `poem_search`（可选） | 限定日记「今日一句」诗句搜索 | `base_url`、`method`、`items_path`、`text_fields`；失败回退 LLM / 摘要 |
| `database` | MySQL 连接 | `host`、`port`、`database`、`user`、`password` |
| `jwt` | 认证 | `secret_key`、`algorithm`、`access_token_expire_minutes`（10080 = 7 天） |
| `upload` | 上传限制 | `temp_dir`、`max_file_size`、`allowed_video_formats` |

部署时可用环境变量覆盖敏感项：`OPENAI_KEY`、`SPEECH_TO_TEXT_KEY`、`JWT_SECRET_KEY`、`DATABASE_PASSWORD`、`MODELSCOPE_IMAGE_KEY`、`POEM_SEARCH_KEY`，以及监听地址 `HOST`、`PORT`。

各 API 密钥的申请步骤见 [API密钥获取指南.md](./API密钥获取指南.md)。

## API 概览

业务接口统一前缀 `/api/v1`，响应格式 `{success, message, data}`；除注册 / 登录外均需 `Authorization: Bearer <token>`。

| 模块 | 端点 | 说明 |
|------|------|------|
| 健康检查 | `GET /`、`GET /health` | 服务状态 |
| 认证 | `POST /api/v1/auth/register`、`POST /api/v1/auth/login`、`GET /api/v1/auth/profile`、`PUT /api/v1/auth/profile` | 注册、登录、资料与记忆读写 |
| 引导 | `POST /api/v1/guide/initial`、`POST /api/v1/guide/follow-up` | 三层引导问题（支持传入面部 / 语音情绪） |
| 视频 | `POST /api/v1/video/process`、`POST /api/v1/video/transcribe`、`POST /api/v1/video/emotion` | 一次上传返回转录 + 语音情绪 + 面部情绪 |
| 语音 | `POST /api/v1/voice/process`、`POST /api/v1/voice/transcribe` | 音频版流程（后端已实现，前端暂未接入主流程） |
| 建议 | `POST /api/v1/suggestion/generate` | 生成情绪调节建议 |
| 记忆 | `POST /api/v1/memory/events`、`GET /api/v1/memory/events`、`POST /api/v1/memory/daily` | 事件记忆、当日摘要与长期画像 |
| 限定日记 | `POST /api/v1/journal/limited`、`GET /api/v1/journal/limited/task/{task_id}` | 今日一句 + 手账图异步生成任务 |

完整请求 / 响应字段见 [.ai/api-reference.md](./.ai/api-reference.md)。

## 数据库

- 首次启动自动建表（表 `users`，含 `memory` 文本、`has_onboarded`、`has_seen_guide`）
- 老库升级：

```bash
cd backend
uv run run_migration_add_onboard_guide.py   # 新增 has_onboarded / has_seen_guide 字段
uv run run_backfill_onboard_guide.py        # 回填老用户为已完成档案 / 已看引导
```

## Docker 部署

根目录提供 `Dockerfile`（面向魔搭创空间），使用 `requirements.txt` 安装依赖、暴露 `7860` 端口，通过环境变量注入密钥：

```bash
docker build -t alcheme .
docker run -p 7860:7860 \
  -e OPENAI_KEY=... -e SPEECH_TO_TEXT_KEY=... \
  -e DATABASE_PASSWORD=... -e JWT_SECRET_KEY=... \
  alcheme
```

> 注意：`Dockerfile` 基于 Python 3.10 镜像，与 `pyproject.toml` 声明的 `>=3.12` 不一致，部署时留意。

## 开发提示与已知事项

- **以代码与 `.ai/` 为准**：`PRD_产品需求文档.md` 与 `backend/docs/*.md` 为早期文档，部分端点 / 字段已过时
- `voice-session.tsx` / `voice-result.tsx` 已实现但当前没有入口链接（未接入主流程）
- `ritual-interactive.tsx` 由 `suggestion-result.tsx` 无参跳转，`emotion` 默认 `anger`（传 `calm` 或其他值可切换动画）
- 前端 `moodHistory` 仅存 AsyncStorage 本地，不来自后端；`has_daily_session` 跨天不会自动重置
- 后端依赖锁定 `bcrypt>=3.2.0,<4.0.0`（与 passlib 兼容），升级需谨慎
- `backend/memory/`（事件记忆，本地 JSON）与 MySQL `users.memory`（长期画像）是两套存储

## 项目文档

| 文档 | 说明 |
|------|------|
| [.ai/README.md](./.ai/README.md) | AI 协作知识库总索引：常见任务去哪改、目录速查 |
| [.ai/project-overview.md](./.ai/project-overview.md) | 产品定位、用户流程、技术栈、运行方式 |
| [.ai/architecture.md](./.ai/architecture.md) | 架构与前后端模块地图 |
| [.ai/api-reference.md](./.ai/api-reference.md) | 全部 API 与前端 service 映射 |
| [.ai/data-models.md](./.ai/data-models.md) | 数据模型、存储格式、路由参数 |
| [.ai/conventions.md](./.ai/conventions.md) | 开发约定、配置与已知坑点 |
| [docs/系统流程图_输入输出说明.md](./docs/系统流程图_输入输出说明.md) | 系统流程图与输入输出说明 |
| [PRD_产品需求文档.md](./PRD_产品需求文档.md) | 产品需求文档 |
| [API密钥获取指南.md](./API密钥获取指南.md) | 各类 API Key 申请步骤 |
