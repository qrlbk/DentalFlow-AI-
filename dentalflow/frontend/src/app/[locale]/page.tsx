import { getTranslations } from "next-intl/server";
import { Link } from "@/i18n/navigation";
import { Button } from "@/components/ui/button";
import { LanguageSwitcher } from "@/components/LanguageSwitcher";

export default async function HomePage() {
  const t = await getTranslations("home");
  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center gap-6 p-8">
      <div className="absolute top-4 right-4">
        <LanguageSwitcher />
      </div>
      <h1 className="text-3xl font-bold">{t("title")}</h1>
      <p className="text-muted-foreground text-center max-w-md">{t("subtitle")}</p>
      <div className="flex gap-4">
        <Link href="/login">
          <Button>{t("login")}</Button>
        </Link>
        <Link href="/register">
          <Button variant="outline">{t("register")}</Button>
        </Link>
      </div>
    </div>
  );
}
