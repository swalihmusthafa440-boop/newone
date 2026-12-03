import { useEffect, useState } from 'react'
import {
  getDeliverySettings,
  updateDeliverySettings,
  updateStoreLocation,
} from '../api/api'
import { useToast } from '../context/ToastContext'

const cardStyle = {
  background: '#fff',
  borderRadius: 14,
  padding: 20,
  border: '1px solid #E2E8F0',
  marginBottom: 16,
}

const inputStyle = {
  width: '100%',
  padding: '8px 10px',
  borderRadius: 8,
  border: '1px solid #CBD5E1',
  fontSize: '0.92rem',
}

const labelStyle = {
  display: 'block',
  fontSize: '0.84rem',
  fontWeight: 600,
  color: '#334155',
  marginBottom: 4,
}

export default function ShopDeliverySettingsPanel() {
  const toast = useToast()
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [form, setForm] = useState(null)
  const [coords, setCoords] = useState({ latitude: '', longitude: '' })

  useEffect(() => {
    let active = true
    setLoading(true)
    getDeliverySettings()
      .then((res) => {
        if (!active) return
        setForm(res.data)
        setCoords({
          latitude: res.data.store_latitude ?? '',
          longitude: res.data.store_longitude ?? '',
        })
      })
      .catch((err) => {
        if (!active) return
        setError(err.response?.data?.detail || 'Unable to load delivery settings for your shop.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  if (loading) {
    return <div style={cardStyle}>Loading delivery settings...</div>
  }

  if (error || !form) {
    return <div style={{ ...cardStyle, color: '#B91C1C' }}>{error || 'No shop assigned to this account.'}</div>
  }

  const updateField = (key, value) => {
    setForm((prev) => ({ ...prev, [key]: value }))
  }

  const updateSlab = (index, key, value) => {
    setForm((prev) => {
      const next = [...(prev.delivery_slabs || [])]
      next[index] = { ...next[index], [key]: value }
      return { ...prev, delivery_slabs: next }
    })
  }

  const addSlab = () => {
    setForm((prev) => ({
      ...prev,
      delivery_slabs: [...(prev.delivery_slabs || []), { max_distance_meters: 2500, charge: '15.00' }],
    }))
  }

  const removeSlab = (index) => {
    setForm((prev) => ({
      ...prev,
      delivery_slabs: (prev.delivery_slabs || []).filter((_, i) => i !== index),
    }))
  }

  const handleSave = async (e) => {
    e.preventDefault()
    setSaving(true)
    try {
      if (coords.latitude !== '' && coords.longitude !== '') {
        await updateStoreLocation({
          latitude: coords.latitude,
          longitude: coords.longitude,
        })
      }
      const payload = {
        delivery_enabled: Boolean(form.delivery_enabled),
        delivery_mode: form.delivery_mode,
        fixed_delivery_charge: form.fixed_delivery_charge,
        delivery_slabs: form.delivery_slabs,
        free_delivery_enabled: Boolean(form.free_delivery_enabled),
        free_delivery_distance_meters: Number(form.free_delivery_distance_meters),
        free_delivery_min_order_amount: form.free_delivery_min_order_amount,
        minimum_order_amount: form.minimum_order_amount,
        distance_min_order_threshold_meters: Number(form.distance_min_order_threshold_meters),
        distance_based_min_order_amount: form.distance_based_min_order_amount,
        max_delivery_distance_meters: Number(form.max_delivery_distance_meters),
        extra_charge_per_km_enabled: Boolean(form.extra_charge_per_km_enabled),
        extra_charge_per_km: form.extra_charge_per_km,
        allow_cancellation_after_confirmation: Boolean(form.allow_cancellation_after_confirmation),
      }
      const res = await updateDeliverySettings(payload)
      setForm(res.data)
      toast.success('Delivery settings saved successfully.')
    } catch (err) {
      const msg =
        err.response?.data?.detail ||
        JSON.stringify(err.response?.data || {}) ||
        'Failed to save delivery settings.'
      toast.error(msg)
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={handleSave}>
      <div style={cardStyle}>
        <h2 style={{ marginTop: 0, marginBottom: 4 }}>Delivery Settings — {form.store_name}</h2>
        <p style={{ color: '#64748B', fontSize: '0.88rem', marginTop: 0 }}>
          Configure delivery charges, distance limits, free delivery thresholds, and cancellation rules for your shop.
        </p>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 14, marginTop: 14 }}>
          <div>
            <label style={labelStyle}>Shop Latitude</label>
            <input
              type="number"
              step="0.000001"
              style={inputStyle}
              value={coords.latitude}
              onChange={(e) => setCoords((c) => ({ ...c, latitude: e.target.value }))}
            />
          </div>
          <div>
            <label style={labelStyle}>Shop Longitude</label>
            <input
              type="number"
              step="0.000001"
              style={inputStyle}
              value={coords.longitude}
              onChange={(e) => setCoords((c) => ({ ...c, longitude: e.target.value }))}
            />
          </div>
        </div>
      </div>

      <div style={cardStyle}>
        <h3 style={{ marginTop: 0 }}>1. Delivery Mode &amp; Availability</h3>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 20, marginBottom: 14 }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 600 }}>
            <input
              type="checkbox"
              checked={Boolean(form.delivery_enabled)}
              onChange={(e) => updateField('delivery_enabled', e.target.checked)}
            />
            Enable Delivery for this Shop
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 600 }}>
            <input
              type="checkbox"
              checked={Boolean(form.free_delivery_enabled)}
              onChange={(e) => updateField('free_delivery_enabled', e.target.checked)}
            />
            Enable Free Delivery Rules
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 600 }}>
            <input
              type="checkbox"
              checked={Boolean(form.allow_cancellation_after_confirmation)}
              onChange={(e) => updateField('allow_cancellation_after_confirmation', e.target.checked)}
            />
            Allow Customer Cancellation Requests After Confirmation
          </label>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 14 }}>
          <div>
            <label style={labelStyle}>Delivery Charge Mode</label>
            <select
              style={inputStyle}
              value={form.delivery_mode}
              onChange={(e) => updateField('delivery_mode', e.target.value)}
            >
              <option value="distance_based">Distance-Based Delivery Charge</option>
              <option value="fixed">Fixed Delivery Charge</option>
            </select>
          </div>
          <div>
            <label style={labelStyle}>Fixed Delivery Charge (₹)</label>
            <input
              type="number"
              step="0.01"
              min="0"
              style={inputStyle}
              value={form.fixed_delivery_charge}
              onChange={(e) => updateField('fixed_delivery_charge', e.target.value)}
            />
          </div>
          <div>
            <label style={labelStyle}>Maximum Delivery Distance (metres)</label>
            <input
              type="number"
              min="1"
              style={inputStyle}
              value={form.max_delivery_distance_meters}
              onChange={(e) => updateField('max_delivery_distance_meters', e.target.value)}
            />
          </div>
        </div>
      </div>

      <div style={cardStyle}>
        <h3 style={{ marginTop: 0 }}>2. Minimum Order &amp; Free Delivery Thresholds</h3>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 14 }}>
          <div>
            <label style={labelStyle}>Minimum Order Amount (₹)</label>
            <input
              type="number"
              step="0.01"
              min="0"
              style={inputStyle}
              value={form.minimum_order_amount}
              onChange={(e) => updateField('minimum_order_amount', e.target.value)}
            />
          </div>
          <div>
            <label style={labelStyle}>Distance-Based Min Order Threshold (metres)</label>
            <input
              type="number"
              min="0"
              style={inputStyle}
              value={form.distance_min_order_threshold_meters}
              onChange={(e) => updateField('distance_min_order_threshold_meters', e.target.value)}
            />
          </div>
          <div>
            <label style={labelStyle}>Distance-Based Minimum Order Amount (₹)</label>
            <input
              type="number"
              step="0.01"
              min="0"
              style={inputStyle}
              value={form.distance_based_min_order_amount}
              onChange={(e) => updateField('distance_based_min_order_amount', e.target.value)}
            />
          </div>
          <div>
            <label style={labelStyle}>Free Delivery Distance (metres)</label>
            <input
              type="number"
              min="0"
              style={inputStyle}
              value={form.free_delivery_distance_meters}
              onChange={(e) => updateField('free_delivery_distance_meters', e.target.value)}
            />
          </div>
          <div>
            <label style={labelStyle}>Free Delivery Above Order Amount (₹)</label>
            <input
              type="number"
              step="0.01"
              min="0"
              style={inputStyle}
              value={form.free_delivery_min_order_amount}
              onChange={(e) => updateField('free_delivery_min_order_amount', e.target.value)}
            />
          </div>
        </div>
      </div>

      <div style={cardStyle}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
          <h3 style={{ margin: 0 }}>3. Distance-Based Delivery Slabs</h3>
          <button
            type="button"
            onClick={addSlab}
            style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid #2563EB', background: '#EFF6FF', color: '#2563EB', fontWeight: 600 }}
          >
            + Add Slab
          </button>
        </div>

        {(form.delivery_slabs || []).map((slab, idx) => (
          <div key={idx} style={{ display: 'grid', gridTemplateColumns: '1fr 1fr auto', gap: 10, alignItems: 'end', marginBottom: 10 }}>
            <div>
              <label style={labelStyle}>Up to Distance (metres)</label>
              <input
                type="number"
                min="1"
                style={inputStyle}
                value={slab.max_distance_meters}
                onChange={(e) => updateSlab(idx, 'max_distance_meters', Number(e.target.value))}
              />
            </div>
            <div>
              <label style={labelStyle}>Delivery Charge (₹)</label>
              <input
                type="number"
                step="0.01"
                min="0"
                style={inputStyle}
                value={slab.charge}
                onChange={(e) => updateSlab(idx, 'charge', e.target.value)}
              />
            </div>
            <button
              type="button"
              onClick={() => removeSlab(idx)}
              disabled={(form.delivery_slabs || []).length <= 1}
              style={{ padding: '8px 12px', borderRadius: 8, border: '1px solid #FECACA', background: '#FEF2F2', color: '#DC2626' }}
            >
              Remove
            </button>
          </div>
        ))}

        <div style={{ marginTop: 14, paddingTop: 14, borderTop: '1px solid #E2E8F0', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 14 }}>
          <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 600 }}>
            <input
              type="checkbox"
              checked={Boolean(form.extra_charge_per_km_enabled)}
              onChange={(e) => updateField('extra_charge_per_km_enabled', e.target.checked)}
            />
            Enable Extra Charge Per KM (beyond last slab, within max distance)
          </label>
          <div>
            <label style={labelStyle}>Extra Charge Per KM (₹)</label>
            <input
              type="number"
              step="0.01"
              min="0"
              style={inputStyle}
              value={form.extra_charge_per_km}
              onChange={(e) => updateField('extra_charge_per_km', e.target.value)}
              disabled={!form.extra_charge_per_km_enabled}
            />
          </div>
        </div>
      </div>

      <button
        type="submit"
        disabled={saving}
        style={{
          padding: '12px 24px',
          borderRadius: 10,
          border: 'none',
          background: '#2563EB',
          color: '#fff',
          fontWeight: 700,
          fontSize: '0.95rem',
          cursor: 'pointer',
        }}
      >
        {saving ? 'Saving Settings...' : 'Save Delivery Settings'}
      </button>
    </form>
  )
}
