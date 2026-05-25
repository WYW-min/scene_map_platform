import { feedback } from './feedback'

const FEATURE_UNAVAILABLE_MESSAGE_KEY = 'feature-unavailable'

export function showFeatureUnavailable() {
  feedback.info('该功能暂未开发', { key: FEATURE_UNAVAILABLE_MESSAGE_KEY })
}
