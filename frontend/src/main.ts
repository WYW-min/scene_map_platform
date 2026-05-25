import { createApp } from 'vue'
import Antd from 'ant-design-vue'
import 'ant-design-vue/dist/reset.css'
import './styles/tokens.css'
import './styles/app.css'
import './styles/import-workflow.css'
import './styles/scene-information.css'
import './styles/projects.css'
import './styles/standard-rules/index.css'
import './styles/responsive.css'
import App from './App.vue'
import { router } from './router'

createApp(App).use(router).use(Antd).mount('#app')
