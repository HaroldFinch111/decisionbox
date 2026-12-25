import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import Dashboard from './views/Dashboard.vue'
import TaskView from './views/TaskView.vue'
import ProfileView from './views/ProfileView.vue'
import ExperiencesView from './views/ExperiencesView.vue'
import SettingsView from './views/SettingsView.vue'
import './style.css'
const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: Dashboard, meta: { title: '工作台' } },
    { path: '/tasks', component: Dashboard, meta: { title: '审阅任务' } },
    { path: '/tasks/:id', component: TaskView, meta: { title: '审阅工作区' } },
    { path: '/profile', component: ProfileView, meta: { title: '我的画像' } },
    { path: '/experiences', component: ExperiencesView, meta: { title: '个人经验' } },
    { path: '/experiences/:id', component: ExperiencesView, meta: { title: '经验详情' } },
    { path: '/settings', component: SettingsView, meta: { title: '设置与数据' } },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
  scrollBehavior: () => ({ top: 0 }),
})
createApp(App).use(router).mount('#app')
