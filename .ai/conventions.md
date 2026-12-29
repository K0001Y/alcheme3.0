# 开发约定、配置与注意事项

## 1. 后端开发规范

- 包管理：**uv**；Python 3.12（`pyproject.toml`）；启动命令 `uv run main.py`
- 分层结构：`routers/`（参数校验、鉴权依赖、HTTPException、临时文件清理）→ `services/`（业务/AI 逻辑）→ `models/`（表、schemas、DB）→ `utils/`（JWT、dependencies）；配置统一 `from config import get_config`
- 新接口步骤：`routers/xxx.py` 定义 `APIRouter(prefix="/api/v1/xxx", tags=[...])` → `routers/__init__.py` 导出 → `main.py` `include_router` → 请求/响应模型加到 `models/schemas.py`
- 需要登录的接口用 `current_user: User = Depends(get_current_user)`；响应统一 `{success, message, data}`；错误用 `HTTPException(status_code, detail)`
- LLM 调用统一用 LangChain `ChatOpenAI`（参考 `services/openai_service.py` / `guide_question_service.py` / `suggestion_service.py`），并保留：
  - `extra_body={"enable_thinking": False}`（ModelScope 网关兼容）
  - 429/限流检测 + 回退/离线兜底（避免免费推理限流导致前端卡死）
- 语音转写仍用 DashScope SDK（`services/speech_to_text.py`），**没有**走 LangChain
- 视频/音频上传：先 `await file.read()` 后校验大小，写入 `config.upload.temp_dir`，`finally` 中删除临时文件
- 事务与空值保护：更新 DB 失败时 `db.rollback()`；`getattr(user, "has_onboarded", False)` 兼容老 schema
- 注释/日志以中文为主，带 emoji 的日志在路由层常见（保留现有风格即可）

### 配置加载（`config.py`）
- `ConfigLoader` 单例：有 `backend/config.yml` 则读之，否则用内置默认结构
- 环境变量覆盖（部署/魔搭创空间用）：
  | 环境变量 | 覆盖项 |
  |----------|--------|
  | `OPENAI_KEY` | `openai.api_key` |
  | `SPEECH_TO_TEXT_KEY` | `speech_to_text.api_key` |
  | `JWT_SECRET_KEY` | `jwt.secret_key` |
  | `DATABASE_PASSWORD` | `database.password` |
  | `MODELSCOPE_IMAGE_KEY` | `modelscope_image.api_key` |
  | `POEM_SEARCH_KEY` | `poem_search.api_key` |
  | `HOST` / `PORT` | `main.py` 监听地址/端口（默认 `0.0.0.0:7860`） |
- `config.yml` **不要提交**（已 gitignore；`config.example.yml` 是模板）
- 可选配置块：`modelscope_image`、`poem_search`（缺省时 `getattr(config, ...)` 拿到 None，代码有默认回退）

### 已知坑点（后端）
- 无 `config.yml` 时用默认结构 + 环境变量也能启动，但 `database.password` 为空，调用到 DB 的接口会连接失败——本地开发先配好 MySQL
- `bcrypt` 版本被锁定 `>=3.2.0,<4.0.0`（与 passlib 兼容），升级需谨慎
- `Dockerfile` 使用 Python 3.10 镜像，而 `pyproject.toml` 声明 `>=3.12`（部署时注意）
- 视频处理链路较重：`moviepy`（ffmpeg）+ `ultralytics`/`torch` 导入在首次使用时完成；YOLO 权重不在仓库，需要放进 `backend/weights/...`（否则 `/video/process` 的面部情绪会失败但不阻断，`/video/emotion` 会报错）
- 面部情绪失败被 `/video/process` 吞掉仅日志 warning，新加逻辑时保持这个降级策略
- `speech_to_text.py` 的 `dashscope.base_http_api_url` 是**全局**设置，多个实例并发不同 base_url 时互相影响
- `video.py /transcribe` 中 OpenAI 处理文字的代码是注释掉的（保留历史），不要以为它还生效
- `memory.py` 的本地 JSON（`backend/memory/`）与 DB 是两套存储：事件记忆在本地文件，长期画像在 `users.memory`
- `users.memory` 是纯文本格式（自定义 header），修改格式需兼容旧数据（`_split_layered_memory` 已处理【长期记忆】旧格式）
- `backend/.clinerules/development.md` 与 `frontend/.clinerules/development.md` 均提示：不清楚的库/API 可用 context7 查文档

## 2. 前端开发规范

