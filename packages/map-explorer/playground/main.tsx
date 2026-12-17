// Renders MapExplorer from the library source with an in-memory DataSource
// over the synthetic files in public/sample (see make-sample-data.sh).
import React from 'react'
import ReactDOM from 'react-dom/client'
import { ChakraProvider } from '@chakra-ui/react'
import { MapExplorer, createMemoryDataSource, mapExplorerTheme, type CatalogueConnection } from '../src'

const CONNECTION = 'sample'
const BUCKET = 'sample-bucket'

function layer(name: string, key: string, format: 'pmtiles' | 'cog') {
  return {
    kind: 'layer' as const,
    name,
    key,
    format,
    folder: key.slice(0, key.lastIndexOf('/')),
    thumbnailKey: null,
    size: null,
    updated: null,
  }
}

const catalogue: CatalogueConnection[] = [
  {
    connectionId: CONNECTION,
    connectionName: 'Sample data',
    bucket: BUCKET,
    fromCatalog: false,
    entries: [
      layer('Parcels', 'parcels/parcels.pmtiles', 'pmtiles'),
      layer('Roads', 'roads/roads.pmtiles', 'pmtiles'),
      layer('Survey points', 'survey_points/survey_points.pmtiles', 'pmtiles'),
      layer('Elevation', 'elevation/elevation_3857.tif', 'cog'),
    ],
  },
]

const fileUrl = (key: string) => new URL(`/sample/${key}`, window.location.origin).toString()

const dataSource = createMemoryDataSource({
  catalogue,
  layerUrl: (_connectionId, key) => fileUrl(key),
  thumbnailUrl: async (_connectionId, key) => fileUrl(key),
  downloadUrl: async (_connectionId, key) => fileUrl(key),
  getStyle: async (_connectionId, styleKey) => {
    const response = await fetch(fileUrl(styleKey))
    return response.ok ? response.json() : null
  },
})

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ChakraProvider theme={mapExplorerTheme}>
      <MapExplorer dataSource={dataSource} />
    </ChakraProvider>
  </React.StrictMode>
)
