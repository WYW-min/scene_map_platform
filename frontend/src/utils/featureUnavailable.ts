import { message } from 'ant-design-vue'

const FEATURE_UNAVAILABLE_MESSAGE_KEY = 'feature-unavailable'

export function showFeatureUnavailable() {
  message.info({
    content: '该功能暂未开发',
    key: FEATURE_UNAVAILABLE_MESSAGE_KEY,
  })
}
