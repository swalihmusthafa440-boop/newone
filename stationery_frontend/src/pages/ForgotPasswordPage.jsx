import { useState, useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  forgotPassword,
  verifySecurityAnswers,
  resetPassword,
} from '../api/api'
import { useToast } from '../context/ToastContext'
import authStyles from './AuthPage.module.css'
import styles from './ForgotPasswordPage.module.css'

const STEP_IDENTIFY = 'identify'
const STEP_QUESTIONS = 'questions'
const STEP_RESET = 'reset'
const STEP_SUCCESS = 'success'

export default function ForgotPasswordPage() {
  const [step, setStep] = useState(STEP_IDENTIFY)
  const [identifier, setIdentifier] = useState('')
  const [questions, setQuestions] = useState([])
  const [answers, setAnswers] = useState({})
  const [resetToken, setResetToken] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showNewPassword, setShowNewPassword] = useState(false)
  const [showConfirmPassword, setShowConfirmPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [errorMsg, setErrorMsg] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})

  const toast = useToast()
  const navigate = useNavigate()

  useEffect(() => {
    if (step !== STEP_SUCCESS) return undefined
    const timer = setTimeout(() => {
      navigate('/auth', { replace: true })
    }, 2500)
    return () => clearTimeout(timer)
  }, [step, navigate])

  const handleIdentifySubmit = async (e) => {
    e.preventDefault()
    setErrorMsg('')
    setFieldErrors({})

    const trimmed = identifier.trim()
    if (!trimmed) {
      setFieldErrors({ identifier: 'Please enter your username or mobile number.' })
      return
    }

    setLoading(true)
    try {
      const res = await forgotPassword(trimmed)
      const fetchedQuestions = res.data?.questions || []
      setQuestions(fetchedQuestions)
      const initialAnswers = {}
      fetchedQuestions.forEach((q) => {
        initialAnswers[q.key] = ''
      })
      setAnswers(initialAnswers)
      setStep(STEP_QUESTIONS)
    } catch (err) {
      const msg =
        err.response?.data?.detail ||
        'Unable to process password recovery. Please try again.'
      setErrorMsg(msg)
      toast.error(msg)
    } finally {
      setLoading(false)
    }
  }

  const handleAnswerChange = (key, value) => {
    setAnswers((prev) => ({ ...prev, [key]: value }))
    if (fieldErrors[key]) {
      setFieldErrors((prev) => ({ ...prev, [key]: '' }))
    }
    if (errorMsg) setErrorMsg('')
  }

  const handleVerifySubmit = async (e) => {
    e.preventDefault()
    setErrorMsg('')
    const errs = {}
    questions.forEach((q) => {
      if (!(answers[q.key] || '').trim()) {
        errs[q.key] = 'Answer is required.'
      }
    })
    if (Object.keys(errs).length > 0) {
      setFieldErrors(errs)
      return
    }

    setLoading(true)
    try {
      const payloadAnswers = questions.map((q) => ({
        question_key: q.key,
        answer: answers[q.key],
      }))
      const res = await verifySecurityAnswers(identifier.trim(), payloadAnswers)
      setResetToken(res.data.reset_token)
      toast.success('Security answers verified!')
      setStep(STEP_RESET)
    } catch (err) {
      const msg =
        err.response?.data?.detail ||
        'Verification failed. Please check your answers and try again.'
      setErrorMsg(msg)
      toast.error(msg)
    } finally {
      setLoading(false)
    }
  }

  const handleResetSubmit = async (e) => {
    e.preventDefault()
    setErrorMsg('')
    const errs = {}

    if (!newPassword) {
      errs.newPassword = 'New password is required.'
    } else if (newPassword.length < 8) {
      errs.newPassword = 'Password must be at least 8 characters.'
    }
    if (!confirmPassword) {
      errs.confirmPassword = 'Please confirm your new password.'
    } else if (newPassword !== confirmPassword) {
      errs.confirmPassword = 'Passwords do not match.'
    }

    if (Object.keys(errs).length > 0) {
      setFieldErrors(errs)
      return
    }

    setLoading(true)
    try {
      await resetPassword({
        reset_token: resetToken,
        new_password: newPassword,
        confirm_password: confirmPassword,
      })
      toast.success('Password Reset Successful!')
      setStep(STEP_SUCCESS)
    } catch (err) {
      const data = err.response?.data
      const msg =
        data?.errors?.join(' ') ||
        data?.detail ||
        'Could not reset password. Please try again.'
      setErrorMsg(msg)
      toast.error(data?.detail || 'Could not reset password.')
    } finally {
      setLoading(false)
    }
  }

  const stepIndex =
    step === STEP_IDENTIFY ? 1 : step === STEP_QUESTIONS ? 2 : step === STEP_RESET ? 3 : 4

  return (
    <div className={authStyles.page}>
      <div className={authStyles.container}>
        {/* Left Brand Panel */}
        <div className={authStyles.leftPanel}>
          <div className={authStyles.brandSection}>
            <div className={authStyles.logo}>
              <svg width="48" height="48" viewBox="0 0 28 28" fill="none">
                <rect width="28" height="28" rx="8" fill="white" fillOpacity="0.2" />
                <path
                  d="M7 8h14M7 12h10M7 16h12M7 20h8"
                  stroke="white"
                  strokeWidth="2"
                  strokeLinecap="round"
                />
              </svg>
            </div>
            <h1 className={authStyles.brandName}>Zyru Mart</h1>
            <p className={authStyles.brandTagline}>
              Secure Account Recovery via Security Questions
            </p>
          </div>
          <div className={authStyles.features}>
            {[
              ['🔐', 'No OTP Required', 'Recover access using your personal security questions'],
              ['🛡️', 'Encrypted Answers', 'Your answers are securely hashed and never exposed'],
              ['⚡', 'Instant Reset', 'Set a new password immediately after verification'],
            ].map(([icon, title, desc]) => (
              <div key={title} className={authStyles.feature}>
                <span className={authStyles.featureIcon}>{icon}</span>
                <div>
                  <p className={authStyles.featureTitle}>{title}</p>
                  <p className={authStyles.featureDesc}>{desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Right Panel */}
        <div className={authStyles.rightPanel}>
          <div className={authStyles.card}>
            <div className={authStyles.cardBody}>
              {/* Step Indicator */}
              {step !== STEP_SUCCESS && (
                <div className={styles.stepBar} aria-label="Recovery progress">
                  {[1, 2, 3].map((num) => (
                    <div
                      key={num}
                      className={`${styles.stepDot} ${
                        stepIndex >= num ? styles.stepDotActive : ''
                      }`}
                    >
                      <span>{num}</span>
                    </div>
                  ))}
                </div>
              )}

              {step === STEP_IDENTIFY && (
                <>
                  <h2 className={authStyles.title}>Forgot Password</h2>
                  <p className={authStyles.subtitle}>
                    Enter your registered username or mobile number to continue.
                  </p>

                  {errorMsg && (
                    <div className={styles.alertError} role="alert">
                      {errorMsg}
                    </div>
                  )}

                  <form onSubmit={handleIdentifySubmit} noValidate className={authStyles.form}>
                    <div className={authStyles.field}>
                      <label className={authStyles.label} htmlFor="fp-identifier">
                        Username or Mobile Number *
                      </label>
                      <input
                        id="fp-identifier"
                        name="identifier"
                        type="text"
                        value={identifier}
                        onChange={(e) => {
                          setIdentifier(e.target.value)
                          if (fieldErrors.identifier) setFieldErrors({})
                          if (errorMsg) setErrorMsg('')
                        }}
                        className={`${authStyles.input} ${
                          fieldErrors.identifier ? authStyles.inputError : ''
                        }`}
                        placeholder="e.g. johndoe or 9876543210"
                        autoComplete="username"
                      />
                      {fieldErrors.identifier && (
                        <p className={authStyles.err}>{fieldErrors.identifier}</p>
                      )}
                    </div>

                    <button
                      type="submit"
                      className={authStyles.submitBtn}
                      disabled={loading}
                    >
                      {loading ? (
                        <>
                          <span className={authStyles.spinner} /> Checking account...
                        </>
                      ) : (
                        'Continue'
                      )}
                    </button>
                  </form>
                </>
              )}

              {step === STEP_QUESTIONS && (
                <>
                  <h2 className={authStyles.title}>Verify Security Questions</h2>
                  <p className={authStyles.subtitle}>
                    Answer all 3 security questions configured for your account.
                  </p>

                  {errorMsg && (
                    <div className={styles.alertError} role="alert">
                      {errorMsg}
                    </div>
                  )}

                  <form onSubmit={handleVerifySubmit} noValidate className={authStyles.form}>
                    {questions.map((q, idx) => (
                      <div key={q.key} className={authStyles.field}>
                        <label
                          className={authStyles.label}
                          htmlFor={`fp-q-${q.key}`}
                        >
                          {idx + 1}. {q.question} *
                        </label>
                        <input
                          id={`fp-q-${q.key}`}
                          type="text"
                          value={answers[q.key] || ''}
                          onChange={(e) => handleAnswerChange(q.key, e.target.value)}
                          className={`${authStyles.input} ${
                            fieldErrors[q.key] ? authStyles.inputError : ''
                          }`}
                          placeholder="Your answer"
                          autoComplete="off"
                        />
                        {fieldErrors[q.key] && (
                          <p className={authStyles.err}>{fieldErrors[q.key]}</p>
                        )}
                      </div>
                    ))}

                    <button
                      type="submit"
                      className={authStyles.submitBtn}
                      disabled={loading}
                    >
                      {loading ? (
                        <>
                          <span className={authStyles.spinner} /> Verifying answers...
                        </>
                      ) : (
                        'Verify Answers'
                      )}
                    </button>

                    <button
                      type="button"
                      className={styles.secondaryBtn}
                      onClick={() => {
                        setStep(STEP_IDENTIFY)
                        setErrorMsg('')
                        setFieldErrors({})
                      }}
                      disabled={loading}
                    >
                      Use a different username or mobile
                    </button>
                  </form>
                </>
              )}

              {step === STEP_RESET && (
                <>
                  <h2 className={authStyles.title}>Set New Password</h2>
                  <p className={authStyles.subtitle}>
                    Choose a strong password for your Zyru Mart account.
                  </p>

                  {errorMsg && (
                    <div className={styles.alertError} role="alert">
                      {errorMsg}
                    </div>
                  )}

                  <form onSubmit={handleResetSubmit} noValidate className={authStyles.form}>
                    <div className={authStyles.field}>
                      <label className={authStyles.label} htmlFor="fp-new-password">
                        New Password *
                      </label>
                      <div className={authStyles.passwordWrap}>
                        <input
                          id="fp-new-password"
                          type={showNewPassword ? 'text' : 'password'}
                          value={newPassword}
                          onChange={(e) => {
                            setNewPassword(e.target.value)
                            if (fieldErrors.newPassword) {
                              setFieldErrors((prev) => ({ ...prev, newPassword: '' }))
                            }
                            if (errorMsg) setErrorMsg('')
                          }}
                          className={`${authStyles.input} ${
                            fieldErrors.newPassword ? authStyles.inputError : ''
                          }`}
                          placeholder="Min. 8 characters"
                          autoComplete="new-password"
                        />
                        <button
                          type="button"
                          className={authStyles.passwordToggle}
                          onClick={() => setShowNewPassword((v) => !v)}
                          aria-label={showNewPassword ? 'Hide password' : 'Show password'}
                        >
                          {showNewPassword ? '🙈' : '👁️'}
                        </button>
                      </div>
                      {fieldErrors.newPassword && (
                        <p className={authStyles.err}>{fieldErrors.newPassword}</p>
                      )}
                    </div>

                    <div className={authStyles.field}>
                      <label className={authStyles.label} htmlFor="fp-confirm-password">
                        Confirm Password *
                      </label>
                      <div className={authStyles.passwordWrap}>
                        <input
                          id="fp-confirm-password"
                          type={showConfirmPassword ? 'text' : 'password'}
                          value={confirmPassword}
                          onChange={(e) => {
                            setConfirmPassword(e.target.value)
                            if (fieldErrors.confirmPassword) {
                              setFieldErrors((prev) => ({ ...prev, confirmPassword: '' }))
                            }
                            if (errorMsg) setErrorMsg('')
                          }}
                          className={`${authStyles.input} ${
                            fieldErrors.confirmPassword ? authStyles.inputError : ''
                          }`}
                          placeholder="Repeat new password"
                          autoComplete="new-password"
                        />
                        <button
                          type="button"
                          className={authStyles.passwordToggle}
                          onClick={() => setShowConfirmPassword((v) => !v)}
                          aria-label={
                            showConfirmPassword ? 'Hide confirm password' : 'Show confirm password'
                          }
                        >
                          {showConfirmPassword ? '🙈' : '👁️'}
                        </button>
                      </div>
                      {fieldErrors.confirmPassword && (
                        <p className={authStyles.err}>{fieldErrors.confirmPassword}</p>
                      )}
                    </div>

                    <button
                      type="submit"
                      className={authStyles.submitBtn}
                      disabled={loading}
                    >
                      {loading ? (
                        <>
                          <span className={authStyles.spinner} /> Resetting password...
                        </>
                      ) : (
                        'Reset Password'
                      )}
                    </button>
                  </form>
                </>
              )}

              {step === STEP_SUCCESS && (
                <div className={styles.successBox}>
                  <div className={styles.successIcon}>✓</div>
                  <h2 className={authStyles.title}>Password Reset Successful</h2>
                  <p className={authStyles.subtitle}>
                    Your password has been updated securely. Redirecting you to Sign In...
                  </p>
                  <button
                    type="button"
                    className={authStyles.submitBtn}
                    onClick={() => navigate('/auth', { replace: true })}
                  >
                    Go to Sign In
                  </button>
                </div>
              )}

              {step !== STEP_SUCCESS && (
                <div className={styles.backRow}>
                  <Link to="/auth" className={styles.backLink}>
                    ← Back to Sign In
                  </Link>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
