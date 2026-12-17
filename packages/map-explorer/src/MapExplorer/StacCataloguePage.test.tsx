import { describe, it, expect, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ChakraProvider } from '@chakra-ui/react'
import type { CatalogueConnection, CatalogueSection } from '../types'
import type { DataSource } from '../dataSource'
import { DataSourceProvider } from '../dataSource'
import { createMemoryDataSource } from '../testing/memoryDataSource'
import StacCataloguePage from './StacCataloguePage'

function layer(name: string, key: string, format: 'pmtiles' | 'cog') {
  return {
    kind: 'layer' as const,
    name,
    key,
    format,
    folder: key.slice(0, key.lastIndexOf('/')),
    thumbnailKey: null,
    size: 2048,
    updated: '2026-09-28T10:00:00Z',
  }
}

const CATALOGUE: CatalogueConnection[] = [
  {
    connectionId: 'conn',
    connectionName: 'MinIO',
    bucket: 'data',
    fromCatalog: true,
    entries: [
      layer('Roads', 'roads/roads.pmtiles', 'pmtiles'),
      {
        kind: 'group',
        id: 'conn:maps~castelo',
        name: 'Castelo Branco',
        folder: 'maps/castelo',
        sourceName: 'CasteloBranco.gpkg',
        sourceKey: 'maps/castelo/source/CasteloBranco.gpkg',
        itemCount: 2,
        thumbnailKey: null,
        updated: '2026-09-28T10:00:00Z',
        layers: [
          layer('Highway', 'maps/castelo/highway/highway.pmtiles', 'pmtiles'),
          layer('DEM', 'maps/castelo/dem/dem_3857.tif', 'cog'),
        ],
      },
    ],
  },
]

function renderPage(dataSource: DataSource = createMemoryDataSource({ catalogue: CATALOGUE, editStyle: vi.fn() }), message?: string) {
  const onOpenOnMap = vi.fn()
  render(
    <ChakraProvider>
      <DataSourceProvider dataSource={dataSource}>
        <StacCataloguePage onOpenOnMap={onOpenOnMap} emptyCatalogueMessage={message} />
      </DataSourceProvider>
    </ChakraProvider>
  )
  return onOpenOnMap
}

describe('StacCataloguePage', () => {
  it('shows a GeoPackage as one card, not its layers', async () => {
    renderPage()

    expect(await screen.findByText('Castelo Branco')).toBeInTheDocument()
    expect(screen.getByText('Roads')).toBeInTheDocument()
    expect(screen.queryByText('Highway')).not.toBeInTheDocument()
    expect(screen.getByText(/2 layers · CasteloBranco\.gpkg/)).toBeInTheDocument()
    expect(screen.getByText('MinIO / data')).toBeInTheDocument()
  })

  it('opens every GeoPackage layer on the map, rasters included', async () => {
    const onOpenOnMap = renderPage()

    await userEvent.click(await screen.findByRole('button', { name: 'Open all on map' }))

    expect(onOpenOnMap).toHaveBeenCalledWith([
      expect.objectContaining({ key: 'maps/castelo/highway/highway.pmtiles', format: 'pmtiles', name: 'Highway' }),
      expect.objectContaining({ key: 'maps/castelo/dem/dem_3857.tif', format: 'cog', name: 'DEM' }),
    ])
  })

  it('browses into a GeoPackage and back with the breadcrumb', async () => {
    const onOpenOnMap = renderPage()

    await userEvent.click(await screen.findByRole('button', { name: 'Browse' }))

    expect(screen.getByText('Highway')).toBeInTheDocument()
    expect(screen.getByText('DEM')).toBeInTheDocument()
    expect(screen.queryByText('Roads')).not.toBeInTheDocument()
    // Only vector layers can have their style edited.
    expect(screen.getAllByText('Edit style')).toHaveLength(1)

    const openButtons = screen.getAllByRole('button', { name: 'Open on map' })
    await userEvent.click(openButtons[1])
    expect(onOpenOnMap).toHaveBeenCalledWith([
      expect.objectContaining({ connectionId: 'conn', bucketName: 'data', key: 'maps/castelo/dem/dem_3857.tif', format: 'cog' }),
    ])

    const breadcrumb = screen.getByRole('navigation', { name: /breadcrumb/i })
    await userEvent.click(within(breadcrumb).getByText('Catalogue'))
    expect(await screen.findByText('Roads')).toBeInTheDocument()
    expect(screen.queryByText('Highway')).not.toBeInTheDocument()
  })

  it('still renders when the catalogue fails to load', async () => {
    renderPage(
      createMemoryDataSource({
        getCatalogue: async () => {
          throw new Error('down')
        },
      })
    )
    expect(await screen.findByText('No datasets published yet.')).toBeInTheDocument()
  })

  it('shows the host\'s empty message when given one', async () => {
    renderPage(createMemoryDataSource(), 'Upload a file to get started.')
    expect(await screen.findByText('Upload a file to get started.')).toBeInTheDocument()
  })

  it('hides Edit style when the data source cannot edit styles', async () => {
    renderPage(createMemoryDataSource({ catalogue: CATALOGUE }))
    await screen.findByText('Roads')
    expect(screen.queryByText('Edit style')).not.toBeInTheDocument()
  })

  it('calls editStyle with the layer when Edit style is clicked', async () => {
    const editStyle = vi.fn().mockResolvedValue(undefined)
    renderPage(createMemoryDataSource({ catalogue: CATALOGUE, editStyle }))

    await userEvent.click(await screen.findByText('Edit style'))

    expect(editStyle).toHaveBeenCalledWith('conn', 'roads/roads.pmtiles', 'Roads')
  })

  it('adds no extra sections when the data source has none', async () => {
    renderPage(createMemoryDataSource({ catalogue: CATALOGUE }))
    await screen.findByText('Roads')
    expect(screen.getAllByText(/ datasets?$/)).toHaveLength(1)
  })

  it('renders extra sections from the data source', async () => {
    const extra: CatalogueSection = {
      id: 'extra',
      title: 'Services / demo',
      items: [{ id: 'e1', title: 'Rivers WMS', downloadHref: 'https://wms.test/rivers' }],
    }
    renderPage(createMemoryDataSource({ catalogue: CATALOGUE, getExtraCatalogueSections: async () => [extra] }))
    expect(await screen.findByText('Rivers WMS')).toBeInTheDocument()
    expect(screen.getByText('Services / demo')).toBeInTheDocument()
  })

  it('shows no Download link when the data source cannot download', async () => {
    renderPage(createMemoryDataSource({ catalogue: CATALOGUE }))
    await screen.findByText('Roads')
    expect(screen.queryByText('Download')).not.toBeInTheDocument()
  })

  it('opens the download URL from the data source', async () => {
    const downloadUrl = vi.fn().mockResolvedValue('https://bucket.test/roads.pmtiles?sig=1')
    const open = vi.spyOn(window, 'open').mockReturnValue(null)
    renderPage(createMemoryDataSource({ catalogue: CATALOGUE, downloadUrl }))

    await screen.findByText('Roads')
    await userEvent.click(screen.getAllByText('Download')[0])

    expect(downloadUrl).toHaveBeenCalledWith('conn', 'roads/roads.pmtiles')
    await vi.waitFor(() => expect(open).toHaveBeenCalledWith('https://bucket.test/roads.pmtiles?sig=1', '_blank'))
    open.mockRestore()
  })
})
