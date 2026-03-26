import React, { createContext, useContext, useState, useEffect, ReactNode } from "react";
import { User, UserRole } from "@/types";
import {
  loginUser,
  registerDealerApi,
  registerCompanyApi,
} from "@/services/api";

export type AuthUser = User & {
  token: string;
  dealerId?: string;
  companyId?: string;
  gstNumber?: string;
  company_name?: string;
};

interface AuthContextType {
  user: AuthUser | null;
  setUser: (u: AuthUser | null) => void;
  login: (email: string, password: string) => Promise<boolean>;
  logout: () => void;
  registerDealer: (u: Partial<User>) => Promise<boolean>;
  registerCompany: (u: Partial<User>) => Promise<boolean>;
  isAuthenticated: boolean;
  isLoading: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider = ({ children }: { children: ReactNode }) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  // =========================
  // LOAD USER FROM LOCAL STORAGE
  // =========================
  useEffect(() => {
    const stored = localStorage.getItem("user");
    if (stored) {
      try {
        const parsedUser = JSON.parse(stored);
        setUser(parsedUser);
      } catch (error) {
        console.error("Error parsing stored user:", error);
        localStorage.removeItem("user");
      }
    }
    setIsLoading(false);
  }, []);

  // =========================
  // LOGIN
  // =========================
  const login = async (email: string, password: string): Promise<boolean> => {
    setIsLoading(true);
    try {
      const data = await loginUser(email, password);

      const loggedInUser: AuthUser = {
        id: String(data.employee_id ?? data.dealer_id ?? data.company_id ?? ""),
        name: data.name || "",
        email,
        role: (data.role || "dealer") as UserRole,
        token: data.token,
        companyId: data.company_id ? String(data.company_id) : undefined,
        dealerId: data.dealer_id ? String(data.dealer_id) : undefined,
        gstNumber: data.gst_no || undefined,
        company_name: data.company_name || undefined,
      };

      localStorage.setItem("user", JSON.stringify(loggedInUser));
      setUser(loggedInUser);

      return true;
    } catch (err) {
      console.error("Login failed:", err);
      return false;
    } finally {
      setIsLoading(false);
    }
  };

  // =========================
  // LOGOUT
  // =========================
  const logout = () => {
    localStorage.removeItem("user");
    setUser(null);
  };

  // =========================
  // REGISTER DEALER
  // =========================
  const registerDealer = async (newUser: Partial<User>): Promise<boolean> => {
    setIsLoading(true);
    try {
      await registerDealerApi(newUser);
      return true;
    } catch (err) {
      console.error("Dealer registration failed:", err);
      return false;
    } finally {
      setIsLoading(false);
    }
  };

  // =========================
  // REGISTER COMPANY
  // =========================
  const registerCompany = async (newUser: Partial<User>): Promise<boolean> => {
    setIsLoading(true);
    try {
      await registerCompanyApi(newUser);
      return true;
    } catch (err) {
      console.error("Company registration failed:", err);
      return false;
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        setUser,
        login,
        logout,
        registerDealer,
        registerCompany,
        isAuthenticated: !!user,
        isLoading,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = (): AuthContextType => {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
};