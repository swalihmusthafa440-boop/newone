import { useEffect, useState } from 'react'
import {
  getAdminAllDeliverySettings,
  getPolicies,
  updatePolicy,
} from '../api/api'
import { useToast } from '../context/ToastContext'

const cardStyle = {
  background: '#fff',
  borderRadius: 14,
  padding: 20,
  border: '1px solid #E2E8F0',
  marginBottom: 16,
}

export default function AdminPoliciesPanel() {
  const toast = useToast()
  const [policies, setPolicies] = useState([])
  const [selectedSlug, setSelectedSlug] = useState('')
  const [title, setTitle] = useState('')
  const [sections, setSections] = useState([])
  const [saving, setSaving] = useState(false)
  const [shopSettings, setShopSettings] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let active = true
    Promise.all([
      getPolicies(),
      getAdminAllDeliverySettings().catch(() => ({ data: [] })),
    ])
      .then(([pRes, sRes]) => {
        if (!active) return
        const list = pRes.data || []
        setPolicies(list)
        if (list.length > 0) {
          setSelectedSlug(list[0].slug)
          setTitle(list[0].title)
          setSections(list[0].sections || [])
        }
        setShopSettings(sRes.data || [])
      })
      .catch(() => {
        if (active) toast.error('Failed to load policies.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [toast])

  const handleSelectPolicy = (slug) => {
    setSelectedSlug(slug)
    const found = policies.find((p) => p.slug === slug)
    if (found) {
      setTitle(found.title)
      setSections(found.sections || [])
    }
  }

  const updateSection = (idx, pos, val) => {
    setSections((prev) => {
      const next = prev.map((s) => [...s])
      next[idx][pos] = val
      return next
    })
  }

  const addSection = () => {
    setSections((prev) => [...prev, ['New Section Heading', 'Section details...']])
  }

  const removeSection = (idx) => {
    setSections((prev) => prev.filter((_, i) => i !== idx))
  }

  const handleSavePolicy = async (e) => {
    e.preventDefault()
    if (!selectedSlug) return
    setSaving(true)
    try {
      const res = await updatePolicy(selectedSlug, { title, sections })
      setPolicies((prev) => prev.map((p) => (p.slug === selectedSlug ? res.data : p)))
      toast.success(`Updated "${res.data.title}" successfully.`)
    } catch (err) {
      toast.error(err.response?.data?.error || 'Failed to update policy.')
    } finally {
      setSaving(false)
    }
  }

  if (loading) {
    return <div style={cardStyle}>Loading admin policy management...</div>
  }

  return (
    <div>
      <div style={cardStyle}>
        <h2 style={{ marginTop: 0 }}>Platform Policy Management</h2>
        <p style={{ color: '#64748B', fontSize: '0.88rem', marginTop: 0 }}>
          Update customer-facing policy pages without code changes.
        </p>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginBottom: 16 }}>
          {policies.map((p) => (
            <button
              key={p.slug}
              type="button"
              onClick={() => handleSelectPolicy(p.slug)}
              style={{
                padding: '8px 14px',
                borderRadius: 8,
                border: selectedSlug === p.slug ? '2px solid #2563EB' : '1px solid #CBD5E1',
                background: selectedSlug === p.slug ? '#EFF6FF' : '#fff',
                color: selectedSlug === p.slug ? '#1D4ED8' : '#334155',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              {p.title}
            </button>
          ))}
        </div>

        <form onSubmit={handleSavePolicy}>
          <div style={{ marginBottom: 12 }}>
            <label style={{ display: 'block', fontWeight: 600, fontSize: '0.85rem', marginBottom: 4 }}>
              Policy Title
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              required
              style={{ width: '100%', padding: '8px 10px', borderRadius: 8, border: '1px solid #CBD5E1' }}
            />
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
            <strong style={{ fontSize: '0.92rem' }}>Sections ({sections.length})</strong>
            <button
              type="button"
              onClick={addSection}
              style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid #2563EB', background: '#EFF6FF', color: '#2563EB', fontWeight: 600 }}
            >
              + Add Section
            </button>
          </div>

          {sections.map(([heading, content], idx) => (
            <div key={idx} style={{ padding: 12, borderRadius: 10, border: '1px solid #E2E8F0', marginBottom: 10, background: '#F8FAFC' }}>
              <div style={{ display: 'flex', gap: 8, marginBottom: 8 }}>
                <input
                  type="text"
                  value={heading}
                  onChange={(e) => updateSection(idx, 0, e.target.value)}
                  placeholder="Section Heading"
                  required
                  style={{ flex: 1, padding: '6px 10px', borderRadius: 8, border: '1px solid #CBD5E1', fontWeight: 600 }}
                />
                <button
                  type="button"
                  onClick={() => removeSection(idx)}
                  disabled={sections.length <= 1}
                  style={{ padding: '6px 10px', borderRadius: 8, border: '1px solid #FECACA', background: '#FEF2F2', color: '#DC2626' }}
                >
                  Remove
                </button>
              </div>
              <textarea
                rows={3}
                value={content}
                onChange={(e) => updateSection(idx, 1, e.target.value)}
                placeholder="Section content..."
                required
                style={{ width: '100%', padding: '8px 10px', borderRadius: 8, border: '1px solid #CBD5E1' }}
              />
            </div>
          ))}

          <button
            type="submit"
            disabled={saving}
            style={{
              padding: '10px 22px',
              borderRadius: 10,
              border: 'none',
              background: '#2563EB',
              color: '#fff',
              fontWeight: 700,
              cursor: 'pointer',
            }}
          >
            {saving ? 'Saving Policy...' : 'Save Policy Changes'}
          </button>
        </form>
      </div>

      <div style={cardStyle}>
        <h3 style={{ marginTop: 0 }}>Shop Delivery Configurations (Read-Only Inspection)</h3>
        {shopSettings.length === 0 ? (
          <p style={{ color: '#64748B' }}>No shop configurations found.</p>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.88rem' }}>
              <thead>
                <tr style={{ textAlign: 'left', borderBottom: '2px solid #E2E8F0' }}>
                  <th style={{ padding: '8px' }}>Shop</th>
                  <th style={{ padding: '8px' }}>Status</th>
                  <th style={{ padding: '8px' }}>Mode</th>
                  <th style={{ padding: '8px' }}>Min Order</th>
                  <th style={{ padding: '8px' }}>Dist Min Order</th>
                  <th style={{ padding: '8px' }}>Free Dist</th>
                  <th style={{ padding: '8px' }}>Free Min Amt</th>
                  <th style={{ padding: '8px' }}>Max Dist</th>
                </tr>
              </thead>
              <tbody>
                {shopSettings.map((s) => (
                  <tr key={s.store_id} style={{ borderBottom: '1px solid #F1F5F9' }}>
                    <td style={{ padding: '8px', fontWeight: 600 }}>{s.store_name}</td>
                    <td style={{ padding: '8px' }}>{s.delivery_enabled ? 'Enabled' : 'Disabled'}</td>
                    <td style={{ padding: '8px' }}>{s.delivery_mode}</td>
                    <td style={{ padding: '8px' }}>₹{s.minimum_order_amount}</td>
                    <td style={{ padding: '8px' }}>₹{s.distance_based_min_order_amount} (&gt;{s.distance_min_order_threshold_meters}m)</td>
                    <td style={{ padding: '8px' }}>{s.free_delivery_enabled ? `${s.free_delivery_distance_meters}m` : 'Off'}</td>
                    <td style={{ padding: '8px' }}>{s.free_delivery_enabled ? `₹${s.free_delivery_min_order_amount}` : 'Off'}</td>
                    <td style={{ padding: '8px' }}>{s.max_delivery_distance_meters}m</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
