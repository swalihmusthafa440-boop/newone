import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '/api',
})

api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('stationery_access_token')
    if (token) config.headers.Authorization = `Bearer ${token}`
    return config
  },
  (error) => Promise.reject(error)
)

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config
    const url = originalRequest?.url || ''

    // Do not attempt token refresh for login, register, or token refresh endpoints
    if (
      error.response?.status === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      !url.includes('/auth/login') &&
      !url.includes('/auth/register') &&
      !url.includes('/auth/token/refresh') &&
      !url.includes('/auth/forgot-password') &&
      !url.includes('/auth/verify-security-answers') &&
      !url.includes('/auth/reset-password')
    ) {
      const refresh = localStorage.getItem('stationery_refresh_token')
      if (refresh) {
        originalRequest._retry = true
        try {
          const res = await api.post('/auth/token/refresh/', { refresh })
          const { access } = res.data
          localStorage.setItem('stationery_access_token', access)
          originalRequest.headers.Authorization = `Bearer ${access}`
          return api(originalRequest)
        } catch {
          localStorage.removeItem('stationery_access_token')
          localStorage.removeItem('stationery_refresh_token')
          localStorage.removeItem('stationery_user')
        }
      }
    }
    return Promise.reject(error)
  }
)

export const getProducts = (params = {}) => api.get('/products/', { params })
export const getProductDetail = (id) => api.get(`/products/${id}/`)
export const getCategories = () => api.get('/categories/')
export const getSavedAddresses = () => api.get('/addresses/')
export const saveAddress = (data) => api.post('/addresses/', data)
export const deleteAddress = (id) => api.delete(`/addresses/${id}/`)
export const placeOrder = (data) => api.post('/orders/', data)
export const getDeliveryChargePreview = (data) =>api.post('/delivery-charge/preview/', data)
export const getOrder = (id) => api.get(`/orders/${id}/`)
export const getOrders = () => api.get('/orders/')
export const loginUser = (data) => api.post('/auth/login/', data)
export const registerUser = (data) => api.post('/auth/register/', data)
export const refreshToken = (refresh) => api.post('/auth/token/refresh/', { refresh })
export const getProfile = () => api.get('/auth/profile/')
export const updateProfile = (data) => api.patch('/auth/profile/', data)
export const getSecurityQuestions = () => api.get('/auth/security-questions/')
export const setupSecurityQuestions = (data) => api.post('/auth/security-questions/setup/', data)
export const forgotPassword = (identifier) => api.post('/auth/forgot-password/', { identifier })
export const verifySecurityAnswers = (identifier, answers) =>
  api.post('/auth/verify-security-answers/', { identifier, answers })
export const resetPassword = (data) => api.post('/auth/reset-password/', data)
export const getReviews = (productId) => api.get(`/products/${productId}/reviews/`)
export const addReview = (productId, data) => api.post(`/products/${productId}/reviews/`, data)
export const validateCoupon = (code, order_amount = 0) => api.post('/coupons/validate/', { code, order_amount })
export const getAdminStats = () => api.get('/admin-stats/')
export const updateProduct = (id, data) =>
  api.patch(`/products/${id}/`, data)
export const createProduct = (data) =>
  api.post('/products/', data)
export const deleteProduct = (id) => api.delete(`/products/${id}/`)
export const updateOrderStatus = (id, status) => api.patch(`/orders/${id}/`, { status })
export const sendChatMessage = (message, context = {}, cart_items = []) => api.post('/chatbot/', { message, context, cart_items })
/* Delivery cash handover */
export const getDeliveryHandover = (orderId) =>
  api.get(`/orders/${orderId}/delivery-handover/`)
export const saveDeliveryHandover = (orderId, data) =>
  api.post(`/orders/${orderId}/delivery-handover/`, data)
/* Admin customer credits */
export const getAdminCredits = (params = {}) =>
  api.get('/credits/', { params })
export const getCreditDetails = (creditId) =>
  api.get(`/credits/${creditId}/`)
export const updateCustomerCredit = (creditId, data) =>
  api.patch(`/credits/${creditId}/`, data)
export const recordCreditPayment = (creditId, data) =>
  api.post(`/credits/${creditId}/payments/`, data)
/* Customer's own credits */
export const getMyCredits = () =>
  api.get('/my-credits/')
// Public: Homepage advertisements
export const getActiveAdvertisements = () =>
  api.get('/advertisements/active/')
// Admin: Get all advertisements
export const getAdvertisements = () =>
  api.get('/admin/advertisements/')
// Admin: Upload advertisement
export const createAdvertisement = (formData) =>
  api.post('/admin/advertisements/', formData)
// Admin: Update advertisement
export const updateAdvertisement = (id, formData) =>
  api.patch(`/admin/advertisements/${id}/`, formData)
// Admin: Delete advertisement
export const deleteAdvertisement = (id) =>
  api.delete(`/admin/advertisements/${id}/`)
/* In-app notifications */
export const getNotifications = () =>
  api.get('/notifications/')

export const markNotificationRead = (notificationId) =>
  api.patch(`/notifications/${notificationId}/read/`)

/* Delivery Settings & Store Location */
export const getDeliverySettings = () => api.get('/delivery-settings/')
export const updateDeliverySettings = (data) => api.patch('/delivery-settings/', data)
export const getAdminAllDeliverySettings = () => api.get('/admin/delivery-settings/')
export const getStoreLocation = () => api.get('/auth/store/location/')
export const updateStoreLocation = (data) => api.patch('/auth/store/location/', data)

/* Order Cancellation & Refunds */
export const cancelOrder = (orderId, reason) =>
  api.post(`/orders/${orderId}/cancel/`, { reason })
export const getCancellations = () => api.get('/cancellations/')
export const reviewCancellation = (id, decision, review_note = '') =>
  api.patch(`/cancellations/${id}/review/`, { decision, review_note })
export const getRefunds = () => api.get('/refunds/')
export const createRefundRequest = (data) => api.post('/refunds/', data)
export const updateRefundRequest = (id, data) => api.patch(`/refunds/${id}/`, data)

/* Policy Management */
export const getPolicies = () => api.get('/policies/')
export const getPolicy = (slug) => api.get(`/policies/${slug}/`)
export const updatePolicy = (slug, data) => api.patch(`/policies/${slug}/`, data)

export default api
