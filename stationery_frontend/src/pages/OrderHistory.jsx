import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { getOrders, cancelOrder, createRefundRequest } from '../api/api'
import { useAuth } from '../context/AuthContext'
import { useToast } from '../context/ToastContext'
import Header from '../components/Header'
import Footer from '../components/Footer'
import styles from './OrderHistory.module.css'

const STATUS_CONFIG = {
  pending:   { label: 'Pending',   color: '#F59E0B', bg: '#FFFBEB', icon: '⏳' },
  confirmed: { label: 'Confirmed', color: '#3B82F6', bg: '#EFF6FF', icon: '✔️' },
  shipped:   { label: 'Shipped',   color: '#7C3AED', bg: '#F5F3FF', icon: '🚚' },
  delivered: { label: 'Delivered', color: '#10B981', bg: '#ECFDF5', icon: '🎁' },
  cancelled: { label: 'Cancelled', color: '#EF4444', bg: '#FEF2F2', icon: '❌' },
}

const STEPS = ['pending', 'confirmed', 'shipped', 'delivered']

function OrderTracker({ status }) {
  if (status === 'cancelled') return null
  const currentIdx = STEPS.indexOf(status)
  return (
    <div className={styles.tracker}>
      {STEPS.map((step, i) => (
        <div key={step} className={`${styles.trackerStep} ${i <= currentIdx ? styles.trackerDone : ''}`}>
          <div className={styles.trackerDot}>
            {i <= currentIdx ? (
              <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3">
                <path d="M20 6L9 17l-5-5"/>
              </svg>
            ) : null}
          </div>
          <span className={styles.trackerLabel}>{STATUS_CONFIG[step]?.label || step}</span>
          {i < STEPS.length - 1 && <div className={`${styles.trackerLine} ${i < currentIdx ? styles.trackerLineDone : ''}`} />}
        </div>
      ))}
    </div>
  )
}

function normalizeArray(data) {
  if (!data) return []
  if (Array.isArray(data)) return data
  if (Array.isArray(data.results)) return data.results
  if (Array.isArray(data.data)) return data.data
  return []
}

