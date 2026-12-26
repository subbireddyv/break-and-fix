import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { PublicPage } from './PublicPage'
import '../styles.css'
import './recorded.css'

createRoot(document.getElementById('root')!).render(<StrictMode><PublicPage /></StrictMode>)
