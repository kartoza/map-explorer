import { extendTheme } from '@chakra-ui/react'

// Kartoza brand scales, the same values CloudBench uses. Map Explorer needs
// `kartoza` (Map/Catalogue tabs) and `accent` (catalogue buttons). Hosts with
// their own theme can skip this and define those two scales themselves.
export const kartozaScale = {
  50: '#EEF6FA',
  100: '#D4E8F3',
  200: '#B3D6EA',
  300: '#8CC1DF',
  400: '#6FB1D6',
  500: '#54A2CC',
  600: '#3F8AB3',
  700: '#316E90',
  800: '#25536C',
  900: '#193848',
}

export const accentScale = {
  50: '#FCF3E0',
  100: '#FAE6BF',
  200: '#F6D593',
  300: '#F2C46B',
  400: '#EEB348',
  500: '#E0A02F',
  600: '#C4861F',
  700: '#9E6B18',
  800: '#785113',
  900: '#52370D',
}

export const mapExplorerTheme = extendTheme({
  colors: { kartoza: kartozaScale, accent: accentScale },
  fonts: {
    heading: "'Nunito', -apple-system, BlinkMacSystemFont, sans-serif",
    body: "'Nunito', -apple-system, BlinkMacSystemFont, sans-serif",
  },
  styles: { global: { body: { color: '#383939' } } },
})
