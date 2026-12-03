import { useEffect, useState } from 'react'
import {
  getCancellations,
  getRefunds,
  reviewCancellation,
  updateRefundRequest,
} from '../api/api'
import { useToast } from '../context/ToastContext'

const cardStyle = {
  background: '#fff',
  borderRadius: 14,
  padding: 20,
  border: '1px solid #E2E8F0',
  marginBottom: 16,
}

export default function CancellationsRefundsPanel() {
  const toast = useToast()
  const [cancellations, setCancellations] = useState([])
  const [refunds, setRefunds] = useState([])
  const [loading, setLoading] = useState(true)

  const loadAll = () => {
    setLoading(true)
    Promise.all([
      getCancellations().catch(() => ({ data: [] })),
      getRefunds().catch(() => ({ data: [] })),
    ])
      .then(([cRes, rRes]) => {
        setCancellations(cRes.data || [])
        setRefunds(rRes.data || [])
      })
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    loadAll()
  }, [])

  const handleReviewCancellation = async (id, decision) => {
    const note = window.prompt(`Optional note for ${decision}:`, '') || ''
    try {
      await reviewCancellation(id, decision, note)
      toast.success(`Cancellation #${id} ${decision}.`)
      loadAll()
    } catch (err) {
      toast.error(err.response?.data?.error || 'Failed to review cancellation.')
    }
  }

  const handleRefundStatus = async (id, status) => {
    const note = window.prompt(`Optional note for refund status "${status}":`, '') || ''
    try {
      await updateRefundRequest(id, { status, admin_note: note })
      toast.success(`Refund #${id} updated to ${status}.`)
      loadAll()
    } catch (err) {
      toast.error(err.response?.data?.error || 'Failed to update refund.')
    }
  }

  if (loading) {
    return <div style={cardStyle}>Loading cancellations &amp; refunds...</div>
  }

  return (
    <div>
      <div style={cardStyle}>
        <h2 style={{ marginTop: 0 }}>Cancellation Requests &amp; History</h2>
        {cancellations.length === 0 ? (
          <p style={{ color: '#64748B' }}>No cancellation records yet.</p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {cancellations.map((c) => (
              <div key={c.id} style={{ padding: 12, borderRadius: 10, border: '1px solid #E2E8F0', background: '#F8FAFC' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                  <strong>Order #{c.order} — {c.status.toUpperCase()}</strong>
                  <span style={{ fontSize: '0.82rem', color: '#64748B' }}>
                    By {c.initiated_by_username || c.initiator_role} ({c.initiator_role}) • {new Date(c.created_at).toLocaleString('en-IN')}
                  </span>
                </div>
                <p style={{ margin: '6px 0', fontSize: '0.9rem' }}>Reason: {c.reason}</p>
                {c.review_note && (
                  <p style={{ margin: '4px 0', fontSize: '0.84rem', color: '#475569' }}>Review Note: {c.review_note}</p>
                )}
                {c.status === 'requested' && (
                  <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
                    <button
                      type="button"
                      onClick={() => handleReviewCancellation(c.id, 'approved')}
                      style={{ padding: '6px 12px', borderRadius: 8, border: 'none', background: '#10B981', color: '#fff', fontWeight: 600 }}
                    >
                      Approve &amp; Cancel Order
                    </button>
                    <button
                      type="button"
                      onClick={() => handleReviewCancellation(c.id, 'rejected')}
                      style={{ padding: '6px 12px', borderRadius: 8, border: 'none', background: '#EF4444', color: '#fff', fontWeight: 600 }}
                    >
                      Reject Request
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      <div style={cardStyle}>
        <h2 style={{ marginTop: 0 }}>Refund Requests</h2>
        {refunds.length === 0 ? (
          <p style={{ color: '#64748B' }}>No refund requests yet.</p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {refunds.map((r) => (
              <div key={r.id} style={{ padding: 12, borderRadius: 10, border: '1px solid #E2E8F0', background: '#F8FAFC' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                  <strong>Refund #{r.id} • Order #{r.order} • ₹{parseFloat(r.amount).toFixed(2)}</strong>
                  <span style={{ fontWeight: 700, color: '#1D4ED8' }}>{r.status.toUpperCase()}</span>
                </div>
                <p style={{ margin: '6px 0', fontSize: '0.88rem' }}>
                  Category: {r.reason_category} • Payment: {r.payment_method?.toUpperCase()} • Store: {r.store_name || 'N/A'}
                </p>
                <p style={{ margin: '4px 0', fontSize: '0.88rem' }}>{r.description}</p>
                {r.admin_note && (
                  <p style={{ margin: '4px 0', fontSize: '0.84rem', color: '#475569' }}>Note: {r.admin_note}</p>
                )}
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>
                  {['approved', 'processing', 'completed', 'rejected'].map((st) => (
                    <button
                      key={st}
                      type="button"
                      disabled={r.status === st}
                      onClick={() => handleRefundStatus(r.id, st)}
                      style={{
                        padding: '5px 10px',
                        borderRadius: 6,
                        border: '1px solid #CBD5E1',
                        background: r.status === st ? '#E2E8F0' : '#fff',
                        fontSize: '0.8rem',
                        fontWeight: 600,
                        cursor: r.status === st ? 'default' : 'pointer',
                      }}
                    >
                      Mark {st}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
