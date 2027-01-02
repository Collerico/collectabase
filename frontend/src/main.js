import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import './style.css'
import { applyUiPrefs, loadUiPrefs } from './utils/uiPreferences'

// Views
import GamesList from './views/GamesList.vue'
import GameDetail from './views/GameDetail.vue'
import AddGame from './views/AddGame.vue'
import Wishlist from './views/Wishlist.vue'
import Import from './views/Import.vue'
import Stats from './views/Stats.vue'
import Settings from './views/Settings.vue'
import PriceBrowser from './views/PriceBrowser.vue'
import MoreMenu from './views/MoreMenu.vue'
import IgdbRatings from './views/IgdbRatings.vue'
import ReportView from './views/ReportView.vue'
import LotsView from './views/LotsView.vue'
import CollectionCare from './views/CollectionCare.vue'
import LoginView from './views/LoginView.vue'
import SetupView from './views/SetupView.vue'
import { refreshAuth } from './utils/auth'

const routes = [
  { path: '/', component: GamesList },
  { path: '/game/:id', component: GameDetail, props: true },
  { path: '/add', component: AddGame },
  { path: '/edit/:id', component: AddGame },
  { path: '/wishlist', component: Wishlist },
  { path: '/import', component: Import },
  { path: '/stats', component: Stats },
  { path: '/prices', component: PriceBrowser },
  { path: '/settings', component: Settings },
  { path: '/lots', component: LotsView },
  { path: '/care', component: CollectionCare },
  { path: '/more', component: MoreMenu },
  { path: '/ratings', component: IgdbRatings },
  { path: '/report', component: ReportView },
  { path: '/login', component: LoginView, meta: { public: true } },
  { path: '/setup', component: SetupView, meta: { public: true } },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
  scrollBehavior() {
    return { top: 0, behavior: 'smooth' }
  }
})

applyUiPrefs(loadUiPrefs())

router.beforeEach(async (to) => {
  if (to.meta.public) return true
  const status = await refreshAuth()
  if (!status.require_login || status.authenticated) return true
  return status.initialized
    ? { path: '/login', query: { next: to.fullPath } }
    : { path: '/setup' }
})

const pinia = createPinia()
const app = createApp(App)
app.use(pinia)
app.use(router)
app.mount('#app')

if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js')
      .then(() => console.log('SW registered'))
      .catch(err => console.log('SW failed:', err))
  })
}
