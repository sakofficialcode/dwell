export async function triage(body: any) {
  return requestWithTimeout('http://localhost:8000/api/triage', body, 30000)
}

export async function echo(body: any) {
  return requestWithTimeout('http://localhost:8000/debug/echo', body, 10000)
}

export async function getWorkOrders() {
  const r = await fetch('http://localhost:8000/api/work_orders')
  if (!r.ok) throw new Error(`Failed to fetch work orders: ${r.status}`)
  return r.json()
}

export async function getWorkOrder(id: number) {
  const r = await fetch(`http://localhost:8000/api/work_orders/${id}`)
  if (!r.ok) throw new Error(`Failed to fetch work order ${id}: ${r.status}`)
  return r.json()
}

export async function getProperties() {
  const r = await fetch('http://localhost:8000/api/properties')
  if (!r.ok) throw new Error(`Failed to fetch properties: ${r.status}`)
  return r.json()
}

export async function createProperty(body: any) {
  const r = await fetch('http://localhost:8000/api/properties', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!r.ok) {
    const t = await r.text()
    throw new Error(`Failed to create property: ${r.status} ${t}`)
  }
  return r.json()
}

async function requestWithTimeout(url: string, body: any, timeoutMs: number) {
  const controller = new AbortController()
  const id = setTimeout(() => controller.abort(), timeoutMs)
  try {
    const r = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: controller.signal,
    })
    if (!r.ok) {
      const text = await r.text()
      throw new Error(`Request failed ${r.status}: ${text}`)
    }
    return r.json()
  } catch (err: any) {
    if (err.name === 'AbortError') throw new Error('Request timed out')
    throw err
  } finally {
    clearTimeout(id)
  }
}
