/**
 * Mirrors backend ROLE_PERMISSIONS / has_permission in
 * `dentalflow/backend/app/core/permissions.py`.
 * If that file changes, update this module to match.
 */

const ROLE_PERMISSIONS: Record<string, ReadonlySet<string>> = {
  owner: new Set(["*"]),
  admin: new Set(["*"]),
  senior_admin: new Set([
    "read:*",
    "write:appointments",
    "write:clients",
    "read:analytics",
    "write:conversations",
  ]),
  doctor: new Set([
    "read:own_schedule",
    "write:own_appointments",
    "read:own_clients",
    "read:appointments",
  ]),
  superadmin: new Set(["*"]),
};

export function hasPermission(role: string | null | undefined, required: string): boolean {
  if (!role) return false;
  const perms = ROLE_PERMISSIONS[role] ?? new Set<string>();
  if (perms.has("*")) return true;
  if (perms.has(required)) return true;
  if (required.startsWith("read:") && perms.has("read:*")) return true;
  if (required.startsWith("write:") && perms.has("write:*")) return true;
  return false;
}

/** List users (GET /users) requires read:* */
export function canReadTeam(role: string | null | undefined): boolean {
  return hasPermission(role, "read:*");
}

/** Create/update users requires write:clinics */
export function canMutateTeam(role: string | null | undefined): boolean {
  return hasPermission(role, "write:clinics");
}

/** Tenant clinic/scenario/etc. mutations use write:clinics on most POST/PATCH routes */
export function canWriteClinicSettings(role: string | null | undefined): boolean {
  return hasPermission(role, "write:clinics");
}

/** Settings area: at least read:* (e.g. senior_admin) or full write:clinics */
export function canAccessSettings(role: string | null | undefined): boolean {
  return hasPermission(role, "read:*") || hasPermission(role, "write:clinics");
}

/** Inbox / operator replies — backend uses write:conversations for replies in some flows */
export function canAccessInbox(role: string | null | undefined): boolean {
  return hasPermission(role, "write:conversations");
}

/** Clients list */
export function canAccessClients(role: string | null | undefined): boolean {
  return (
    hasPermission(role, "read:*") ||
    hasPermission(role, "write:clients") ||
    hasPermission(role, "read:own_clients")
  );
}

/** Appointments (list / calendar) */
export function canAccessAppointments(role: string | null | undefined): boolean {
  return (
    hasPermission(role, "read:*") ||
    hasPermission(role, "read:appointments") ||
    hasPermission(role, "write:appointments") ||
    hasPermission(role, "write:own_appointments") ||
    hasPermission(role, "read:own_schedule")
  );
}
