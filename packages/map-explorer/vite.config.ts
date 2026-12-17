import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import dts from 'vite-plugin-dts'
import { readFileSync } from 'node:fs'

const pkg = JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf-8'))
const peers = Object.keys(pkg.peerDependencies)

// Match the package itself and any subpath, e.g. react-icons/fa. Stylesheets
// are not external: they must be bundled into dist/style.css.
const external = (id: string) =>
  !id.endsWith('.css') && peers.some((p) => id === p || id.startsWith(`${p}/`))

export default defineConfig({
  plugins: [react(), dts({ include: ['src'], exclude: ['src/**/*.test.*', 'src/test'] })],
  build: {
    lib: {
      entry: 'src/index.ts',
      formats: ['es'],
      fileName: 'index',
    },
    rollupOptions: {
      external,
      output: {
        // Vite 5 names the extracted CSS after the package; pin it to style.css.
        assetFileNames: (asset) =>
          asset.name?.endsWith('.css') ? 'style.css' : 'assets/[name]-[hash][extname]',
      },
    },
  },
})
