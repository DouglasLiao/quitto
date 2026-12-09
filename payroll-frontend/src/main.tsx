import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
// Self-hosted font declared by the theme (tokens/typography.ts): no external
// requests, works offline and in Docker. Previously no font was loaded and the
// app fell back to the OS sans-serif font (F-04).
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
