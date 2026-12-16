# Frontend — Vue 3 + Vite

联调测试前端：页面加载自动检测后端 `/health` 与数据库 `/health/db`，
并可直接对 `/api/items` 做增删改查，验证 前端 → FastAPI → Supabase 全链路。

## 本地开发

```bash
cd frontend
npm install
cp .env.example .env.local   # 默认指向 http://127.0.0.1:8000
npm run dev                  # http://127.0.0.1:5173
```

先启动后端（见仓库根 README），再打开页面：状态徽标显示「后端在线」
且数据库「已连接 Supabase」即联调成功。免费后端休眠时首次请求较慢，
页面会显示「唤醒中」提示，请求超时设置为 35 秒（`src/api/request.js`）。

两种本地连接方式：

- 直连（默认）：`.env.local` 里 `VITE_API_BASE_URL=http://127.0.0.1:8000`，
  依赖后端 `ALLOWED_ORIGINS` 包含 `http://localhost:5173`
  （后端默认值已包含，注意浏览器地址用 localhost 还是 127.0.0.1 要与白名单一致）。
- 代理：把 `VITE_API_BASE_URL` 留空，请求走 `vite.config.js` 的 dev proxy
  转发到 `127.0.0.1:8000`，无 CORS 问题；仅本地有效。

## 部署到 Vercel

1. Vercel → Add New → Project → 导入本 GitHub 仓库。
2. **Root Directory 选择 `frontend`**（关键，否则找不到 package.json）。
   Framework Preset 会自动识别为 Vite，构建命令 `npm run build`、
   输出目录 `dist` 保持默认。
3. Environment Variables 添加：
   `VITE_API_BASE_URL=https://<你的 Render/Zeabur 后端域名>`
   （HTTPS、末尾不带斜杠、不带 `/api`）。
4. Deploy，得到固定网址 `https://<project>.vercel.app`。
   `vercel.json` 已配置 rewrites，刷新任意子路径不会 404。
5. 把该域名回填到后端环境变量 `ALLOWED_ORIGINS`
   （逗号分隔，如 `http://localhost:5173,https://<project>.vercel.app`），
   在 Render/Zeabur 重新部署后端，否则浏览器 CORS 拦截。
6. 打开固定网址验证：后端在线、能添加/删除数据。
   之后每次推送到 `main`，Vercel 自动重新部署。

注意：环境变量在构建时注入，改了 `VITE_API_BASE_URL` 必须重新部署前端才生效。

## 部署到 Cloudflare Pages

1. Cloudflare Dashboard → Workers & Pages → Create → Pages →
   Connect to Git，选择本仓库。
2. Build settings：Root directory 填 `frontend`，
   Build command `npm run build`，Build output directory `dist`。
3. Environment variables 添加 `VITE_API_BASE_URL`（同上）。
4. Deploy 后得到 `https://<project>.pages.dev`；
   `public/_redirects` 已配置 SPA 回退，刷新子路径不 404。
5. 同样把该域名加入后端 `ALLOWED_ORIGINS` 并重新部署后端。

## 目录说明

```text
frontend/
├── index.html
├── package.json
├── vite.config.js        # 端口 5173 + 本地代理
├── vercel.json           # Vercel SPA 路由重写
├── public/_redirects     # Cloudflare Pages SPA 回退
├── .env.example
└── src/
    ├── main.js
    ├── App.vue           # 导航 + <router-view />
    ├── router/index.js   # createWebHistory
    ├── api/
    │   ├── request.js    # Axios 实例：baseURL、35s 超时、错误拦截
    │   └── items.js      # /health、/health/db、/api/items CRUD
    └── views/HomeView.vue
```
