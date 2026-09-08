import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import BrandLogo from "../components/BrandLogo";
import Icon from "../components/Icon";
import { api, getToken } from "../api/client";
import { setAuthUser } from "../hooks/useAuthUser";

export default function AcceptInvite() {
  const { token } = useParams();
  const navigate = useNavigate();
  const loggedIn = Boolean(getToken());

  const [preview, setPreview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [accepting, setAccepting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError("");
      try {
        const data = await api(`/invites/${token}`);
        if (active) setPreview(data);
      } catch (err) {
        if (active) setError(err.message);
      } finally {
        if (active) setLoading(false);
      }
    }
    if (token) load();
    return () => {
      active = false;
    };
  }, [token]);

  async function handleAccept() {
    if (!token) return;
    setAccepting(true);
    setError("");
    try {
      const result = await api(`/invites/${token}/accept`, { method: "POST" });
      setSuccess(result.message);
      const me = await api("/auth/me");
      setAuthUser(me);
      setTimeout(() => navigate("/team"), 1500);
    } catch (err) {
      setError(err.message);
    } finally {
      setAccepting(false);
    }
  }

  const loginUrl = `/login?redirect=${encodeURIComponent(`/invites/${token}`)}`;
  const signupUrl = `/signup?redirect=${encodeURIComponent(`/invites/${token}`)}&email=${encodeURIComponent(preview?.email || "")}`;

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-surface px-sm py-lg">
      <BrandLogo className="mb-md h-16 w-auto" />
      <div className="w-full max-w-lg rounded border border-outline-variant/30 bg-surface-container-low p-md">
        <h1 className="font-headline-md text-headline-md text-primary">Invitation à rejoindre un espace</h1>

        {loading ? (
          <p className="mt-md text-on-surface-variant">Chargement de l'invitation...</p>
        ) : error && !preview ? (
          <p className="mt-md flex items-center gap-xs text-critical">
            <Icon name="error" size={18} />
            {error}
          </p>
        ) : preview ? (
          <>
            <p className="mt-md text-on-surface">
              Vous êtes invité à rejoindre <strong>{preview.workspace_name}</strong> en tant que{" "}
              <strong>{preview.role_label}</strong>.
            </p>
            <p className="mt-xs font-data-mono text-[13px] text-on-surface-variant">
              E-mail attendu : {preview.email}
            </p>
            <p className="mt-xs text-[13px] text-on-surface-variant">
              Valable jusqu'au {new Date(preview.expires_at).toLocaleString("fr-FR")}
            </p>

            {success ? (
              <p className="mt-md flex items-center gap-xs text-success">
                <Icon name="check_circle" size={18} />
                {success}
              </p>
            ) : loggedIn ? (
              <button
                type="button"
                onClick={handleAccept}
                disabled={accepting}
                className="mt-md flex w-full items-center justify-center gap-xs rounded bg-primary px-md py-base font-label-caps text-label-caps uppercase text-on-primary disabled:opacity-50"
              >
                {accepting ? "Acceptation..." : "Accepter l'invitation"}
              </button>
            ) : (
              <div className="mt-md space-y-sm">
                <p className="text-[14px] text-on-surface-variant">
                  Connectez-vous ou créez un compte avec l'e-mail invité pour accepter.
                </p>
                <Link
                  to={loginUrl}
                  className="flex w-full items-center justify-center rounded bg-primary px-md py-base font-label-caps text-label-caps uppercase text-on-primary"
                >
                  Se connecter
                </Link>
                <Link
                  to={signupUrl}
                  className="flex w-full items-center justify-center rounded border border-primary px-md py-base font-label-caps text-label-caps uppercase text-primary"
                >
                  Créer un compte
                </Link>
              </div>
            )}

            {error && preview ? (
              <p className="mt-sm flex items-center gap-xs text-critical">
                <Icon name="error" size={16} />
                {error}
              </p>
            ) : null}
          </>
        ) : null}
      </div>
    </div>
  );
}
