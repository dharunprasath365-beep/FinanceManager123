"use client";

import { createContext, useCallback, useContext, useMemo, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError, authApi, type AdminUser, type LoginPayload } from "@/services/api";

type AuthContextValue = {
  admin: AdminUser | undefined;
  isLoading: boolean;
  isAuthenticated: boolean;
  loginError: string | null;
  isLoggingIn: boolean;
  login: (payload: LoginPayload) => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const queryClient = useQueryClient();

  const query = useQuery({
    queryKey: ["auth", "me"],
    queryFn: authApi.me,
    retry: false,
    staleTime: 5 * 60 * 1000,
  });

  const loginMutation = useMutation({
    mutationFn: authApi.login,
    onSuccess: (result) => {
      queryClient.setQueryData(["auth", "me"], result.admin);
      router.replace("/dashboard");
    },
  });

  const logoutMutation = useMutation({
    mutationFn: authApi.logout,
    onSettled: () => {
      queryClient.clear();
      router.replace("/login");
    },
  });

  const login = useCallback(
    async (payload: LoginPayload) => {
      await loginMutation.mutateAsync(payload);
    },
    [loginMutation],
  );

  const logout = useCallback(async () => {
    await logoutMutation.mutateAsync().catch(() => undefined);
  }, [logoutMutation]);

  const value = useMemo<AuthContextValue>(
    () => ({
      admin: query.data,
      isLoading: query.isPending,
      isAuthenticated: query.isSuccess && Boolean(query.data),
      loginError:
        loginMutation.error instanceof ApiError ? loginMutation.error.message : null,
      isLoggingIn: loginMutation.isPending,
      login,
      logout,
    }),
    [
      query.data,
      query.isPending,
      query.isSuccess,
      loginMutation.error,
      loginMutation.isPending,
      login,
      logout,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}
