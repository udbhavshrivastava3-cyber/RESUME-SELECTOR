import React, { createContext, useContext, useState, useEffect } from 'react';
import { authApi, setToken } from '../services/api';

const AuthContext = createContext();

export const AuthProvider = ({ children }) => {
  // Start unauthenticated; /auth/me hydrates the session when a token exists.
  const [user, setUser] = useState(null);
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [isBootstrapping, setIsBootstrapping] = useState(true);

  // Persist only lightweight session state (the token itself is in localStorage
  // via services/api.js and an HttpOnly cookie is set by the backend).
  useEffect(() => {
    localStorage.setItem('resumeiq_auth', JSON.stringify(isAuthenticated));
  }, [isAuthenticated]);

  // Hydrate from the backend on mount when a token exists.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const fresh = await authApi.me();
        if (!cancelled && fresh) {
          setUser(fresh);
          setIsAuthenticated(true);
        }
      } catch (err) {
        if (err?.status === 401) {
          // Expired/invalid token — clear it so the user sees Login.
          if (!cancelled) {
            setUser(null);
            setIsAuthenticated(false);
            setToken(null);
          }
        }
        // Network errors: without a token there is no session to keep.
      } finally {
        if (!cancelled) setIsBootstrapping(false);
      }
    })();
    return () => { cancelled = true; };
  }, []);

  const login = async (email, password, remember = true) => {
    try {
      const apiUser = await authApi.login(email, password, remember);
      setUser(apiUser);
      setIsAuthenticated(true);
      return { success: true, user: apiUser };
    } catch (err) {
      return { success: false, message: err?.message || 'Invalid email or password.' };
    }
  };

  const signup = async (name, email, company, password) => {
    try {
      const apiUser = await authApi.register(name, email, company, password);
      setUser(apiUser);
      setIsAuthenticated(true);
      return { success: true, user: apiUser };
    } catch (err) {
      return { success: false, message: err?.message || 'Could not create the account.' };
    }
  };

  const logout = async () => {
    await authApi.logout().catch(() => {});
    setUser(null);
    setIsAuthenticated(false);
    localStorage.removeItem('resumeiq_auth');
  };

  const updateProfile = async (updatedFields) => {
    try {
      const apiUser = await authApi.updateProfile(updatedFields);
      setUser((prev) => ({ ...prev, ...apiUser }));
      return { success: true };
    } catch (err) {
      return { success: false, message: err?.message || 'Could not update the profile.' };
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated,
        isBootstrapping,
        login,
        signup,
        logout,
        updateProfile
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used within an AuthProvider');
  return context;
};
