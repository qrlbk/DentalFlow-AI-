import createMiddleware from "next-intl/middleware";
import { NextResponse, NextRequest } from "next/server";
import { routing } from "./i18n/routing";

const intlMiddleware = createMiddleware(routing);

const ACCESS_COOKIE = "dentalflow_access_token";
const ROLE_COOKIE = "dentalflow_role";

function cloneRequestWithPath(request: NextRequest, pathname: string): NextRequest {
  const url = request.nextUrl.clone();
  url.pathname = pathname;
  return new NextRequest(url, {
    headers: request.headers,
    method: request.method,
  });
}

function stripLocalePrefix(pathname: string): { base: string; localePrefix: string } {
  const prefixes = [...routing.locales]
    .map((loc) => ({ loc, prefix: `/${loc}` }))
    .sort((a, b) => b.prefix.length - a.prefix.length);

  for (const { prefix } of prefixes) {
    if (pathname === prefix || pathname.startsWith(`${prefix}/`)) {
      const base = pathname === prefix ? "/" : pathname.slice(prefix.length) || "/";
      return { base, localePrefix: prefix };
    }
  }
  return { base: pathname, localePrefix: "" };
}

function applyAuth(request: NextRequest, pathname: string): NextResponse | null {
  const { base, localePrefix } = stripLocalePrefix(pathname);
  const loginPath = `${localePrefix}/login`;

  const protectedPrefixes = [
    "/dashboard",
    "/inbox",
    "/clients",
    "/appointments",
    "/chat",
    "/settings",
  ] as const;
  const isProtected = protectedPrefixes.some((p) => base === p || base.startsWith(p + "/"));

  if (isProtected) {
    const token = request.cookies.get(ACCESS_COOKIE)?.value;
    if (!token) {
      const loginUrl = new URL(loginPath, request.url);
      loginUrl.searchParams.set("callbackUrl", pathname);
      return NextResponse.redirect(loginUrl);
    }
    return null;
  }

  if (base === "/admin" || base.startsWith("/admin/")) {
    const token = request.cookies.get(ACCESS_COOKIE)?.value;
    const role = request.cookies.get(ROLE_COOKIE)?.value;
    if (!token) {
      const loginUrl = new URL(loginPath, request.url);
      loginUrl.searchParams.set("callbackUrl", pathname);
      return NextResponse.redirect(loginUrl);
    }
    if (role !== "superadmin") {
      return NextResponse.redirect(new URL(`${localePrefix}/dashboard`, request.url));
    }
    return null;
  }

  return null;
}

export default function middleware(request: NextRequest) {
  const path = request.nextUrl.pathname;
  let req = request;

  const localeSegment = routing.locales.join("|");
  const prefixedWidget = new RegExp(`^\\/(${localeSegment})\\/widget\\/`, "i");
  if (path.startsWith("/widget/") && !prefixedWidget.test(path)) {
    req = cloneRequestWithPath(request, `/${routing.defaultLocale}${path}`);
  }

  const authResponse = applyAuth(req, req.nextUrl.pathname);
  if (authResponse) {
    return authResponse;
  }

  return intlMiddleware(req);
}

export const config = {
  matcher: ["/((?!api|_next|_vercel|.*\\..*).*)"],
};
