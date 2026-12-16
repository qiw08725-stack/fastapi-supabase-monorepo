# FastAPI + Supabase Monorepo

两人协作全栈项目脚手架：后端 FastAPI + Supabase (PostgreSQL)，
部署到 Render 或 Zeabur；前端为 Vue 3 + Vite，部署到 Vercel / Cloudflare Pages。

```text
project-root/
├── .gitignore
├── README.md
├── render.yaml            # Render Blueprint 一键部署（rootDir: backend）
├── backend/
│   ├── .env.example       # 脱敏环境变量模板（复制为 .env 使用）
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py         # 从 DATABASE_URL 读取连接串，绑定 Base.metadata
│   │   ├── script.py.mako
│   │   └── versions/      # 迁移脚本（含初始迁移 0001_create_items）
│   └── app/
│       ├── main.py        # FastAPI 入口：CORS、/health、路由挂载
│       ├── database.py    # SQLAlchemy 引擎：连接池 + 休眠重连
│       ├── models.py      # ORM 模型（示例表 Item）
│       ├── schemas.py     # Pydantic 请求/响应模型
│       └── routers/
│           └── items.py   # 示例 CRUD：/api/items
└── frontend/              # Vue 3 + Vite（详见 frontend/README.md）
    ├── .env.example       # VITE_API_BASE_URL 模板
    ├── vercel.json        # Vercel SPA 路由重写（防刷新 404）
    └── src/               # 路由、Axios 封装、联调测试首页
```

## 1. Supabase 建库与连接串

1. 打开 [Supabase](https://supabase.com) → New project，记住创建时设置的
   数据库密码（忘了可在 Project Settings → Database 里重置）。
2. 进入 Project Settings → Database → Connection string → URI，
   复制连接串。两种 Pooler 的区别：
   - **Session Pooler（端口 5432，推荐）**：走 IPv4，行为接近直连，
     Alembic 迁移 DDL 安全，Render/Zeabur 首选。
   - **Transaction Pooler（端口 6543）**：连接复用率更高，但不支持
     服务端预处理语句。本脚手架检测到 6543 时会自动传
     `prepare_threshold=None` 禁用预处理语句（见 `app/database.py`
     与 `alembic/env.py`），可直接使用。
3. 把连接串协议改成 `postgresql+psycopg://`（代码也会自动纠正
   `postgresql://` / `postgres://` 前缀）。密码含 `@ : / ? #` 等特殊
   字符时必须先 URL 编码（如 `@` → `%40`）。
4. 连接串只放进本地 `backend/.env` 和部署平台 Dashboard 的环境变量，
   **严禁提交到 Git**（`.gitignore` 已拦截 `.env`，但不要强行 add）。

连接池参数（`backend/app/database.py`）：`pool_pre_ping=True` 防止
免费容器休眠唤醒后拿到已断开的连接；`pool_size=5, max_overflow=2`
避免超出 Supabase 免费版连接数上限。

## 2. 本地运行后端

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # 然后编辑 .env，填入真实 DATABASE_URL
alembic upgrade head        # 创建 items 表
uvicorn app.main:app --reload --port 8000
```

验证：

- 健康检查：<http://localhost:8000/health> → `{"status":"ok"}`
- 数据库连通：<http://localhost:8000/health/db>
- 接口文档：<http://localhost:8000/docs>
- 示例 CRUD：`POST/GET /api/items`、`GET/PUT/PATCH/DELETE /api/items/{id}`

## 3. 数据库迁移工作流（改表必读）

改了 `app/models.py` 之后：

```bash
cd backend
alembic revision --autogenerate -m "describe the change"
# 打开 alembic/versions/ 下新生成的脚本，人工检查 upgrade/downgrade
alembic upgrade head
```

迁移脚本必须随代码一起提交。线上部署时启动命令会自动执行
`alembic upgrade head`，所以**不要**在生产库手动改表结构；
两人同时改模型时，先合并迁移再部署，避免出现两个 head。

## 4. 两人协作分支规范

- `main`：可部署分支，只接受 PR 合并，禁止直接 push。
  Render/Zeabur 的自动部署监听 `main`。
- `develop`（可选）：日常集成分支；两人小项目也可以省略，
  功能分支直接 PR 到 `main`。
- 功能分支命名：`feature/<简短描述>`，如 `feature/user-login`；
  修复分支：`fix/<简短描述>`，如 `fix/cors-origin`。
- 一人一个功能分支，互不直接改对方分支；需要协作时先沟通再 push。
- 开工前先同步：`git checkout main && git pull`，再切新分支。
- 提交信息用祈使句说明做了什么，如 `Add item search endpoint`；
  一次提交只做一件事，迁移脚本与模型改动放同一次提交。
- PR 流程：推送功能分支 → 开 PR 到 `main` → 另一人 review 并在
  本地或预览环境验证 → 合并后删除功能分支。
- 冲突处理：谁的 PR 先合并，另一人负责把最新 `main` 合进自己分支
  并解决冲突、重跑迁移检查后再请求 review。
- 密钥纪律：`.env` 永不入库；新环境变量先加进 `.env.example`
  （脱敏占位）并在 PR 描述里提醒对方同步本地与平台配置。

## 5. 部署到 Render（Blueprint）

1. 把仓库推送到 GitHub/GitLab。
2. Render Dashboard → New + → Blueprint → 选择本仓库，
   Render 会读取根目录 `render.yaml`（服务 rootDir 指向 `backend/`）。
3. 按提示填入环境变量：
   - `DATABASE_URL`：Supabase 连接串（Session Pooler 5432 推荐）。
   - `ALLOWED_ORIGINS`：前端域名，逗号分隔，如
     `http://localhost:5173,https://your-frontend.vercel.app`。
4. 点击 Apply，等待构建完成。构建命令 `pip install -r requirements.txt`，
   启动命令 `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   会先同步表结构再启动服务，健康检查路径为 `/health`。
5. 打开分配的 `https://<service>.onrender.com/health` 验证，
   再访问 `/docs` 试调用 `/api/items`。
6. 之后每次合并到 `main` 会自动重新部署（含迁移）。

注意：Render 免费实例闲置会休眠，首次请求有冷启动延迟；
`pool_pre_ping=True` 保证唤醒后数据库连接自动恢复。

## 6. 部署到 Zeabur（手动配置）

1. Zeabur → Create Project → Deploy from GitHub，选择本仓库。
2. 服务设置中把 **Root Directory** 设为 `backend`。
3. 构建命令：`pip install -r requirements.txt`。
4. 启动命令：
   `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   （Zeabur 会注入 `PORT` 环境变量，不要写死端口。）
5. 在 Variables 中添加 `DATABASE_URL` 与 `ALLOWED_ORIGINS`
   （逗号分隔多个前端域名）。
6. 绑定/生成域名后访问 `https://<your-domain>/health` 验证，
   并把前端域名补进 `ALLOWED_ORIGINS` 后重新部署。

## 7. 环境变量一览

| 变量 | 位置 | 说明 |
| --- | --- | --- |
| `DATABASE_URL` | backend / 平台 Dashboard | Supabase 连接串，`postgresql+psycopg://` 前缀 |
| `ALLOWED_ORIGINS` | backend / 平台 Dashboard | CORS 白名单，逗号分隔，默认含 `http://localhost:5173` |
| `VITE_API_BASE_URL` | frontend/.env.local | 前端调用的后端地址，禁止放任何密钥 |
| `PORT` | 平台自动注入 | uvicorn 监听端口，不要手动设置 |
