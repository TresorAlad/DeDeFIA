/** Permissions workspace exposées par /auth/me */

export const PERMS = {
  viewReports: "view_reports",
  launchAudit: "launch_audit",
  managePlatforms: "manage_platforms",
  manageCi: "manage_ci",
  manageMonitoring: "manage_monitoring",
  manageMembers: "manage_members",
  manageWorkspace: "manage_workspace",
};

export function hasPermission(user, permission) {
  if (!user?.permissions?.length) return false;
  return user.permissions.includes(permission);
}

export function canManageTeam(user) {
  return hasPermission(user, PERMS.manageMembers);
}

export function canLaunchAudit(user) {
  return hasPermission(user, PERMS.launchAudit);
}

export function canManagePlatforms(user) {
  return hasPermission(user, PERMS.managePlatforms);
}

export function canManageCi(user) {
  return hasPermission(user, PERMS.manageCi);
}

export function canManageMonitoring(user) {
  return hasPermission(user, PERMS.manageMonitoring);
}
