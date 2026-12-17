import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ChakraProvider } from '@chakra-ui/react'

// MapLibre needs WebGL, which happy-dom does not have. The view only needs the
// constructor and a few no-op methods to mount.
vi.mock('maplibre-gl', () => {
  class FakeMap {
    on() {}
    addControl() {}
    setStyle() {}
    remove() {}
    resize() {}
    getStyle() {
      return { layers: [] }
    }
  }
  class FakeControl {}
  class FakePopup {}
  return {
    default: {
      Map: FakeMap,
      NavigationControl: FakeControl,
      Popup: FakePopup,
      addProtocol: () => {},
      removeProtocol: () => {},
    },
  }
})
vi.mock('maplibre-gl/dist/maplibre-gl.css', () => ({}))
vi.mock('maplibre-gl-lidar/style.css', () => ({}))
vi.mock('maplibre-gl-lidar', () => ({ LidarControl: class {} }))
vi.mock('pmtiles', () => ({ Protocol: class { tile = () => {} } }))
vi.mock('@geomatico/maplibre-cog-protocol', () => ({ cogProtocol: () => {} }))

import { MapExplorer } from './index'
import { createMemoryDataSource } from '../testing/memoryDataSource'

function renderExplorer(onClose?: () => void) {
  render(
    <ChakraProvider>
      <MapExplorer dataSource={createMemoryDataSource()} onClose={onClose} />
    </ChakraProvider>
  )
}

describe('MapExplorer', () => {
  it('has no close button without onClose', () => {
    renderExplorer()
    expect(screen.getByText('Data Explorer')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /close/i })).not.toBeInTheDocument()
  })

  it('shows a close button that calls onClose', async () => {
    const onClose = vi.fn()
    renderExplorer(onClose)
    await userEvent.click(screen.getByRole('button', { name: /close/i }))
    expect(onClose).toHaveBeenCalledOnce()
  })
})