export default function OrderHistory() {
  const { isLoggedIn } = useAuth()
  const toast = useToast()
  const navigate = useNavigate()
  const [orders, setOrders] = useState([])
  const [loading, setLoading] = useState(true)
  const [expanded, setExpanded] = useState(null)
  const [cancellingId, setCancellingId] = useState(null)
  const [cancelTarget, setCancelTarget] = useState(null)
  const [cancelReason, setCancelReason] = useState('')
  const [refundTarget, setRefundTarget] = useState(null)
  const [refundForm, setRefundForm] = useState({ reason_category: 'damaged', description: '', amount: '' })
  const [submittingRefund, setSubmittingRefund] = useState(false)

  const reloadOrders = () => {
    getOrders()
      .then(res => setOrders(normalizeArray(res?.data)))
      .catch(() => { setOrders([]) })
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    if (!isLoggedIn) { navigate('/auth'); return }
    reloadOrders()
  }, [isLoggedIn, navigate])

  const handleCancelSubmit = async (e) => {
    e.preventDefault()
    if (!cancelTarget) return
    if (!cancelReason.trim()) {
      toast.error('Please enter a cancellation reason.')
      return
    }
    setCancellingId(cancelTarget.id)
    try {
      const res = await cancelOrder(cancelTarget.id, cancelReason.trim())
      toast.success(res.data?.detail || `Order #${cancelTarget.id} updated.`)
      setCancelTarget(null)
      setCancelReason('')
      reloadOrders()
    } catch (err) {
      toast.error(err.response?.data?.error || 'Failed to cancel order.')
    } finally {
      setCancellingId(null)
    }
  }

  const handleRefundSubmit = async (e) => {
    e.preventDefault()
    if (!refundTarget) return
    if (!refundForm.description.trim()) {
      toast.error('Please describe the issue for your refund request.')
      return
    }
    setSubmittingRefund(true)
    try {
      await createRefundRequest({
        order: refundTarget.id,
        reason_category: refundForm.reason_category,
        description: refundForm.description.trim(),
        amount: refundForm.amount || refundTarget.total_amount,
      })
      toast.success(`Refund request submitted for Order #${refundTarget.id}.`)
      setRefundTarget(null)
      setRefundForm({ reason_category: 'damaged', description: '', amount: '' })
      reloadOrders()
    } catch (err) {
      toast.error(err.response?.data?.error || 'Failed to submit refund request.')
    } finally {
      setSubmittingRefund(false)
    }
  }

  return (
    <div className={styles.page}>
      <Header />
      <main className={styles.content}>
        <div className={styles.pageHeader}>
          <div>
            <h1 className={styles.pageTitle}>My Orders</h1>
            <p className={styles.pageSubtitle}>{orders.length} order{orders.length !== 1 ? 's' : ''} placed</p>
          </div>
          <button className={styles.shopBtn} onClick={() => navigate('/')}>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <path d="M6 2L3 6v14a2 2 0 002 2h14a2 2 0 002-2V6l-3-4zM3 6h18M16 10a4 4 0 01-8 0"/>
            </svg>
            Shop More
          </button>
        </div>

        {loading && (
          <div className={styles.loading}>
            {[1,2,3].map(i => <div key={i} className={`skeleton ${styles.orderSkeleton}`} />)}
          </div>
        )}

        {!loading && orders.length === 0 && (
          <div className={styles.empty}>
            <div className={styles.emptyIcon}>📦</div>
            <h2 className={styles.emptyTitle}>No orders yet</h2>
            <p className={styles.emptyDesc}>When you place orders, they'll appear here.</p>
            <button className={styles.emptyBtn} onClick={() => navigate('/')}>Start Shopping</button>
          </div>
        )}

        <div className={styles.orderList}>
          {orders.map(order => {
            const st = STATUS_CONFIG[order.status] || STATUS_CONFIG.pending
            const isOpen = expanded === order.id
            return (
              <div key={order.id} className={`${styles.orderCard} ${isOpen ? styles.orderCardOpen : ''}`}>
                <div className={styles.orderHeader} onClick={() => setExpanded(isOpen ? null : order.id)}>
                  <div className={styles.orderLeft}>
                    <div className={styles.orderNumber}>Order #{order.id}</div>
                    <div className={styles.orderDate}>
                      {new Date(order.created_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}
                    </div>
                  </div>
                  <div className={styles.orderRight}>
                    <span className={styles.statusBadge} style={{ background: st.bg, color: st.color }}>
                      {st.icon} {st.label}
                    </span>
                    <span className={styles.orderTotal}>₹{parseFloat(order.total_amount).toFixed(0)}</span>
                    <div className={`${styles.chevron} ${isOpen ? styles.chevronOpen : ''}`}>
                      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                        <path d="M6 9l6 6 6-6"/>
                      </svg>
                    </div>
                  </div>
                </div>

                {isOpen && (
                  <div className={styles.orderBody}>
                    <OrderTracker status={order.status} />

                    <div className={styles.itemsSection}>
                      <h3 className={styles.sectionTitle}>Items</h3>
                      <div className={styles.itemsList}>
                        {order.items?.map((item, i) => (
                          <div key={i} className={styles.item}>
                            <span className={styles.itemName}>{item.product_name || `Item #${item.product}`}</span>
                            <span className={styles.itemQty}>×{item.quantity}</span>
                            <span className={styles.itemPrice}>₹{parseFloat(item.unit_price).toFixed(0)}</span>
                            <span className={styles.itemSubtotal}>₹{parseFloat(item.subtotal || (item.unit_price * item.quantity)).toFixed(0)}</span>
                          </div>
                        ))}
                      </div>
                    </div>

                    <div className={styles.infoGrid}>
                      <div className={styles.infoCard}>
                        <p className={styles.infoLabel}>
                          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0118 0z"/>
                            <circle cx="12" cy="10" r="3"/>
                          </svg>
                          Delivery Address
                        </p>
                        <p className={styles.infoValue}>
                          {order.address?.name}<br/>
                          {order.address?.address_line1} {order.address?.address_line2 ? `, ${order.address.address_line2}` : ''}<br/>
                          {order.address?.city}, {order.address?.state} – {order.address?.pincode}
                        </p>
                      </div>
                      <div className={styles.infoCard}>
                        <p className={styles.infoLabel}>
                          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <rect x="1" y="4" width="22" height="16" rx="2"/>
                            <path d="M1 10h22"/>
                          </svg>
                          Payment
                        </p>
                        <p className={styles.infoValue}>Cash on Delivery</p>
                        {order.product_subtotal && (
                          <p style={{ fontSize: '0.82rem', color: '#475569', marginTop: 4 }}>
                            Subtotal: ₹{parseFloat(order.product_subtotal).toFixed(2)}
                          </p>
                        )}
                        {order.delivery_distance_meters > 0 && (
                          <p style={{ fontSize: '0.82rem', color: '#475569' }}>
                            Distance: {order.delivery_distance_meters >= 1000
                              ? `${(order.delivery_distance_meters / 1000).toFixed(2)} km`
                              : `${order.delivery_distance_meters} m`}
                          </p>
                        )}
                        <p style={{ fontSize: '0.82rem', color: '#475569' }}>
                          Delivery: {Number(order.delivery_charge || 0) === 0
                            ? 'FREE'
                            : `₹${parseFloat(order.delivery_charge).toFixed(2)}`}
                        </p>
                        {Number(order.free_delivery_discount || 0) > 0 && (
                          <p style={{ fontSize: '0.82rem', color: '#059669' }}>
                            Free Delivery Discount: -₹{parseFloat(order.free_delivery_discount).toFixed(2)}
                          </p>
                        )}
                        {order.coupon && (
                          <p className={styles.couponTag}>🎁 Coupon: {order.coupon.code} – ₹{parseFloat(order.discount_amount || 0).toFixed(0)} off</p>
                        )}
                      </div>
                    </div>

                    {order.cancellations?.length > 0 && (
                      <div style={{ marginTop: 12, padding: 10, borderRadius: 8, background: '#FEF2F2', border: '1px solid #FECACA', fontSize: '0.84rem' }}>
                        <strong>Cancellation History</strong>
                        {order.cancellations.map(c => (
                          <div key={c.id} style={{ marginTop: 4, color: '#7F1D1D' }}>
                            [{c.status.toUpperCase()}] {c.reason} • {new Date(c.created_at).toLocaleString('en-IN')}
                            {c.review_note ? ` — Note: ${c.review_note}` : ''}
                          </div>
                        ))}
                      </div>
                    )}

                    {order.refunds?.length > 0 && (
                      <div style={{ marginTop: 12, padding: 10, borderRadius: 8, background: '#EFF6FF', border: '1px solid #BFDBFE', fontSize: '0.84rem' }}>
                        <strong>Refund Requests</strong>
                        {order.refunds.map(r => (
                          <div key={r.id} style={{ marginTop: 4, color: '#1E3A8A' }}>
                            #{r.id} ({r.reason_category}) — ₹{parseFloat(r.amount).toFixed(2)} — <strong>{r.status.toUpperCase()}</strong>
                            {r.admin_note ? ` • ${r.admin_note}` : ''}
                          </div>
                        ))}
                      </div>
                    )}

                    <div className={styles.orderFooter}>
                      <div className={styles.totalRow}>
                        <span>Final Payable Amount</span>
                        <span className={styles.totalAmt}>₹{parseFloat(order.total_amount).toFixed(2)}</span>
                      </div>
                      <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
                        {(order.status === 'pending' || (order.status === 'confirmed' && order.allow_cancellation_after_confirmation)) && (
                          <button
                            onClick={e => {
                              e.stopPropagation()
                              setCancelTarget(order)
                              setCancelReason('')
                            }}
                            disabled={cancellingId === order.id}
                            style={{
                              padding: '8px 14px',
                              borderRadius: '8px',
                              border: '1px solid #EF4444',
                              background: '#FEF2F2',
                              color: '#EF4444',
                              fontWeight: 600,
                              fontSize: '0.85rem',
                              cursor: 'pointer',
                              display: 'inline-flex',
                              alignItems: 'center',
                              gap: '6px'
                            }}
                          >
                            {order.status === 'confirmed' ? '✕ Request Cancellation' : '✕ Cancel Order'}
                          </button>
                        )}
                        {(order.status === 'delivered' || order.status === 'cancelled') && (
                          <button
                            onClick={e => {
                              e.stopPropagation()
                              setRefundTarget(order)
                              setRefundForm({
                                reason_category: order.status === 'cancelled' ? 'cancelled_prepaid' : 'damaged',
                                description: '',
                                amount: String(order.total_amount),
                              })
                            }}
                            style={{
                              padding: '8px 14px',
                              borderRadius: '8px',
                              border: '1px solid #2563EB',
                              background: '#EFF6FF',
                              color: '#2563EB',
                              fontWeight: 600,
                              fontSize: '0.85rem',
                              cursor: 'pointer',
                            }}
                          >
                            ↩ Request Refund
                          </button>
                        )}
                        <button className={styles.receiptBtn}
                          onClick={e => { e.stopPropagation(); navigate(`/order-confirmation/${order.id}`) }}>
                          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                            <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><polyline points="14,2 14,8 20,8"/>
                          </svg>
                          View Receipt
                        </button>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )
          })}
        </div>

        {cancelTarget && (
          <div style={{ position: 'fixed', inset: 0, background: 'rgba(15,23,42,0.55)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000, padding: 16 }}>
            <form onSubmit={handleCancelSubmit} style={{ background: '#fff', borderRadius: 14, padding: 24, maxWidth: 420, width: '100%' }}>
              <h3 style={{ marginTop: 0 }}>
                {cancelTarget.status === 'confirmed' ? `Request Cancellation for Order #${cancelTarget.id}` : `Cancel Order #${cancelTarget.id}`}
              </h3>
              <p style={{ fontSize: '0.88rem', color: '#475569' }}>
                Please provide a reason for cancelling this order.
              </p>
              <textarea
                rows={3}
                value={cancelReason}
                onChange={e => setCancelReason(e.target.value)}
                placeholder="Reason for cancellation..."
                required
                style={{ width: '100%', padding: 10, borderRadius: 8, border: '1px solid #CBD5E1', marginBottom: 14 }}
              />
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10 }}>
                <button type="button" onClick={() => setCancelTarget(null)} style={{ padding: '8px 14px', borderRadius: 8, border: '1px solid #CBD5E1', background: '#fff' }}>
                  Close
                </button>
                <button type="submit" disabled={cancellingId === cancelTarget.id} style={{ padding: '8px 16px', borderRadius: 8, border: 'none', background: '#EF4444', color: '#fff', fontWeight: 600 }}>
                  {cancellingId === cancelTarget.id ? 'Submitting...' : 'Confirm Cancellation'}
                </button>
              </div>
            </form>
          </div>
        )}

        {refundTarget && (
          <div style={{ position: 'fixed', inset: 0, background: 'rgba(15,23,42,0.55)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 1000, padding: 16 }}>
            <form onSubmit={handleRefundSubmit} style={{ background: '#fff', borderRadius: 14, padding: 24, maxWidth: 440, width: '100%' }}>
              <h3 style={{ marginTop: 0 }}>Request Refund for Order #{refundTarget.id}</h3>
              <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, marginBottom: 4 }}>Issue Category</label>
              <select
                value={refundForm.reason_category}
                onChange={e => setRefundForm(f => ({ ...f, reason_category: e.target.value }))}
                style={{ width: '100%', padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', marginBottom: 12 }}
              >
                <option value="damaged">Damaged Product</option>
                <option value="incorrect">Incorrect Product</option>
                <option value="missing">Missing Product</option>
                <option value="cancelled_prepaid">Cancelled Prepaid Order</option>
                <option value="other">Other</option>
              </select>
              <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, marginBottom: 4 }}>Refund Amount (₹)</label>
              <input
                type="number"
                step="0.01"
                min="1"
                max={refundTarget.total_amount}
                value={refundForm.amount}
                onChange={e => setRefundForm(f => ({ ...f, amount: e.target.value }))}
                required
                style={{ width: '100%', padding: 8, borderRadius: 8, border: '1px solid #CBD5E1', marginBottom: 12 }}
              />
              <label style={{ display: 'block', fontSize: '0.85rem', fontWeight: 600, marginBottom: 4 }}>Description</label>
              <textarea
                rows={3}
                value={refundForm.description}
                onChange={e => setRefundForm(f => ({ ...f, description: e.target.value }))}
                placeholder="Describe the issue..."
                required
                style={{ width: '100%', padding: 10, borderRadius: 8, border: '1px solid #CBD5E1', marginBottom: 14 }}
              />
              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10 }}>
                <button type="button" onClick={() => setRefundTarget(null)} style={{ padding: '8px 14px', borderRadius: 8, border: '1px solid #CBD5E1', background: '#fff' }}>
                  Close
                </button>
                <button type="submit" disabled={submittingRefund} style={{ padding: '8px 16px', borderRadius: 8, border: 'none', background: '#2563EB', color: '#fff', fontWeight: 600 }}>
                  {submittingRefund ? 'Submitting...' : 'Submit Refund Request'}
                </button>
              </div>
            </form>
          </div>
        )}
      </main>
      <Footer />
    </div>
  )
}
