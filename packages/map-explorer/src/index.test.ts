import { describe, expect, it } from 'vitest'
import { VERSION } from './index'

describe('package entry', () => {
  it('exports a semver version string', () => {
    expect(VERSION).toMatch(/^\d+\.\d+\.\d+$/)
  })
})
