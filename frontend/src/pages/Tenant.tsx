import React, { useState } from 'react'
import { triage, getProperties, getWorkOrder } from '../api'
import {
  TextField,
  Button,
  Box,
  Typography,
  List,
  ListItem,
  ListItemText,
  Alert,
  MenuItem,
  Select,
  FormControl,
  InputLabel,
} from '@mui/material'

export default function Tenant() {
  const [message, setMessage] = useState('')
  const [result, setResult] = useState<any>(null)
  const [loading, setLoading] = useState(false)
  const [properties, setProperties] = useState<any[]>([])
  const [selectedProperty, setSelectedProperty] = useState<string | null>(null)
  const [tenantName, setTenantName] = useState<string>('')
  const [tenantUnit, setTenantUnit] = useState<string>('')
  const [messages, setMessages] = useState<Array<{ sender: 'user' | 'system'; text: string }>>([])

  async function send() {
    if (!selectedProperty || !tenantName || !tenantUnit || !message) {
      setResult({ error: 'Please provide property, your name, unit, and a message.' })
      return
    }

    setLoading(true)
    setResult(null)
    // append user message to chat
    setMessages((m) => [...m, { sender: 'user', text: message }])
    try {
      const prop = properties.find((p: any) => p.id === selectedProperty)
      // tenant_id is optional; for privacy we store tenant_name and unit instead
      const ack = await triage({
        tenant_message: message,
        tenant_id: undefined,
        tenant_name: tenantName,
        property_id: selectedProperty,
        unit: tenantUnit,
        geolocation: prop ? prop.geolocation : { lat: 37.7749, lng: -122.4194 },
      })

      if (ack && ack.work_order_id) {
        const id = ack.work_order_id
        setMessages((m) => [...m, { sender: 'system', text: `Received. Your report id: ${id}. Management will review.` }])
        setResult({ info: 'Your report has been received and queued for triage by management.' })

        // begin polling for triage and vendor updates
        let triagePosted = false
        let vendorsPosted = false
        const startedAt = Date.now()
        const poll = async () => {
          try {
            const wo = await getWorkOrder(id)
            // when triage arrives, append a system message once
            if (wo && wo.triage && !triagePosted) {
              triagePosted = true
              const reply = wo.triage.short_reply_to_tenant || 'We received your request and a manager will review.'
              setMessages((m) => [...m, { sender: 'system', text: reply }])
            }
            // when vendors arrive, append a summary once
            if (wo && Array.isArray(wo.vendors) && wo.vendors.length > 0 && !vendorsPosted) {
              vendorsPosted = true
              const first = wo.vendors[0]
              const name = first?.name || first?.title || first?.business_name || first?.place_name || 'a nearby vendor'
              setMessages((m) => [...m, { sender: 'system', text: `We found vendor suggestions, e.g., ${name}. Management will reach out.` }])
            }
            // keep polling until both arrive or timeout after 60s
            if (!(triagePosted && vendorsPosted) && Date.now() - startedAt < 60000) {
              window.setTimeout(poll, 2000)
            }
          } catch (e) {
            // stop polling on error
          }
        }
        poll()
      } else {
        setMessages((m) => [...m, { sender: 'system', text: `Received. Your report has been queued.` }])
        setResult({ info: 'Your report was received.' })
      }
      setMessage('')
    } catch (err: any) {
      setResult({ error: err?.message ?? String(err) })
      setMessages((m) => [...m, { sender: 'system', text: `Error: ${err?.message ?? String(err)}` }])
    } finally {
      setLoading(false)
    }
  }

  // load properties on mount
  React.useEffect(() => {
    let mounted = true
    getProperties()
      .then((res) => {
        if (mounted) setProperties(res.properties || [])
      })
      .catch((e) => console.error('failed to load properties', e))
    return () => {
      mounted = false
    }
  }, [])

  return (
    <Box>
      <Typography variant="h5" gutterBottom>
        Report a problem
      </Typography>
      <Box sx={{ display: 'flex', gap: 2, mb: 2 }}>
        <FormControl sx={{ minWidth: 220 }}>
          <InputLabel id="prop-label">Property</InputLabel>
          <Select
            labelId="prop-label"
            value={selectedProperty ?? ''}
            label="Property"
            onChange={(e) => {
              const val = e.target.value
              setSelectedProperty(val)
            }}
          >
            {properties.map((p) => (
              <MenuItem key={p.id} value={p.id}>
                {p.name} — {p.address}
              </MenuItem>
            ))}
          </Select>
        </FormControl>

        <TextField label="Your name" value={tenantName} onChange={(e) => setTenantName(e.target.value)} sx={{ minWidth: 180 }} />
        <TextField label="Unit" value={tenantUnit} onChange={(e) => setTenantUnit(e.target.value)} sx={{ minWidth: 120 }} />
      </Box>

      <Box sx={{ border: '1px solid #ddd', borderRadius: 2, p: 2, minHeight: 220, display: 'flex', flexDirection: 'column' }}>
        <Box sx={{ flex: 1, overflowY: 'auto', mb: 1 }}>
          {messages.length === 0 && <Typography color="text.secondary">Start a conversation about your issue.</Typography>}
          {messages.map((m, idx) => (
            <Box key={idx} sx={{ display: 'flex', justifyContent: m.sender === 'user' ? 'flex-end' : 'flex-start', mb: 1 }}>
              <Box
                sx={(theme) => ({
                  bgcolor: m.sender === 'user' ? '#e0e0e0' : 'rgba(255,255,255,0.06)',
                  color: m.sender === 'user' ? '#000' : theme.palette.text.primary,
                  p: 1,
                  borderRadius: 1,
                  maxWidth: '80%',
                })}
              >
                <Typography variant="body2">{m.text}</Typography>
              </Box>
            </Box>
          ))}
        </Box>

        <TextField
          fullWidth
          multiline
          minRows={1}
          maxRows={4}
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          placeholder="Type your message and press Enter to send (Shift+Enter for newline)"
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              if (!loading) send()
            }
          }}
        />
        <Box sx={{ mt: 1, display: 'flex', justifyContent: 'flex-end' }}>
          <Button variant="contained" onClick={send} disabled={loading || !message}>
            {loading ? 'Sending...' : 'Send'}
          </Button>
        </Box>
      </Box>

      {result && (
        <Box sx={{ mt: 3 }}>
          {result.error && <Alert severity="error">{result.error}</Alert>}
          {!result.error && <Alert severity="info">{result.info ?? 'Your report was received.'}</Alert>}
        </Box>
      )}
    </Box>
  )
}