- React Native 0.81.5 + Expo ~54；`app/` 下文件即路由（Expo Router）；路径别名 `@/*` → 项目根 `frontend/`（`tsconfig.json`）
- 开发规范见 `frontend/.clinerules/development.md`：保持代码整洁、遇到不清楚的问题/报错使用 context7 查询文档
- 新增页面：在 `app/` 新建 `xxx.tsx`（默认导出组件）→ 在 `app/_layout.tsx` 增加 `<Stack.Screen name="xxx" options={{ headerShown: false }} />`；若属于会话流程，还要把 segment 加进 `inSessionFlow` 守卫判断
- API 调用统一走 `services/*.ts` → `apiService`（`services/api.ts`）：自动附加 `Authorization: Bearer <token>`；`uploadFile` 用于 multipart（FormData）
- 全局状态用 `useApp()`（`context/AppContext.tsx`）；登录态/onboard 状态/每日会话标记/心情历史都存在 Context + AsyncStorage
- 页面间数据用 `useLocalSearchParams` 读取，复杂数组用 `JSON.stringify` 放 params（如 `history`、`data`）
- 样式：`Colors[colorScheme ?? 'light']` 主题 + `ThemedText/ThemedView`；界面中大量使用 `LinearGradient`、`react-native-reanimated` 入场动画、`StyleSheet.create`
- 视频录制：`expo-camera`（`CameraView` + `useCameraPermissions/useMicrophonePermissions`）；音频：`expo-av`（`Audio`）

### 前端 API 地址（两处）
1. `frontend/app.config.js` → `expo.extra.apiBaseUrl`（当前 `http://172.20.10.3:7860`，为本机内网 IP，**换机器/网络后需改**）
2. `frontend/services/api.ts`：`Platform.OS === 'web'` 时固定 `http://127.0.0.1:8000`（注意：后端默认端口是 7860，Web 调试要么改后端 PORT=8000 要么改这里）

### 已知坑点（前端）
- `voice-session.tsx` / `voice-result.tsx` 已实现但**没有入口链接**（`_layout.tsx` 也未注册 Stack.Screen，expo-router 仍可访问，但当前流程不会到达）
- `ritual-interactive.tsx` 由 `suggestion-result.tsx` 用 `router.push('/ritual-interactive')` 跳转，未传 `emotion` 参数 → 永远默认 `AngerAnimation`（`emotion: 'calm'` 或其它值可分别触发 `CalmAnimation` / `PositiveAnimation`）
- `(tabs)/index.tsx` 的日历只展示 AsyncStorage 中的 `moodHistory`（本地数据，不来自后端），只有走到 suggestion-result 并点完成才会写入
- `has_daily_session` 存在 AsyncStorage 中，跨天不会自动重置（`resetDailySession` 仅在 profile 页手动触发）——修改"每日"逻辑时注意
- `video-session.tsx` 有大量 `console.log('🔍 [DEBUG] ...')` 调试日志和 useEffect/useFocusEffect 自动开始录制的联动逻辑（改动录制状态机时小心）
- `expo-camera` 权限、Android 明文 HTTP（`usesCleartextTraffic: true`）、iOS `NSAllowsArbitraryLoads` 已在 `app.config.js` 放开（仅开发环境）
- 依赖里有 `react-native-webview`，但当前页面未使用；`assets/threeanimation_v2/` 含 `index.html` 与 ios 预览资源（历史/预览用）
- `frontend/.env.example` 写了 `API_BASE_URL`，但代码中没有使用该环境变量（实际用 `app.config.js` 的 extra）
- 前端 `typescript` strict 模式；lint 用 `expo lint`

## 3. 数据库与数据约定

- 所有时间：后端 `datetime.now(timezone.utc)` 或 ISO 字符串；`occurred_at` 可为 null
- 情绪标签：后端模型返回英文（`angry/disgust/fear/happy/neutral/sad/surprise`）；前端 `EMOTION_MAP` 映射为中文
- 每天一次会话：前端流程按「3 轮会话 → 每日记忆摘要 → 限定日记 → 建议 → 仪式 → 完成」设计
- `users.memory` 更新入口有两个：`PUT /auth/profile`（onboarding 写【首次档案】）、`POST /memory/daily`（追加近期摘要 + 更新长期画像）

## 4. 文档可靠性说明（做修改前请以代码为准）

| 文档 | 状态 |
|------|------|
| `.ai/*.md`（本目录） | 已按当前代码核对 |
| `docs/系统流程图_输入输出说明.md` | 大部分准确（模块/输入输出说明），但未覆盖 `voice` 路由 |
| `PRD_产品需求文档.md` | 产品背景/早期接口，部分端点（如 `/video/process`、`/journal/limited`、`/voice/process`）未收录；若干字段描述已过时 |
| `backend/docs/*.md` | 旧版 API 文档，以 `.ai/api-reference.md` 为准 |
| `backend/README.md` | 准确：LLM 层为 LangChain，ASR 仍 DashScope |
