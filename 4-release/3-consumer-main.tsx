import { createRoot } from 'react-dom/client'
import { ChakraProvider } from '@chakra-ui/react'
import { MapExplorer, createMemoryDataSource, mapExplorerTheme, type DataSource } from '@kartoza/map-explorer'
import '@kartoza/map-explorer/style.css'

const dataSource: DataSource = createMemoryDataSource({ catalogue: [] })
createRoot(document.getElementById('root')!).render(
  <ChakraProvider theme={mapExplorerTheme}>
    <MapExplorer dataSource={dataSource} />
  </ChakraProvider>
)
