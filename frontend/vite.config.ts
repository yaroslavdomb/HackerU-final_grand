import path from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

// https://vite.dev/config/
export default defineConfig({
  devtools: {
    // Remove this `apply` property to enable devtools for build as well
    apply: 'serve',
  },
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, './src'),
    },
  },
  test: {
    environment: 'jsdom',
    // the same origin as the API: CORS is the business of the backend
    environmentOptions: { jsdom: { url: 'http://localhost:8000' } },
    include: ['tests/**/*.test.{ts,tsx}'],
    setupFiles: ['./tests/setup.ts'],
    env: { TZ: 'UTC', VITE_API_URL: 'http://localhost:8000' },
    coverage: {
      include: ['src/**/*.{ts,tsx}'],
      // shadcn components and the entry point
      exclude: ['src/components/ui/**', 'src/hooks/use-mobile.ts', 'src/main.tsx'],
      reporter: ['text'],
    },
  },
})
