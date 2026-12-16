import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'

const router = createRouter({
  // HTML5 history mode: clean URLs without '#'. On Vercel this needs
  // the rewrites rule in vercel.json, on Cloudflare Pages the
  // public/_redirects file, otherwise refreshing a sub-path 404s.
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'home',
      component: HomeView,
    },
    // Unknown paths fall back to home instead of a blank page.
    {
      path: '/:pathMatch(.*)*',
      redirect: '/',
    },
  ],
})

export default router
