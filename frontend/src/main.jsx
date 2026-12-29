import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './fonts.css'
import './style.css'
import App from './App.jsx'

// Клавіатура телефона: iOS не зменшує сторінку, тому висоту робочого екрана беремо з видимої частини
const seen = window.visualViewport
function fit() {
  if (seen.scale > 1.01) return // збільшено пальцями, а не клавіатура
  document.documentElement.style.setProperty('--height', `${seen.height}px`)
  document.documentElement.style.setProperty('--top', `${seen.offsetTop}px`)
}
if (seen) {
  seen.addEventListener('resize', fit)
  seen.addEventListener('scroll', fit)
  fit()
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
