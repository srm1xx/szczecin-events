import { FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";

import { useAuth } from "../lib/auth";

export default function LoginPage() {
  const { t } = useTranslation();
  const { login, user } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [email, setEmail] = useState("demo@szczecin.events");
  const [password, setPassword] = useState("demo1234");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to={params.get("next") || "/account"} replace />;

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email.trim(), password);
      navigate(params.get("next") || "/account");
    } catch (err) {
      setError(err instanceof Error ? err.message : t("auth.error"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="wrap narrow">
      <div className="page-head">
        <h1>{t("auth.loginTitle")}</h1>
        <p>{t("auth.loginSub")}</p>
      </div>
      <form className="auth-form" onSubmit={onSubmit}>
        <label>
          <span>{t("auth.email")}</span>
          <input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        </label>
        <label>
          <span>{t("auth.password")}</span>
          <input
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={8}
          />
        </label>
        {error && (
          <p className="form-error" role="alert">
            {error}
          </p>
        )}
        <button className="btn primary" type="submit" disabled={busy}>
          {busy ? t("auth.working") : t("auth.login")}
        </button>
      </form>
      <p className="auth-switch">
        {t("auth.noAccount")} <Link to="/register">{t("auth.register")}</Link>
      </p>
      <p className="muted small">{t("auth.demoHint")}</p>
    </div>
  );
}
