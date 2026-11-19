import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './styles/theme.css'
import './index.css'
import './styles/motion.css'
import './styles/polish.css'
import App from './App.tsx'
import { startSmoothScrolling } from './ui/smoothScroll.ts'

// The mouse wheel glides instead of jumping (15 Nov).
startSmoothScrolling()

// Back and Forward open the page at the top, like any page (18 Nov). Left to the
// browser, it puts back the place you were at, which may be the bottom.
// Layout.tsx does the going to the top.
if ('scrollRestoration' in history) history.scrollRestoration = 'manual'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
