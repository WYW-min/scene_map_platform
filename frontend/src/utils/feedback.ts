import { message } from 'ant-design-vue'

type FeedbackType = 'success' | 'error' | 'warning' | 'info'

type FeedbackOptions = {
  key?: string
  scope?: string
  duration?: number
}

const DEFAULT_PREFIX = 'scene-map-feedback'

function normalizeKeyPart(value: string) {
  return encodeURIComponent(value.trim()).replace(/%/g, '').slice(0, 80) || 'empty'
}

function buildKey(type: FeedbackType, content: string, options: FeedbackOptions) {
  if (options.key) return options.key
  if (options.scope) return `${DEFAULT_PREFIX}-${normalizeKeyPart(options.scope)}`
  return `${DEFAULT_PREFIX}-${type}-${normalizeKeyPart(content)}`
}

function show(type: FeedbackType, content: string, options: FeedbackOptions = {}) {
  const payload = {
    type,
    content,
    key: buildKey(type, content, options),
    duration: options.duration,
  }

  if (typeof message.open === 'function') {
    message.open(payload)
    return
  }

  message[type](payload)
}

export const feedback = {
  success: (content: string, options?: FeedbackOptions) => show('success', content, options),
  error: (content: string, options?: FeedbackOptions) => show('error', content, options),
  warning: (content: string, options?: FeedbackOptions) => show('warning', content, options),
  info: (content: string, options?: FeedbackOptions) => show('info', content, options),
}
