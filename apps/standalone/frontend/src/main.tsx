import React from 'react'
import ReactDOM from 'react-dom/client'
import { ChakraProvider } from '@chakra-ui/react'
import { MapExplorer, mapExplorerTheme } from '@kartoza/map-explorer'
import '@kartoza/map-explorer/style.css'
import '@fontsource/nunito/400.css'
import '@fontsource/nunito/600.css'
import '@fontsource/nunito/700.css'
import { createHttpDataSource } from './httpDataSource'

const dataSource = createHttpDataSource()

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ChakraProvider theme={mapExplorerTheme}>
      <MapExplorer dataSource={dataSource} />
    </ChakraProvider>
  </React.StrictMode>
)
