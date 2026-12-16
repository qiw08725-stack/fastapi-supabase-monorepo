<script setup>
import { RouterLink, RouterView } from 'vue-router'
</script>

<template>
  <div class="layout">
    <header class="topbar">
      <RouterLink class="brand" to="/">FastAPI + Vue 联调台</RouterLink>
      <nav class="nav">
        <RouterLink to="/">首页</RouterLink>
        <!-- Add new pages here as routes grow, e.g.
             <RouterLink to="/about">关于</RouterLink> -->
      </nav>
    </header>
    <main class="content">
      <RouterView />
    </main>
  </div>
</template>

<style>
* {
  box-sizing: border-box;
}

body {
  margin: 0;
  font-family:
    system-ui, -apple-system, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei',
    sans-serif;
  background: #f6f7f9;
  color: #1f2430;
}

.layout {
  min-height: 100vh;
}

.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 24px;
  background: #ffffff;
  border-bottom: 1px solid #e5e7eb;
}

.brand {
  font-weight: 700;
  font-size: 17px;
  color: inherit;
  text-decoration: none;
}

.nav {
  display: flex;
  gap: 18px;
}

.nav a {
  color: #4b5563;
  text-decoration: none;
}

.nav a.router-link-exact-active {
  color: #2563eb;
  font-weight: 600;
}

.content {
  max-width: 860px;
  margin: 0 auto;
  padding: 28px 20px 48px;
}
</style>
