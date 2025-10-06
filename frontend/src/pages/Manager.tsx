import React, { useEffect, useState } from 'react'
import { Typography, Box, Grid, Paper, TextField, Button, List, ListItem, ListItemText, Snackbar, Alert } from '@mui/material'
import { getWorkOrders, getProperties, createProperty } from '../api'

export default function Manager() {
  const [workOrders, setWorkOrders] = useState<any[]>([])
  const [properties, setProperties] = useState<any[]>([])
  const [loading, setLoading] = useState(false)
  const [newPropName, setNewPropName] = useState('')
  const [newPropAddress, setNewPropAddress] = useState('')
  const [snackOpen, setSnackOpen] = useState(false)
  const [snackMsg, setSnackMsg] = useState('')

  async function load() {
    setLoading(true)
    try {
      const w = await getWorkOrders()
      setWorkOrders(w.work_orders || [])
    } catch (e) {
      console.error('failed to load work orders', e)
      setWorkOrders([])
    }
    try {
      const p = await getProperties()
      setProperties(p.properties || [])
    } catch (e) {
      console.error('failed to load properties', e)
      setProperties([])
    }
    setLoading(false)
  }

  useEffect(() => {
    load()
    const id = window.setInterval(load, 5000)
    return () => window.clearInterval(id)
  }, [])

  // simple metrics
  const total = workOrders.length

  // repair categories (from triage)
  const categories: Record<string, number> = {}
  workOrders.forEach((w) => {
    const c = (w.triage && (w.triage.category || w.triage['category'])) || 'unknown'
    categories[c] = (categories[c] || 0) + 1
  })

  // property counts (how many work orders per property)
  const propertyCounts: Record<string, number> = {}
  workOrders.forEach((w) => {
    const pid = w.property_id || 'unknown'
    propertyCounts[pid] = (propertyCounts[pid] || 0) + 1
  })

  const palette = [
    '#1976d2',
    '#388e3c',
    '#f57c00',
    '#d32f2f',
    '#7b1fa2',
    '#0288d1',
    '#c2185b',
    '#455a64',
  ]

  function colorFor(i: number) {
    return palette[i % palette.length]
  }

  // helper: describe an arc path for SVG (angles in degrees)
  function describeArc(cx: number, cy: number, r: number, startAngle: number, endAngle: number) {
    const start = polarToCartesian(cx, cy, r, endAngle)
    const end = polarToCartesian(cx, cy, r, startAngle)
    const largeArcFlag = endAngle - startAngle <= 180 ? '0' : '1'
    const d = [`M ${start.x} ${start.y}`, `A ${r} ${r} 0 ${largeArcFlag} 0 ${end.x} ${end.y}`].join(' ')
    return d
  }

  function polarToCartesian(cx: number, cy: number, r: number, angleInDegrees: number) {
    const angleInRadians = ((angleInDegrees - 90) * Math.PI) / 180.0
    return {
      x: cx + r * Math.cos(angleInRadians),
      y: cy + r * Math.sin(angleInRadians),
    }
  }

  // priority ranking: higher number = higher priority
  const getPriorityRank = (p: any) => {
    const s = (p || '').toString().toLowerCase()
    const map: Record<string, number> = {
      emergency: 4,
      high: 3,
      medium: 2,
      low: 1,
      unknown: 0,
    }
    return map[s] ?? 0
  }

  const sortedWorkOrders = [...workOrders].sort((a, b) => {
    const pa = (a?.triage && (a.triage.priority || a.triage['priority'])) || 'low'
    const pb = (b?.triage && (b.triage.priority || b.triage['priority'])) || 'low'
    const r = getPriorityRank(pb) - getPriorityRank(pa)
    // tie-breaker: newer first
    if (r === 0) return (b.created_at || 0) - (a.created_at || 0)
    return r
  })

  const handleAddProperty = async () => {
    if (!newPropName || !newPropAddress) return
    try {
      const res = await createProperty({ name: newPropName, address: newPropAddress })
      setProperties(res.properties || [])
      setNewPropName('')
      setNewPropAddress('')
    } catch (e) {
      console.error('failed to create property', e)
    }
  }

  const contactVendor = async (v: any) => {
    try {
      // prefer phone
      const phone = v.phone || v.formatted_phone_number || v['formatted_phone_number']
      if (phone) {
        // normalize phone for tel: (remove spaces)
        const tel = phone.replace(/\s+/g, '')
        window.location.href = `tel:${tel}`
        return
      }

      // fallback to website
      const site = v.website || v.url || v.site
      if (site) {
        window.open(site, '_blank')
        return
      }

      // fallback: copy address to clipboard
      const addr = v.vicinity || v.address || v.formatted_address || v['vicinity']
      if (addr && navigator && navigator.clipboard) {
        await navigator.clipboard.writeText(addr)
        setSnackMsg('Vendor address copied to clipboard')
        setSnackOpen(true)
        return
      }

      setSnackMsg('No contact info available for this vendor')
      setSnackOpen(true)
    } catch (e) {
      console.error('contactVendor failed', e)
      setSnackMsg('Failed to contact vendor')
      setSnackOpen(true)
    }
  }

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Manager Dashboard
      </Typography>
      <Grid container spacing={2}>
        <Grid item xs={12} md={4}>
          <Paper sx={{ p: 2, overflow: 'visible' }}>
            <Typography variant="h6">Overview</Typography>
            <Typography>Total work orders: {total}</Typography>
            <Box sx={{ mt: 2, display: 'flex', alignItems: 'center', flexWrap: 'wrap' }}>
              <Box sx={{ width: 200, height: 200 }}>
                {/* Donut chart: outer ring = properties, inner ring = repair categories */}
                <svg viewBox="0 0 200 200" width="200" height="200">
                  <g transform="translate(100,100)">
                    {/* compute outer ring for properties */}
                    {(() => {
                      const entries = Object.entries(propertyCounts)
                      const sum = entries.reduce((s, [, v]) => s + v, 0) || 1
                      let angle = 0
                      return entries.map(([pid, cnt], i) => {
                        const slice = (cnt / sum) * 360
                        const start = angle
                        const end = angle + slice
                        angle = end
                        const path = describeArc(0, 0, 80, start, end)
                        return (
                          <path key={`prop-${pid}`} d={path} fill="none" stroke={colorFor(i)} strokeWidth={40} strokeLinecap="butt" />
                        )
                      })
                    })()}

                    {/* inner ring for categories */}
                    {(() => {
                      const entries = Object.entries(categories)
                      const sum = entries.reduce((s, [, v]) => s + v, 0) || 1
                      let angle = 0
                      return entries.map(([cat, cnt], i) => {
                        const slice = (cnt / sum) * 360
                        const start = angle
                        const end = angle + slice
                        angle = end
                        const path = describeArc(0, 0, 50, start, end)
                        return (
                          <path key={`cat-${cat}`} d={path} fill="none" stroke={colorFor(i + 3)} strokeWidth={30} strokeLinecap="butt" />
                        )
                      })
                    })()}
                    {/* center label */}
                    <text x="0" y="4" textAnchor="middle" fontSize="12" fill="#333">{total}</text>
                  </g>
                </svg>
              </Box>

              <Box sx={{ ml: 2, minWidth: 160, maxHeight: 220, overflow: 'auto', pr: 1 }}>
                <Typography variant="subtitle2">Legend</Typography>
                <Box sx={{ display: 'flex', flexDirection: 'column', mt: 1 }}>
                  {Object.entries(propertyCounts).map(([pid, cnt], i) => {
                    const prop = properties.find((x: any) => x.id === pid)
                    const label = prop ? `${prop.name} (${cnt})` : `${pid} (${cnt})`
                    return (
                      <Box key={`leg-prop-${pid}`} sx={{ display: 'flex', alignItems: 'center', mb: 0.5 }}>
                        <Box sx={{ width: 12, height: 12, bgcolor: colorFor(i), mr: 1 }} />
                        <Typography variant="caption" sx={{ whiteSpace: 'normal', wordBreak: 'break-word' }}>{label}</Typography>
                      </Box>
                    )
                  })}
                  <Box sx={{ mt: 1 }} />
                  {Object.entries(categories).map(([cat, cnt], i) => (
                    <Box key={`leg-cat-${cat}`} sx={{ display: 'flex', alignItems: 'center', mb: 0.5 }}>
                      <Box sx={{ width: 12, height: 12, bgcolor: colorFor(i + 3), mr: 1 }} />
                      <Typography variant="caption" sx={{ whiteSpace: 'normal', wordBreak: 'break-word' }}>{cat} ({cnt})</Typography>
                    </Box>
                  ))}
                </Box>
              </Box>
            </Box>
          </Paper>
          <Paper sx={{ p: 2, mt: 2 }}>
            <Typography variant="h6">Add property</Typography>
            <TextField label="Name" fullWidth value={newPropName} onChange={(e) => setNewPropName(e.target.value)} sx={{ mt: 1 }} />
            <TextField label="Address" fullWidth value={newPropAddress} onChange={(e) => setNewPropAddress(e.target.value)} sx={{ mt: 1 }} />
            <Button variant="contained" sx={{ mt: 2 }} onClick={handleAddProperty}>Add</Button>
          </Paper>
        </Grid>

        <Grid item xs={12} md={8}>
          <Paper sx={{ p: 2 }}>
            <Typography variant="h6">Work Orders</Typography>
            <List>
              {sortedWorkOrders.map((w) => (
                <ListItem key={w.id} divider sx={{ flexDirection: 'column', alignItems: 'stretch' }}>
                  <Box sx={{ display: 'flex', justifyContent: 'space-between', width: '100%' }}>
                        <Box sx={{ display: 'flex', alignItems: 'center', width: '100%' }}>
                          <Box sx={{ width: 6, height: '100%', bgcolor: 'primary.main', borderRadius: 1, mr: 1 }} />
                          <ListItemText
                            primary={<span style={{ color: 'inherit' }}>{`#${w.id} — `}<strong style={{ color: 'inherit' }}>{w.tenant_message}</strong></span>}
                            secondary={`Property: ${w.property_id} • Unit: ${w.unit || '—'} • Tenant: ${w.tenant_name || w.tenant_id || '—'}`}
                            sx={{ '& strong': { color: (theme) => theme.palette.primary.main } }}
                          />
                        </Box>
                        <Box />
                  </Box>

                  {w.triage && (
                    <Box sx={{ mt: 1 }}>
                      <Typography variant="caption">Category: {(w.triage.category || w.triage['category']) || '—'} • Priority: {(w.triage.priority || w.triage['priority']) || '—'}</Typography>
                    </Box>
                  )}

                  {w.vendors && w.vendors.length > 0 && (
                    <Box sx={{ mt: 1, p: 1, borderRadius: 1, bgcolor: 'rgba(255,255,255,0.03)' }}>
                      <Typography variant="subtitle2">Vendor suggestions:</Typography>
                      <List dense>
                        {w.vendors.map((v: any, idx: number) => (
                          <ListItem key={`${w.id}-v-${idx}`} secondaryAction={<Button size="small" variant="contained" sx={{ bgcolor: 'rgba(255,255,255,0.06)', color: 'white' }} onClick={() => contactVendor(v)}>Contact</Button>}>
                            <ListItemText primary={v.name || v.title || v.business_name || v.place_name} secondary={v.vicinity || v.address || v.formatted_address || ''} />
                          </ListItem>
                        ))}
                      </List>
                    </Box>
                  )}
                </ListItem>
              ))}
            </List>
          </Paper>

          <Paper sx={{ p: 2, mt: 2 }}>
            <Typography variant="h6">Properties</Typography>
            <List>
              {properties.map((p) => (
                <ListItem key={p.id} divider>
                  <ListItemText primary={`${p.name}`} secondary={`${p.address}`} />
                </ListItem>
              ))}
            </List>
          </Paper>
        </Grid>
      </Grid>
      <Snackbar open={snackOpen} autoHideDuration={4000} onClose={() => setSnackOpen(false)}>
        <Alert onClose={() => setSnackOpen(false)} severity="info" sx={{ width: '100%' }}>
          {snackMsg}
        </Alert>
      </Snackbar>
    </Box>
  )
}
