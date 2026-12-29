# .ai — Alcheme 项目知识库（给 AI 的结构化索引）

本目录保存「以代码为准」的项目结构、业务流程、API、数据模型与开发约定，便于 AI 在后续对话中快速定位文件、避免被过时文档误导。

> 所有内容基于当前仓库代码（`alcheme3.0/`）核对整理。若代码变更，请同步更新本目录。

## 项目一句话

Alcheme 是一个 AI 情绪健康练习工具：用户每天录制 3 段视频（或语音）回答三层递进引导问题 → AI 转录文字 + 识别语音/面部情绪 → 生成"限定日记"（今日一句诗 + 手账卡片）→ 生成个性化建议与推荐视频关键词 → 情绪日历回顾。后端 FastAPI + MySQL，前端 React Native (Expo Router)。

## 文档索引

| 文档 | 内容 | 什么时候读 |
|------|------|------------|
| [project-overview.md](./project-overview.md) | 产品定位、用户完整流程、技术栈、运行方式、外部服务 | 想理解"这个项目是干什么的 / 怎么跑起来" |
| [architecture.md](./architecture.md) | 前后端分层、目录与文件职责地图、页面路由与导航守卫、模块调用关系 | 想找"某个功能在哪个文件" |
| [api-reference.md](./api-reference.md) | 全部 HTTP API 速查（路径、鉴权、入参、出参、实现文件） | 改接口 / 对接前后端 / 排查请求问题 |
| [data-models.md](./data-models.md) | MySQL 表、users.memory 分层格式、本地 JSON 存储、Pydantic schemas、AsyncStorage | 改数据结构 / 改记忆逻辑 |
| [conventions.md](./conventions.md) | 开发规范、配置与环境变量、已知坑点、旧文档与代码的差异 | 动手改代码前必读 |

## 仓库目录总览

```
alcheme3.0/
├── backend/                   # FastAPI 后端（uv 管理，Python 3.12）
│   ├── main.py                # 应用入口：CORS、路由注册、启动初始化（端口 7860）
│   ├── config.py              # 配置单例加载器（config.yml + 环境变量覆盖）
│   ├── config.example.yml     # 配置模板（复制为 config.yml 使用）
│   ├── prompts.py             # 各场景 LLM 提示词常量（SUGGESTION_PROMPT / LIMITED_JOURNAL_PROMPT 等）
│   ├── routers/               # 路由层：auth / guide / video / voice / suggestion / memory / journal / health
│   ├── services/              # 业务服务层：LLM 调用、ASR、YOLO 视频分析、诗搜索
│   ├── models/                # SQLAlchemy User 表、数据库连接、Pydantic schemas
│   ├── utils/                 # JWT 工具 + FastAPI 依赖（get_current_user）
│   ├── docs/                  # 旧版 API 文档（部分已过时，以 api-reference.md 为准）
│   ├── migrations/            # 手工 SQL 迁移
│   ├── run_migration_add_onboard_guide.py / run_backfill_onboard_guide.py  # 一次性迁移脚本
│   ├── upload_*.py / batch_upload_models.py  # 上传模型权重到魔搭的辅助脚本（部署用）
│   └── 上传说明.md
├── frontend/                  # React Native + Expo（expo-router 文件路由）
│   ├── app/                   # 页面（文件即路由）
│   ├── services/              # 前端 API 封装（api.ts + 各业务 service）
│   ├── context/AppContext.tsx # 全局状态（登录、onboard、每日会话、心情记录）
│   ├── components/ constants/ hooks/   # UI 基础组件、主题、hooks
│   └── assets/                # 图片、视频（good/mid/bad.mp4）、仪式动画素材（threeanimation_v2）
├── docs/系统流程图_输入输出说明.md  # 输入→处理→输出说明（较完整，仍以代码为准）
├── PRD_产品需求文档.md          # 产品需求文档（部分接口已演进）
├── API密钥获取指南.md / MySQL下载链接-最新可用.md
├── Dockerfile / Dockerfile.test  # 后端容器化（魔搭创空间部署用，端口 7860）
└── .ai/                         # 本知识库
```

## 常见任务 → 去哪改（速查）

| 任务 | 位置 |
|------|------|
| 引导问题生成逻辑 / prompt | `backend/services/guide_question_service.py`（内联 system prompt），调用方 `routers/guide.py` |
| 建议生成 prompt / 解析 | `backend/prompts.py` 的 `SUGGESTION_PROMPT` + `backend/services/suggestion_service.py` |
| 限定日记（今日一句 + 手账图） | `backend/routers/journal.py` + `backend/prompts.py` 的 `LIMITED_JOURNAL_PROMPT` + `services/poem_search_service.py` |
| 视频转录 / 语音情绪 | `backend/routers/video.py`、`backend/routers/voice.py` → `services/speech_to_text.py` |
| 面部情绪（YOLO） | `backend/services/video_service.py`（权重在 `backend/weights/`，不入库） |
| 长期记忆 / 当日摘要 | `backend/routers/memory.py`（`users.memory` 分层文本 + `backend/memory/user_{id}.json`） |
| 新增后端 API | `backend/routers/` 新建 → `routers/__init__.py` 导出 → `main.py` 注册；模型放 `models/schemas.py` |
| 新增前端页面 | `frontend/app/xxx.tsx`（自动成为路由）→ 在 `app/_layout.tsx` 加 `Stack.Screen` 与守卫逻辑 |
| 前端调接口 | `frontend/services/*.ts`；基础 URL 见 `frontend/services/api.ts` + `frontend/app.config.js` |
| 会话录制流程（3 层问答） | `frontend/app/video-session.tsx`（视频）/ `voice-session.tsx`（语音，未接入入口） |
| 炼金仪式互动动画 | `frontend/app/ritual-interactive.tsx` + `frontend/assets/threeanimation_v2/three_animations/` |
| 配置 / API key | `backend/config.yml`（模板 `config.example.yml`）或环境变量，见 `conventions.md` |

## 关键速记

- 所有业务 API 前缀 `/api/v1`，除 `/`、`/health`、`/auth/register`、`/auth/login` 外都需要 `Authorization: Bearer <JWT>`。
- 后端默认监听 `0.0.0.0:7860`；前端 Web 固定连 `http://127.0.0.1:8000`（见 `api.ts`），Native 连 `app.config.js` 的 `extra.apiBaseUrl`。
- 前端主流程：`auth` → `onboarding` → `guide`（21天目标）→ `video-session`（3 轮录制）→ `video-result`（会话总结，同时写当日记忆）→ `limited-journal`（手账）→ `suggestion-result`（建议）→ `ritual-interactive`（仪式）→ 首页日历。
- 页面间通过路由 params 传 `history`（JSON 字符串）等数据；用户状态用 `context/AppContext.tsx` + AsyncStorage。
- 语音版页面 `voice-session.tsx` / `voice-result.tsx` 已实现但当前无入口（未接入主流程）。
