import React from 'react'
import AppBar from '@mui/material/AppBar'
import Toolbar from '@mui/material/Toolbar'
import Typography from '@mui/material/Typography'
import Button from '@mui/material/Button'
import { Link as RouterLink } from 'react-router-dom'
import { useNavigate } from 'react-router-dom'

export default function NavBar() {
  return (
    <AppBar position="static" color="primary">
      <Toolbar>
        <Typography variant="h6" component="div" sx={{ display: 'flex', alignItems: 'center', flexGrow: 1 }}>
          <span style={{ width: 12, height: 12, background: 'rgb(163,213,166)', display: 'inline-block', marginRight: 8, borderRadius: 2 }} />
          Dwell
        </Typography>
        <Button color="inherit" component={RouterLink} to="/">Home</Button>
        <Button color="inherit" component={RouterLink} to="/tenant">Tenant</Button>
        <Button color="inherit" component={RouterLink} to="/manager">Manager</Button>
      </Toolbar>
    </AppBar>
  )
}
