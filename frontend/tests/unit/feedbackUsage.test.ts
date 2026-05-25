import { describe, expect, it } from 'vitest'
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { relative, resolve } from 'node:path'

const srcDir = resolve(process.cwd(), 'src')
const feedbackFile = resolve(srcDir, 'utils/feedback.ts')
const directMessageImportPattern = /import\s*\{[^}]*\bmessage\b[^}]*\}\s*from\s*['"]ant-design-vue['"]/

function collectSourceFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const filePath = resolve(dir, name)
    const stats = statSync(filePath)
    if (stats.isDirectory()) return collectSourceFiles(filePath)
    if (filePath.endsWith('.ts') || filePath.endsWith('.vue')) return [filePath]
    return []
  })
}

describe('feedback usage', () => {
  it('keeps ant-design message calls behind the feedback helper', () => {
    const offenders = collectSourceFiles(srcDir)
      .filter((filePath) => filePath !== feedbackFile)
      .filter((filePath) => directMessageImportPattern.test(readFileSync(filePath, 'utf8')))
      .map((filePath) => relative(srcDir, filePath))

    expect(offenders).toEqual([])
  })
})
