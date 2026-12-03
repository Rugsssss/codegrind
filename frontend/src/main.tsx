import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { PxlKitSurfaceProvider, PxlKitToastProvider } from '@pxlkit/ui-kit'
import './index.css'
import App from './App.tsx'

document.documentElement.setAttribute(
  "data-theme",
  "grind"
);

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      {/* "linear" = PXLKIT's flat, modern surface, so kit components match the
          existing minimalist cards instead of the chunky 8-bit chrome. */}
      <PxlKitSurfaceProvider surface="linear">
        <PxlKitToastProvider position="bottom-right" max={3}>
          <App />
        </PxlKitToastProvider>
      </PxlKitSurfaceProvider>
    </BrowserRouter>
  </StrictMode>,
)
