import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

const ACCESS_COOKIE = "dentalflow_access_token";
const ROLE_COOKIE = "dentalflow_role";

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  // Protect dashboard routes (including layout children)
  if (pathname.startsWith("/dashboard") || pathname.startsWith("/inbox") ||
      pathname.startsWith("/clients") || pathname.startsWith("/appointments") ||
      pathname.startsWith("/chat") || pathname.startsWith("/settings")) {
    const token = request.cookies.get(ACCESS_COOKIE)?.value;
    if (!token) {
      const loginUrl = new URL("/login", request.url);
      loginUrl.searchParams.set("callbackUrl", pathname);
      return NextResponse.redirect(loginUrl);
    }
    return NextResponse.next();
  }

  // Admin: require superadmin role
  if (pathname.startsWith("/admin")) {
    const token = request.cookies.get(ACCESS_COOKIE)?.value;
    const role = request.cookies.get(ROLE_COOKIE)?.value;
    if (!token) {
      const loginUrl = new URL("/login", request.url);
      loginUrl.searchParams.set("callbackUrl", pathname);
      return NextResponse.redirect(loginUrl);
    }
    if (role !== "superadmin") {
      return NextResponse.redirect(new URL("/dashboard", request.url));
    }
    return NextResponse.next();
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/inbox/:path*",
    "/clients/:path*",
    "/appointments/:path*",
    "/chat/:path*",
    "/settings/:path*",
    "/admin",
    "/admin/:path*",
  ],
};
