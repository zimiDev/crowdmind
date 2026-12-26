import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import i18n from './i18n'
import './styles/theme.css'

// Set here, not inline in index.html: the CSP allows only same-origin scripts
document.documentElement.lang = localStorage.getItem('locale') || 'en'

const app = createApp(App)

app.use(router)
app.use(i18n)

app.mount('#app')
