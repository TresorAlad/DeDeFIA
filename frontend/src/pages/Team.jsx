import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import AppShell from "../components/AppShell";
import ConfirmDialog from "../components/ConfirmDialog";
import Icon from "../components/Icon";
import PageHeader from "../components/PageHeader";
import { CardSkeleton } from "../components/Skeleton";
import { api } from "../api/client";
import { canManageTeam, hasPermission, PERMS } from "../hooks/usePermissions";
import { setAuthUser, useAuthUser } from "../hooks/useAuthUser";

const ROLE_OPTIONS = [
  { value: "admin", label: "Administrateur", desc: "Gère plateformes, CI, surveillance et membres" },
  { value: "auditor", label: "Auditeur", desc: "Lance des audits et consulte les rapports" },
  { value: "reader", label: "Lecteur", desc: "Consulte les rapports uniquement" },
];

const PERM_LABELS = {
  view_reports: "Consulter les rapports",
  launch_audit: "Lancer un audit",
  manage_platforms: "Gérer les plateformes",
  manage_ci: "Gérer l'intégration CI",
  manage_monitoring: "Gérer la surveillance",
  manage_members: "Gérer les membres",
  manage_workspace: "Gérer l'espace de travail",
};

function roleOptionsForActor(actorRole) {
  if (actorRole === "owner") {
    return [{ value: "owner", label: "Propriétaire", desc: "Accès complet" }, ...ROLE_OPTIONS];
  }
  if (actorRole === "admin") {
    return ROLE_OPTIONS;
  }
  return [];
}

function Feedback({ error, message }) {
  if (!error && !message) return null;
  return (
    <p
      className={`col-span-12 flex items-center gap-base rounded border px-sm py-base font-data-mono text-[12px] ${
        error
          ? "border-critical/30 bg-critical/10 text-critical"
          : "border-success/30 bg-success/10 text-success"
      }`}
    >
      <Icon name={error ? "error" : "check_circle"} size={16} />
      {error || message}
    </p>
  );
}

