import React, { useEffect, useState } from "react";
import {
  FaUserCircle,
  FaCamera,
  FaChevronRight,
  FaSignOutAlt,
  FaShieldAlt,
  FaPhone,
  FaCheckCircle,
  FaExclamationTriangle,
} from "react-icons/fa";

import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { useNavigate } from "react-router-dom";
import {
  getProfile,
  getSecurityQuestions,
  setupSecurityQuestions,
  updateProfile,
} from "../api/api";
import "./accountpage.css";

const DEFAULT_QUESTIONS = [
  { key: "first_school", question: "What was the name of your first school?" },
  { key: "childhood_nickname", question: "What was your childhood nickname?" },
  { key: "favourite_food", question: "What was your favourite childhood food?" },
  { key: "first_pet", question: "What was the name of your first pet?" },
  { key: "favourite_teacher", question: "Who was your favourite teacher?" },
];

function Profile() {
  const { user, logout, isLoggedIn, updateUser } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();

  const [availableQuestions, setAvailableQuestions] = useState(DEFAULT_QUESTIONS);
  const [configured, setConfigured] = useState(Boolean(user?.has_security_questions));
  const [slots, setSlots] = useState([
    { question_key: "first_school", answer: "" },
    { question_key: "childhood_nickname", answer: "" },
    { question_key: "favourite_food", answer: "" },
  ]);
  const [currentPassword, setCurrentPassword] = useState("");
  const [showCurrentPassword, setShowCurrentPassword] = useState(false);
  const [savingSecurity, setSavingSecurity] = useState(false);
  const [loadingSecurity, setLoadingSecurity] = useState(false);
  const [securityError, setSecurityError] = useState("");
  const [securitySuccess, setSecuritySuccess] = useState("");

  const [mobileNumber, setMobileNumber] = useState(user?.mobile_number || "");
  const [savingMobile, setSavingMobile] = useState(false);

  useEffect(() => {
    if (!isLoggedIn) return;
    let mounted = true;
    setLoadingSecurity(true);

    Promise.all([getSecurityQuestions(), getProfile()])
      .then(([sqRes, profRes]) => {
        if (!mounted) return;
        const avail = sqRes.data?.available_questions;
        if (Array.isArray(avail) && avail.length > 0) {
          setAvailableQuestions(avail);
        }
        const isConfigured = Boolean(sqRes.data?.configured);
        setConfigured(isConfigured);

        const selected = sqRes.data?.selected_questions || [];
        if (selected.length === 3) {
          setSlots(
            selected.map((q) => ({
              question_key: q.key,
              answer: "",
            }))
          );
        }

        if (profRes.data) {
          setMobileNumber(profRes.data.mobile_number || "");
          updateUser(profRes.data);
        }
      })
      .catch(() => {
        // Keep defaults if fetch fails
      })
      .finally(() => {
        if (mounted) setLoadingSecurity(false);
      });

    return () => {
      mounted = false;
    };
  }, [isLoggedIn, updateUser]);

  const displayName = user
    ? [user.first_name, user.last_name].filter(Boolean).join(" ") ||
      user.username ||
      "My Account"
    : "My Account";

  const email = user?.email || "";

  const handleLogout = () => {
    logout();
    navigate("/auth", { replace: true });
  };

  const handleSlotChange = (index, field, value) => {
    setSlots((prev) =>
      prev.map((item, idx) => (idx === index ? { ...item, [field]: value } : item))
    );
    if (securityError) setSecurityError("");
    if (securitySuccess) setSecuritySuccess("");
  };

  const handleSaveMobile = async (e) => {
    e.preventDefault();
    setSavingMobile(true);
    try {
      const res = await updateProfile({ mobile_number: mobileNumber.trim() });
      updateUser(res.data);
      setMobileNumber(res.data.mobile_number || "");
      toast.success("Mobile number updated!");
    } catch (err) {
      const msg =
        err.response?.data?.mobile_number?.[0] ||
        err.response?.data?.detail ||
        "Failed to update mobile number.";
      toast.error(msg);
    } finally {
      setSavingMobile(false);
    }
  };

  const handleSaveSecurityQuestions = async (e) => {
    e.preventDefault();
    setSecurityError("");
    setSecuritySuccess("");

    const selectedKeys = slots.map((s) => s.question_key);
    if (new Set(selectedKeys).size !== 3) {
      setSecurityError("Please select 3 different security questions.");
      return;
    }

    if (slots.some((s) => !s.answer.trim())) {
      setSecurityError("All 3 security question answers are required.");
      return;
    }

    if (!currentPassword) {
      setSecurityError("Please enter your current password to confirm changes.");
      return;
    }

    setSavingSecurity(true);
    try {
      const res = await setupSecurityQuestions({
        current_password: currentPassword,
        questions: slots.map((s) => ({
          question_key: s.question_key,
          answer: s.answer,
        })),
      });
      setConfigured(true);
      setCurrentPassword("");
      setSlots((prev) => prev.map((s) => ({ ...s, answer: "" })));
      if (user) {
        updateUser({ ...user, has_security_questions: true });
      }
      const msg = res.data?.detail || "Security questions saved successfully.";
      setSecuritySuccess(msg);
      toast.success(msg);
    } catch (err) {
      const msg =
        err.response?.data?.detail ||
        "Could not save security questions. Please check your password and try again.";
      setSecurityError(msg);
      toast.error(msg);
    } finally {
      setSavingSecurity(false);
    }
  };

  return (
    <div className="profile-page">
      {/* Top Navbar */}
      <header className="profile-navbar">
        <div
          className="profile-brand"
          onClick={() => navigate("/")}
          role="button"
        >
          <div className="image">
            <img src="Zyru Mart New.png" alt="Zyru Mart" />
          </div>

          <div className="brandname" />
          <h1>Zyru Mart</h1>
        </div>
      </header>

      <main className="profile-content">
        {/* Logged-in User Information */}
        <section className="profile-user-card">
          <div className="profile-avatar">
            <FaUserCircle />

            <button
              className="camera-button"
              aria-label="Change profile photo"
              onClick={() => navigate("/edit-profile")}
            >
              <FaCamera />
            </button>
          </div>

          <div className="profile-user-info">
            <h2>{displayName}</h2>
            <p>{email || (user?.username ? `@${user.username}` : "Guest")}</p>
            {mobileNumber && (
              <p className="profile-phone">
                <FaPhone /> {mobileNumber}
              </p>
            )}
          </div>
        </section>

        {!isLoggedIn ? (
          <section className="security-card">
            <div className="security-header">
              <div className="security-title-wrap">
                <FaShieldAlt className="security-icon" />
                <div>
                  <h3>Sign In Required</h3>
                  <p>Sign in to manage your account recovery and security questions.</p>
                </div>
              </div>
            </div>
            <button
              type="button"
              className="security-submit-btn"
              onClick={() => navigate("/auth")}
            >
              Sign In
            </button>
          </section>
        ) : (
          <>
            {/* Recovery Mobile Number */}
            <section className="security-card">
              <div className="security-header">
                <div className="security-title-wrap">
                  <FaPhone className="security-icon" />
                  <div>
                    <h3>Recovery Mobile Number</h3>
                    <p>
                      Optional: link a mobile number so you can also recover your password using it.
                    </p>
                  </div>
                </div>
              </div>

              <form onSubmit={handleSaveMobile} className="mobile-form">
                <input
                  type="tel"
                  className="security-input"
                  placeholder="Enter 10-digit mobile number"
                  value={mobileNumber}
                  onChange={(e) => setMobileNumber(e.target.value)}
                />
                <button
                  type="submit"
                  className="security-submit-btn mobile-save-btn"
                  disabled={savingMobile}
                >
                  {savingMobile ? "Saving..." : "Save Number"}
                </button>
              </form>
            </section>

            {/* Security Questions Section */}
            <section className="security-card">
              <div className="security-header">
                <div className="security-title-wrap">
                  <FaShieldAlt className="security-icon" />
                  <div>
                    <h3>Security Questions</h3>
                    <p>
                      Select 3 different security questions to recover your account if you forget your password.
                    </p>
                  </div>
                </div>
                <span
                  className={`security-badge ${
                    configured ? "security-badge-ok" : "security-badge-warn"
                  }`}
                >
                  {configured ? (
                    <>
                      <FaCheckCircle /> Configured
                    </>
                  ) : (
                    <>
                      <FaExclamationTriangle /> Not Configured
                    </>
                  )}
                </span>
              </div>

              {loadingSecurity ? (
                <p className="security-loading">Loading security settings...</p>
              ) : (
                <form onSubmit={handleSaveSecurityQuestions} className="security-form" noValidate>
                  {securityError && (
                    <div className="security-alert security-alert-error" role="alert">
                      {securityError}
                    </div>
                  )}
                  {securitySuccess && (
                    <div className="security-alert security-alert-success" role="status">
                      {securitySuccess}
                    </div>
                  )}

                  {slots.map((slot, idx) => {
                    const otherSelected = slots
                      .filter((_, i) => i !== idx)
                      .map((s) => s.question_key);

                    return (
                      <div key={idx} className="security-question-block">
                        <label
                          className="security-label"
                          htmlFor={`sq-select-${idx}`}
                        >
                          Question {idx + 1} *
                        </label>
                        <select
                          id={`sq-select-${idx}`}
                          className="security-select"
                          value={slot.question_key}
                          onChange={(e) =>
                            handleSlotChange(idx, "question_key", e.target.value)
                          }
                        >
                          {availableQuestions.map((q) => (
                            <option
                              key={q.key}
                              value={q.key}
                              disabled={otherSelected.includes(q.key)}
                            >
                              {q.question}
                            </option>
                          ))}
                        </select>

                        <input
                          id={`sq-answer-${idx}`}
                          type="text"
                          className="security-input"
                          placeholder={
                            configured
                              ? "Enter new answer to update"
                              : "Enter your answer"
                          }
                          value={slot.answer}
                          onChange={(e) =>
                            handleSlotChange(idx, "answer", e.target.value)
                          }
                          autoComplete="off"
                        />
                      </div>
                    );
                  })}

                  <div className="security-question-block">
                    <label className="security-label" htmlFor="sq-current-password">
                      Current Password (required to save/update) *
                    </label>
                    <div className="security-password-wrap">
                      <input
                        id="sq-current-password"
                        type={showCurrentPassword ? "text" : "password"}
                        className="security-input"
                        placeholder="Enter your current account password"
                        value={currentPassword}
                        onChange={(e) => {
                          setCurrentPassword(e.target.value);
                          if (securityError) setSecurityError("");
                        }}
                        autoComplete="current-password"
                      />
                      <button
                        type="button"
                        className="security-password-toggle"
                        onClick={() => setShowCurrentPassword((v) => !v)}
                        aria-label={
                          showCurrentPassword ? "Hide password" : "Show password"
                        }
                      >
                        {showCurrentPassword ? "🙈" : "👁️"}
                      </button>
                    </div>
                  </div>

                  <button
                    type="submit"
                    className="security-submit-btn"
                    disabled={savingSecurity}
                  >
                    {savingSecurity
                      ? "Saving Security Questions..."
                      : configured
                      ? "Update Security Questions"
                      : "Save Security Questions"}
                  </button>
                </form>
              )}
            </section>

            {/* Policies & Information */}
            <section className="account-security-card" style={{ marginBottom: 16 }}>
              <h3 style={{ marginTop: 0, marginBottom: 10 }}>Policies &amp; Delivery Information</h3>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
                <button type="button" className="security-submit-btn" style={{ width: 'auto', padding: '8px 14px' }} onClick={() => navigate('/policies/shipping-delivery')}>
                  Delivery Information
                </button>
                <button type="button" className="security-submit-btn" style={{ width: 'auto', padding: '8px 14px' }} onClick={() => navigate('/policies/privacy-policy')}>
                  Privacy Policy
                </button>
                <button type="button" className="security-submit-btn" style={{ width: 'auto', padding: '8px 14px' }} onClick={() => navigate('/policies/terms-and-conditions')}>
                  Terms &amp; Conditions
                </button>
                <button type="button" className="security-submit-btn" style={{ width: 'auto', padding: '8px 14px' }} onClick={() => navigate('/policies/cancellation')}>
                  Cancellation Policy
                </button>
                <button type="button" className="security-submit-btn" style={{ width: 'auto', padding: '8px 14px' }} onClick={() => navigate('/policies/return-refund')}>
                  Refund Policy
                </button>
              </div>
            </section>

            {/* Logout */}
            <button className="logout-card" onClick={handleLogout}>
              <span className="logout-icon">
                <FaSignOutAlt />
              </span>

              <span className="logout-text">
                <strong>Logout</strong>
                <span>Sign out from your account</span>
              </span>

              <FaChevronRight className="logout-arrow" />
            </button>
          </>
        )}
      </main>
    </div>
  );
}

export default Profile;
