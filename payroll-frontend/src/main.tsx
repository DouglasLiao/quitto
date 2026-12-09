import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
// A fonte que o tema declara (tokens/typography.ts). Self-hosted: sem request
// a terceiros e funciona offline/no Docker. Antes NENHUMA fonte era carregada e
// o app caía no sans-serif do SO (F-04).
import '@fontsource/inter/400.css'
import '@fontsource/inter/500.css'
import '@fontsource/inter/600.css'
import '@fontsource/inter/700.css'
import './index.css'
import App from 'src/App.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>
)
