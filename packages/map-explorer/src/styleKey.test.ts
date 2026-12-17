import { describe, it, expect, vi } from 'vitest'
import { getPmtilesStyle, styleKeyForPmtiles } from './styleKey'
import { createMemoryDataSource } from './testing/memoryDataSource'

describe('styleKeyForPmtiles', () => {
  it('points at the sibling styles folder', () => {
    expect(styleKeyForPmtiles('a/b/roads.pmtiles')).toBe('a/b/styles/default.json')
    expect(styleKeyForPmtiles('roads.pmtiles')).toBe('styles/default.json')
  })
})

describe('getPmtilesStyle', () => {
  it('asks the data source for the layer\'s default style key', async () => {
    const getStyle = vi.fn().mockResolvedValue({ version: 8 })
    const dataSource = createMemoryDataSource({ getStyle })

    await expect(getPmtilesStyle(dataSource, 'c1', 'l/roads.pmtiles')).resolves.toEqual({ version: 8 })
    expect(getStyle).toHaveBeenCalledWith('c1', 'l/styles/default.json')
  })

  it('is null when the data source has no style', async () => {
    await expect(getPmtilesStyle(createMemoryDataSource(), 'c1', 'l/roads.pmtiles')).resolves.toBeNull()
  })
})