export default function Team() {
  const { user } = useAuthUser();
  const [workspace, setWorkspace] = useState(null);
  const [members, setMembers] = useState([]);
  const [invites, setInvites] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const [workspaceName, setWorkspaceName] = useState("");
  const [savingName, setSavingName] = useState(false);

  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("reader");
  const [inviting, setInviting] = useState(false);

  const [memberToRemove, setMemberToRemove] = useState(null);
  const [removing, setRemoving] = useState(false);
  const [roleBusyId, setRoleBusyId] = useState(null);

  const canManage = canManageTeam(user);
  const canRename = hasPermission(user, PERMS.manageWorkspace);
  const assignableRoles = roleOptionsForActor(user?.workspace_role);

  const loadData = useCallback(async () => {
    setError("");
    try {
      const ws = await api("/workspaces/current");
      setWorkspace(ws);
      setWorkspaceName(ws.name || "");
      if (canManageTeam({ permissions: ws.permissions })) {
        const [memberList, inviteList] = await Promise.all([
          api(`/workspaces/${ws.id}/members`),
          api(`/workspaces/${ws.id}/invites`),
        ]);
        setMembers(memberList);
        setInvites(inviteList);
      } else {
        setMembers([]);
        setInvites([]);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  async function handleRename(event) {
    event.preventDefault();
    if (!workspace || !canRename) return;
    setSavingName(true);
    setError("");
    setMessage("");
    try {
      const updated = await api(`/workspaces/${workspace.id}`, {
        method: "PATCH",
        body: JSON.stringify({ name: workspaceName.trim() }),
      });
      setWorkspace(updated);
      setAuthUser({ ...user, workspace_name: updated.name, organization_name: updated.name });
      setMessage("Nom de l'espace de travail mis à jour.");
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingName(false);
    }
  }

  async function handleInvite(event) {
    event.preventDefault();
    if (!workspace || !canManage) return;
    setInviting(true);
    setError("");
    setMessage("");
    try {
      const invite = await api(`/workspaces/${workspace.id}/invites`, {
        method: "POST",
        body: JSON.stringify({ email: inviteEmail.trim(), role: inviteRole }),
      });
      setInvites((prev) => [invite, ...prev]);
      setInviteEmail("");
      setMessage(`Invitation envoyée à ${invite.email}.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setInviting(false);
    }
  }

  async function handleRoleChange(memberUserId, role) {
    if (!workspace || !canManage) return;
    setRoleBusyId(memberUserId);
    setError("");
    try {
      const updated = await api(`/workspaces/${workspace.id}/members/${memberUserId}`, {
        method: "PATCH",
        body: JSON.stringify({ role }),
      });
      setMembers((prev) => prev.map((m) => (m.user_id === memberUserId ? updated : m)));
      setMessage("Rôle mis à jour.");
    } catch (err) {
      setError(err.message);
    } finally {
      setRoleBusyId(null);
    }
  }

  async function confirmRemoveMember() {
    if (!workspace || !memberToRemove) return;
    setRemoving(true);
    setError("");
    try {
      await api(`/workspaces/${workspace.id}/members/${memberToRemove.user_id}`, {
        method: "DELETE",
      });
      setMembers((prev) => prev.filter((m) => m.user_id !== memberToRemove.user_id));
      setMessage(`${memberToRemove.full_name || memberToRemove.email} a été retiré.`);
      setMemberToRemove(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setRemoving(false);
    }
  }

  async function revokeInvite(inviteId) {
    if (!workspace) return;
    setError("");
    try {
      await api(`/workspaces/${workspace.id}/invites/${inviteId}`, { method: "DELETE" });
      setInvites((prev) => prev.filter((i) => i.id !== inviteId));
      setMessage("Invitation annulée.");
    } catch (err) {
      setError(err.message);
    }
  }

  function copyInviteLink(token) {
    const url = `${window.location.origin}/invites/${token}`;
    navigator.clipboard?.writeText(url);
    setMessage("Lien d'invitation copié dans le presse-papiers.");
  }

  if (loading) {
    return (
      <AppShell>
        <PageHeader title="Équipe" subtitle="Chargement..." />
        <CardSkeleton className="col-span-12 lg:col-span-8" />
      </AppShell>
    );
  }

  return (
    <AppShell>
      <PageHeader
        title="Équipe"
        subtitle="Gérez les membres, rôles et accès de votre espace de travail."
      />

      <Feedback error={error} message={message} />

        <section className="col-span-12 rounded border border-outline-variant/30 bg-surface-container-low p-md lg:col-span-8">
          <h2 className="font-title-md text-title-md text-on-surface">Espace de travail</h2>
          <p className="mt-xs text-[14px] text-on-surface-variant">
            Votre rôle : <strong>{user?.workspace_role_label || workspace?.role_label}</strong>
          </p>

          {canRename ? (
            <form onSubmit={handleRename} className="mt-md flex flex-wrap items-end gap-sm">
              <label className="min-w-[240px] flex-1">
                <span className="mb-xs block font-label-caps text-label-caps uppercase text-on-surface-variant">
                  Nom de l'organisation
                </span>
                <input
                  type="text"
                  value={workspaceName}
                  onChange={(e) => setWorkspaceName(e.target.value)}
                  className="w-full rounded border border-outline-variant/40 bg-surface px-sm py-base text-on-surface"
                  minLength={2}
                  required
                />
              </label>
              <button
                type="submit"
                disabled={savingName}
                className="rounded bg-primary px-md py-base font-label-caps text-label-caps uppercase text-on-primary disabled:opacity-50"
              >
                {savingName ? "Enregistrement..." : "Enregistrer"}
              </button>
            </form>
          ) : (
            <p className="mt-md text-[16px] font-medium text-on-surface">{workspace?.name}</p>
          )}
        </section>

        <section className="col-span-12 rounded border border-outline-variant/30 bg-surface-container-low p-md lg:col-span-4">
          <h2 className="font-title-md text-title-md text-on-surface">Vos accès</h2>
          <ul className="mt-sm space-y-sm text-[14px] text-on-surface-variant">
            {(workspace?.permissions || user?.permissions || []).map((perm) => (
              <li key={perm} className="flex items-start gap-sm">
                <Icon name="check_circle" size={16} className="mt-0.5 shrink-0 text-success" />
                <span>{PERM_LABELS[perm] || perm.replaceAll("_", " ")}</span>
              </li>
            ))}
          </ul>
        </section>

        {canManage ? (
          <>
            <section className="col-span-12 rounded border border-outline-variant/30 bg-surface-container-low p-md lg:col-span-5">
              <h2 className="font-title-md text-title-md text-on-surface">Inviter un membre</h2>
              <p className="mt-xs text-[14px] text-on-surface-variant">
                L'invité recevra un lien à ouvrir après connexion (même adresse e-mail).
              </p>
              <form onSubmit={handleInvite} className="mt-md space-y-sm">
                <label>
                  <span className="mb-xs block font-label-caps text-label-caps uppercase text-on-surface-variant">
                    E-mail
                  </span>
                  <input
                    type="email"
                    value={inviteEmail}
                    onChange={(e) => setInviteEmail(e.target.value)}
                    className="w-full rounded border border-outline-variant/40 bg-surface px-sm py-base"
                    required
                  />
                </label>
                <label>
                  <span className="mb-xs block font-label-caps text-label-caps uppercase text-on-surface-variant">
                    Rôle
                  </span>
                  <select
                    value={inviteRole}
                    onChange={(e) => setInviteRole(e.target.value)}
                    className="w-full rounded border border-outline-variant/40 bg-surface px-sm py-base"
                  >
                    {assignableRoles
                      .filter((r) => r.value !== "owner")
                      .map((r) => (
                        <option key={r.value} value={r.value}>
                          {r.label}
                        </option>
                      ))}
                  </select>
                </label>
                <button
                  type="submit"
                  disabled={inviting}
                  className="flex w-full items-center justify-center gap-xs rounded bg-primary px-md py-base font-label-caps text-label-caps uppercase text-on-primary disabled:opacity-50"
                >
                  <Icon name="person_add" size={18} />
                  {inviting ? "Envoi..." : "Envoyer l'invitation"}
                </button>
              </form>
            </section>

            <section className="col-span-12 rounded border border-outline-variant/30 bg-surface-container-low p-md lg:col-span-7">
              <h2 className="font-title-md text-title-md text-on-surface">Invitations en attente</h2>
              {invites.length === 0 ? (
                <p className="mt-sm text-[14px] text-on-surface-variant">Aucune invitation en cours.</p>
              ) : (
                <ul className="mt-sm divide-y divide-outline-variant/20">
                  {invites.map((invite) => (
                    <li key={invite.id} className="flex flex-wrap items-center justify-between gap-sm py-sm">
                      <div>
                        <p className="font-medium text-on-surface">{invite.email}</p>
                        <p className="text-[13px] text-on-surface-variant">
                          {invite.role_label} · expire le{" "}
                          {new Date(invite.expires_at).toLocaleDateString("fr-FR")}
                        </p>
                      </div>
                      <div className="flex gap-xs">
                        <button
                          type="button"
                          onClick={() => copyInviteLink(invite.token)}
                          className="rounded border border-outline-variant/40 px-sm py-xs text-[13px] hover:bg-surface-variant/30"
                        >
                          Copier le lien
                        </button>
                        <button
                          type="button"
                          onClick={() => revokeInvite(invite.id)}
                          className="rounded border border-critical/30 px-sm py-xs text-[13px] text-critical hover:bg-critical/10"
                        >
                          Annuler
                        </button>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="col-span-12 rounded border border-outline-variant/30 bg-surface-container-low p-md">
              <h2 className="font-title-md text-title-md text-on-surface">Membres</h2>
              <div className="mt-sm overflow-x-auto">
                <table className="w-full min-w-[640px] text-left text-[14px]">
                  <thead>
                    <tr className="border-b border-outline-variant/30 text-on-surface-variant">
                      <th className="py-sm pr-sm">Membre</th>
                      <th className="py-sm pr-sm">Rôle</th>
                      <th className="py-sm pr-sm">Depuis</th>
                      <th className="py-sm">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {members.map((member) => {
                      const isSelf = member.user_id === user?.id;
                      const isOwner = member.role === "owner";
                      const canEditRole =
                        !isSelf &&
                        assignableRoles.some((r) => r.value === member.role || r.value !== "owner") &&
                        (user?.workspace_role === "owner" || !isOwner);
                      return (
                        <tr key={member.user_id} className="border-b border-outline-variant/15">
                          <td className="py-sm pr-sm">
                            <p className="font-medium text-on-surface">{member.full_name}</p>
                            <p className="font-data-mono text-[12px] text-on-surface-variant">{member.email}</p>
                          </td>
                          <td className="py-sm pr-sm">
                            {canEditRole ? (
                              <select
                                value={member.role}
                                disabled={roleBusyId === member.user_id}
                                onChange={(e) => handleRoleChange(member.user_id, e.target.value)}
                                className="rounded border border-outline-variant/40 bg-surface px-sm py-xs"
                              >
                                {assignableRoles.map((r) => (
                                  <option key={r.value} value={r.value}>
                                    {r.label}
                                  </option>
                                ))}
                              </select>
                            ) : (
                              <span>{member.role_label}</span>
                            )}
                          </td>
                          <td className="py-sm pr-sm text-on-surface-variant">
                            {new Date(member.joined_at).toLocaleDateString("fr-FR")}
                          </td>
                          <td className="py-sm">
                            {!isSelf && canEditRole ? (
                              <button
                                type="button"
                                onClick={() => setMemberToRemove(member)}
                                className="text-[13px] text-critical hover:underline"
                              >
                                Retirer
                              </button>
                            ) : (
                              <span className="text-on-surface-variant">—</span>
                            )}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        ) : (
          <section className="col-span-12 rounded border border-outline-variant/30 bg-surface-container-low p-md">
            <p className="text-[14px] text-on-surface-variant">
              Vous n'avez pas la permission de gérer les membres. Contactez un administrateur de
              l'espace de travail.
            </p>
          </section>
        )}

      <p className="col-span-12 text-[13px] text-on-surface-variant">
        <Link to="/profile" className="text-primary hover:underline">
          Retour au profil
        </Link>
      </p>

      <ConfirmDialog
        open={Boolean(memberToRemove)}
        tone="critical"
        title="Retirer ce membre ?"
        description={
          memberToRemove
            ? `${memberToRemove.full_name || memberToRemove.email} n'aura plus accès aux plateformes de cet espace.`
            : ""
        }
        confirmLabel={removing ? "Retrait..." : "Retirer"}
        cancelLabel="Annuler"
        onConfirm={confirmRemoveMember}
        onCancel={() => setMemberToRemove(null)}
      />
    </AppShell>
  );
}
