import { describe, expect, it } from "vitest";
import {
  canAccessAppointments,
  canAccessClients,
  canAccessInbox,
  canAccessSettings,
  canMutateTeam,
  canReadTeam,
  canWriteClinicSettings,
  hasPermission,
} from "./permissions";

describe("hasPermission", () => {
  it("grants owner and admin wildcard", () => {
    expect(hasPermission("owner", "write:clinics")).toBe(true);
    expect(hasPermission("admin", "read:analytics")).toBe(true);
    expect(hasPermission("owner", "read:*")).toBe(true);
  });

  it("grants senior_admin read:* and listed writes", () => {
    expect(hasPermission("senior_admin", "read:*")).toBe(true);
    expect(hasPermission("senior_admin", "read:analytics")).toBe(true);
    expect(hasPermission("senior_admin", "write:appointments")).toBe(true);
    expect(hasPermission("senior_admin", "write:clinics")).toBe(false);
  });

  it("restricts doctor to own-scope reads and writes", () => {
    expect(hasPermission("doctor", "read:appointments")).toBe(true);
    expect(hasPermission("doctor", "read:*")).toBe(false);
    expect(hasPermission("doctor", "write:clinics")).toBe(false);
  });

  it("handles unknown role", () => {
    expect(hasPermission("guest", "read:*")).toBe(false);
    expect(hasPermission(null, "read:*")).toBe(false);
  });
});

describe("team and clinic settings helpers", () => {
  it("canReadTeam matches read:*", () => {
    expect(canReadTeam("owner")).toBe(true);
    expect(canReadTeam("senior_admin")).toBe(true);
    expect(canReadTeam("doctor")).toBe(false);
  });

  it("canMutateTeam matches write:clinics", () => {
    expect(canMutateTeam("owner")).toBe(true);
    expect(canMutateTeam("senior_admin")).toBe(false);
    expect(canMutateTeam("doctor")).toBe(false);
  });

  it("canWriteClinicSettings matches write:clinics", () => {
    expect(canWriteClinicSettings("admin")).toBe(true);
    expect(canWriteClinicSettings("senior_admin")).toBe(false);
  });
});

describe("nav helpers", () => {
  it("doctor can appointments and clients but not inbox or full settings", () => {
    expect(canAccessAppointments("doctor")).toBe(true);
    expect(canAccessClients("doctor")).toBe(true);
    expect(canAccessInbox("doctor")).toBe(false);
    expect(canAccessSettings("doctor")).toBe(false);
  });

  it("senior_admin can inbox and settings read but not write clinics", () => {
    expect(canAccessInbox("senior_admin")).toBe(true);
    expect(canAccessSettings("senior_admin")).toBe(true);
    expect(canWriteClinicSettings("senior_admin")).toBe(false);
  });
});
