import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { apiError } from "../services/api";
import { useAuth } from "../context/AuthContext.jsx";

export default function RegisterPage() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState("create");
  const [form, setForm] = useState({
    email: "",
    password: "",
    full_name: "",
    organization_name: "",
    invite_code: "",
  });
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const update = (key) => (event) => setForm({ ...form, [key]: event.target.value });

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await register(form);
      navigate("/dashboard");
    } catch (err) {
      setError(apiError(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-100 px-4">
      <form onSubmit={submit} className="card w-full max-w-md space-y-4 p-6">
        <h1 className="text-lg font-semibold">Create your DocuMind account</h1>
        {error && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </div>
        )}
        <div className="flex rounded-lg border border-slate-300 p-1 text-sm">
          <button
            type="button"
            onClick={() => setMode("create")}
            className={`flex-1 rounded-md px-3 py-1.5 ${mode === "create" ? "bg-indigo-600 text-white" : "text-slate-600"}`}
          >
            New organization
          </button>
          <button
            type="button"
            onClick={() => setMode("join")}
            className={`flex-1 rounded-md px-3 py-1.5 ${mode === "join" ? "bg-indigo-600 text-white" : "text-slate-600"}`}
          >
            Join with invite code
          </button>
        </div>
        <div>
          <label className="label">Full name</label>
          <input className="input" value={form.full_name} onChange={update("full_name")} required />
        </div>
        <div>
          <label className="label">Email</label>
          <input className="input" type="email" value={form.email} onChange={update("email")} required />
        </div>
        <div>
          <label className="label">Password (min 8 characters)</label>
          <input className="input" type="password" minLength={8} value={form.password} onChange={update("password")} required />
        </div>
        {mode === "create" ? (
          <div>
            <label className="label">Organization name</label>
            <input className="input" value={form.organization_name} onChange={update("organization_name")} required />
            <p className="mt-1 text-xs text-slate-500">
              You become the ADMIN of this organization.
            </p>
          </div>
        ) : (
          <div>
            <label className="label">Invite code</label>
            <input className="input" value={form.invite_code} onChange={update("invite_code")} required />
            <p className="mt-1 text-xs text-slate-500">
              You join as an EMPLOYEE; an admin can promote you later.
            </p>
          </div>
        )}
        <button type="submit" className="btn-primary w-full" disabled={busy}>
          {busy ? "Creating account…" : "Create account"}
        </button>
        <p className="text-center text-sm text-slate-500">
          Already registered?{" "}
          <Link to="/login" className="font-medium text-indigo-600 hover:underline">
            Sign in
          </Link>
        </p>
      </form>
    </div>
  );
}
