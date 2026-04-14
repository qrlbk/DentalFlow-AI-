"use client";

import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useTranslations } from "next-intl";
import { Link, useRouter } from "@/i18n/navigation";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { FieldError } from "@/components/ui/field-error";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { authApi } from "@/lib/api";
import { useAuthStore } from "@/stores/authStore";
import { LanguageSwitcher } from "@/components/LanguageSwitcher";
import { ThemeToggle } from "@/components/ThemeToggle";

export default function RegisterPage() {
  const t = useTranslations("auth");
  const router = useRouter();
  const setTokens = useAuthStore((s) => s.setTokens);
  const queryClient = useQueryClient();
  const [clinicName, setClinicName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await authApi.register({
        clinic_name: clinicName,
        admin_email: email,
        admin_password: password,
        admin_full_name: fullName,
      });
      setTokens(res.access_token, res.refresh_token);
      await queryClient.invalidateQueries({ queryKey: ["me"] });
      router.push("/dashboard");
    } catch (err) {
      setError(err instanceof Error ? err.message : t("registerError"));
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <div className="absolute top-4 right-4 flex flex-wrap items-center justify-end gap-2">
        <ThemeToggle />
        <LanguageSwitcher />
      </div>
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle>{t("registerTitle")}</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="register-clinic">{t("clinicName")}</Label>
              <Input
                id="register-clinic"
                type="text"
                value={clinicName}
                onChange={(e) => setClinicName(e.target.value)}
                required
                autoComplete="organization"
                error={!!error}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="register-fullname">{t("fullName")}</Label>
              <Input
                id="register-fullname"
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
                autoComplete="name"
                error={!!error}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="register-email">{t("email")}</Label>
              <Input
                id="register-email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                autoComplete="email"
                error={!!error}
              />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="register-password">{t("password")}</Label>
              <Input
                id="register-password"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                autoComplete="new-password"
                error={!!error}
              />
            </div>
            <FieldError>{error}</FieldError>
            <Button type="submit" className="w-full" disabled={loading}>
              {loading ? t("registerSubmitting") : t("registerSubmit")}
            </Button>
          </form>
          <p className="mt-4 text-center text-sm text-muted-foreground">
            {t("hasAccount")}{" "}
            <Link href="/login" className="text-primary underline">
              {t("loginLink")}
            </Link>
          </p>
        </CardContent>
      </Card>
    </>
  );
}
