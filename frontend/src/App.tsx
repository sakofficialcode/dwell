import React from 'react'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import { createTheme, ThemeProvider } from '@mui/material/styles'
import CssBaseline from '@mui/material/CssBaseline'
import Container from '@mui/material/Container'
import Box from '@mui/material/Box'
import NavBar from './components/NavBar'
import Landing from './pages/Landing'
import Tenant from './pages/Tenant'
import Manager from './pages/Manager'

const theme = createTheme({
  palette: {
    mode: 'dark',
    primary: { main: 'rgb(163,213,166)' },
  },
})

export default function App() {
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <BrowserRouter>
        <NavBar />
        <Container maxWidth="md">
          <Box sx={{ mt: 4 }}>
            <Routes>
              <Route path="/" element={<Landing />} />
              <Route path="/tenant" element={<Tenant />} />
              <Route path="/manager" element={<Manager />} />
            </Routes>
          </Box>
        </Container>
      </BrowserRouter>
    </ThemeProvider>
  )
}
