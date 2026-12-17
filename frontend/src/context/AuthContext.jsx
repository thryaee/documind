import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { authApi } from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem("documind_token");
    if (!token) {
      setLoading(false);
      return;
    }
    authApi
      .me()
      .then((me) => setUser(me))
      .catch(() => {
        localStorage.removeItem("documind_token");
        localStorage.removeItem("documind_user");
      })
      .finally(() => setLoading(false));
  }, []);

  const applyAuth = useCallback((data) => {
    localStorage.setItem("documind_token", data.access_token);
    localStorage.setItem("documind_user", JSON.stringify(data.user));
    setUser(data.user);
    return data.user;
  }, []);

  const login = useCallback(
    async (email, password) => applyAuth(await authApi.login({ email, password })),
    [applyAuth]
  );

  const register = useCallback(
    async (payload) => applyAuth(await authApi.register(payload)),
    [applyAuth]
  );

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } catch {
      /* token discard is client-side for stateless JWTs */
    }
    localStorage.removeItem("documind_token");
    localStorage.removeItem("documind_user");
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}
