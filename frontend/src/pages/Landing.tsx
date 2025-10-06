import React from 'react'
import { Typography, Box, Button } from '@mui/material'
import { Link as RouterLink } from 'react-router-dom'

export default function Landing() {
  return (
    <Box sx={{ textAlign: 'center', py: 8 }}>
      <Typography variant="h3" gutterBottom>
        Dwell — Maintenance Triage
      </Typography>
      <Typography variant="h6" color="text.secondary" gutterBottom>
        Fast, safe triage of tenant maintenance requests powered by LLM and Google Maps.
      </Typography>
      <Button variant="contained" sx={{ mt: 4 }} component={RouterLink} to="/tenant">
        Report an issue (Tenant)
      </Button>
      <Button variant="outlined" sx={{ mt: 4, ml: 2 }} component={RouterLink} to="/manager">
        Manager Dashboard
      </Button>
    </Box>
  )
}
