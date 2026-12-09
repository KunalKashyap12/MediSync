import { useState, type FormEvent } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Eye, EyeOff } from "lucide-react";

import {
  Button,
  Field,
  MediSyncLogo,
  StatusBadge,
  Surface,
} from "../components/ui";
import { LoginScene } from "../illustrations";
import { api } from "../lib/api";
import { COPY } from "../lib/copy";
import type { DemoAccountOut, UserOut, UserRole } from "../types/domain";

interface LoginViewProps {
  onSuccess: (user: UserOut, startDemo?: boolean) => void;
}

function formatRoleLabel(role: UserRole): string {
  switch (role) {
    case "NETWORK_ADMIN":
      return "Network admin";
    case "FACILITY_MANAGER":
      return "Facility manager";
    case "PHARMACIST":
      return "Pharmacist";
    default:
      return "Coordinator";
  }
}

export function LoginView({ onSuccess }: LoginViewProps) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);

  const demoQuery = useQuery({
    queryKey: ["demo-accounts"],
    queryFn: api.getDemoAccounts,
    retry: false,
  });

  const loginMutation = useMutation({
    mutationFn: (credentials: { email: string; password: string }) =>
      api.login(credentials),
    onSuccess: (user) => onSuccess(user),
  });

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    loginMutation.mutate({ email, password });
  };

  const fillDemo = (acc: DemoAccountOut) => {
    setEmail(acc.email);
    setPassword(acc.password);
  };

  return (
    <div className="grid min-h-screen grid-cols-1 bg-canvas lg:grid-cols-2">
      {/* Left: deep-green brand panel */}
      <aside className="bg-banner-forest flex flex-col justify-between gap-8 p-6 text-on-forest lg:px-8 lg:py-7">
        <div className="flex items-center gap-3">
          <MediSyncLogo inverse />
          <span className="font-display text-section text-on-forest">
            {COPY.brand.name}
          </span>
        </div>

        <div className="max-w-lg space-y-6 lg:pl-24">
          <LoginScene />
          <h1 className="font-display text-page-title text-on-forest sm:text-hero">
            {COPY.brand.tagline}
          </h1>
          <p className="text-body text-on-forest/85">
            Spot medicine shortages early, rebalance stock across facilities, and keep every transfer under human approval.
          </p>
        </div>

        <p className="text-minimum text-on-forest/80">
          Demo environment. Simulated data. Not for clinical use.
        </p>
      </aside>

      {/* Right: sign-in form */}
      <main className="flex items-center justify-center p-6 sm:p-10">
        <Surface padding="lg" className="w-full max-w-md space-y-6">
          <div className="flex items-center justify-between gap-3">
            <h2 className="font-display text-page-title text-ink">Sign in</h2>
            <StatusBadge status="SIMULATED" label="Simulated data" />
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <Field label="Email" htmlFor="login-email">
              <input
                id="login-email"
                type="email"
                required
                autoComplete="username"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="name@medisync.demo"
                className="w-full rounded-control border border-line bg-surface px-3 py-2 text-secondary text-ink focus:border-forest focus:outline-none focus:ring-2 focus:ring-forest"
              />
            </Field>

            <Field label="Password" htmlFor="login-password">
              <div className="relative">
                <input
                  id="login-password"
                  type={showPassword ? "text" : "password"}
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter password"
                  className="w-full rounded-control border border-line bg-surface px-3 py-2 pr-11 text-secondary text-ink focus:border-forest focus:outline-none focus:ring-2 focus:ring-forest"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute right-2.5 top-2.5 rounded-control p-1 text-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest"
                >
                  {showPassword ? (
                    <EyeOff className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                  ) : (
                    <Eye className="h-4 w-4" strokeWidth={1.5} aria-hidden="true" />
                  )}
                </button>
              </div>
            </Field>

            {loginMutation.error && (
              <Surface padding="sm" variant="critical" className="border-line">
                <div role="alert" className="text-minimum font-medium">
                  {loginMutation.error.message}
                </div>
              </Surface>
            )}

            <Button
              type="submit"
              variant="primary"
              size="md"
              arrow
              disabled={loginMutation.isPending}
              className="w-full"
            >
              {loginMutation.isPending ? "Signing in..." : "Sign in"}
            </Button>
          </form>

          <div className="space-y-2 border-t border-line pt-4">
            <div className="text-minimum font-medium text-muted">
              Demo accounts (synthetic only; click to fill or enter directly)
            </div>
            {demoQuery.isLoading ? (
              <p className="text-minimum text-muted">Loading demo accounts...</p>
            ) : (demoQuery.data?.length ?? 0) === 0 ? (
              <p className="text-minimum text-muted">Demo quick-fill disabled.</p>
            ) : (
              <div className="divide-y divide-line overflow-hidden rounded-control border border-line">
                {demoQuery.data?.map((acc) => (
                  <div
                    key={acc.email}
                    className="flex min-h-[3.5rem] flex-wrap items-center justify-between gap-2 bg-surface px-3.5 py-2.5"
                  >
                    <button
                      type="button"
                      onClick={() => fillDemo(acc)}
                      className="flex min-h-[2.5rem] min-w-0 flex-1 flex-wrap items-center justify-between gap-2 rounded-control text-left text-minimum focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest"
                    >
                      <span className="font-medium text-ink">{acc.name}</span>
                      <span className="text-muted">
                        {formatRoleLabel(acc.role)}
                        {acc.facility_id ? `, ${acc.facility_id}` : ""}
                      </span>
                    </button>
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      disabled={loginMutation.isPending}
                      onClick={() =>
                        loginMutation.mutate({
                          email: acc.email,
                          password: acc.password,
                        })
                      }
                    >
                      Enter {formatRoleLabel(acc.role)}
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </Surface>
      </main>
    </div>
  );
}
