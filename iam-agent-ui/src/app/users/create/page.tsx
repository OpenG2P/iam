"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import Image from "next/image";
import { useParams, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { toast } from "react-toastify";
import { X } from "lucide-react";
import CustomDropdown from "@/features/data-policy/components/CustomDropdown";

type Policy = {
  policy_mnemonic: string;
  policy_target?: string;
};

type ApplicationRole = {
  role_mnemonic: string;
  role_description?: string | null;
};

type ApplicationRoles = {
  application_mnemonic: string;
  application_description?: string | null;
  roles: ApplicationRole[];
};

type TabId = "agency" | "agent" | "roles";

const AGENT_APP = "agent-app";

function errorMessage(data: { error?: unknown; response_header?: { response_error_message?: string } }) {
  return (
    data.response_header?.response_error_message ||
    (typeof data.error === "string" && data.error) ||
    ""
  );
}

export default function AgentFormPage() {
  const t = useTranslations();
  const router = useRouter();
  const params = useParams<{ id?: string }>();
  const userId = typeof params.id === "string" ? params.id : undefined;
  const editing = Boolean(userId);
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [applications, setApplications] = useState<ApplicationRoles[]>([]);
  const [selected, setSelected] = useState<Record<string, string[]>>({ [AGENT_APP]: [] });
  const [tab, setTab] = useState<TabId>("agency");
  const [applicationId, setApplicationId] = useState("");
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const [baseline, setBaseline] = useState<Record<string, string[]>>({ [AGENT_APP]: [] });
  const [changesOpen, setChangesOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      const requests: Promise<Response>[] = [
        fetch("/api/users/data-policies"),
        fetch("/api/users/application-roles", { method: "POST" }),
      ];
      if (userId) {
        requests.push(fetch("/api/users?current_page=1&page_size=100"));
      }
      const [policiesResponse, rolesResponse, userResponse] = await Promise.all(requests);
      const policiesData = await policiesResponse.json();
      const rolesData = await rolesResponse.json();
      if (cancelled) return;
      if (!policiesResponse.ok) toast.error(errorMessage(policiesData) || t("loadFailed"));
      if (!rolesResponse.ok) toast.error(errorMessage(rolesData) || t("loadFailed"));
      const nextPolicies = Array.isArray(policiesData.policies) ? policiesData.policies : [];
      const nextApplications = Array.isArray(rolesData.items) ? rolesData.items : [];
      setPolicies(nextPolicies);
      setApplications(nextApplications);
      setApplicationId(nextApplications[0]?.application_mnemonic || "");
      if (userResponse) {
        const userData = await userResponse.json();
        const user = (userData.users || []).find((item: { id: string }) => item.id === userId);
        if (!user) {
          toast.error(t("loadFailed"));
        } else {
          setFirstName(user.first_name || "");
          setLastName(user.last_name || "");
          setEmail(user.email || "");
          const assigned = user.client_roles && typeof user.client_roles === "object" ? user.client_roles : {};
          const nextSelected = { [AGENT_APP]: [], ...assigned };
          setSelected(nextSelected);
          setBaseline(nextSelected);
        }
      }
      setLoading(false);
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [t, userId]);

  const agencyPolicies = useMemo(
    () => policies.filter((policy) => policy.policy_mnemonic.startsWith("AGC_")),
    [policies],
  );
  const agentPolicies = useMemo(
    () => policies.filter((policy) => policy.policy_mnemonic.startsWith("AGT_")),
    [policies],
  );
  const currentApplication = applications.find((item) => item.application_mnemonic === applicationId);

  const policyChanges = useMemo(() => {
    const before = (baseline[AGENT_APP] || []).filter((role) => role.startsWith("AGT_"));
    const after = (selected[AGENT_APP] || []).filter((role) => role.startsWith("AGT_"));
    return listDiff(before, after);
  }, [baseline, selected]);

  const roleChanges = useMemo(() => {
    const clientIds = new Set([
      ...applications.map((application) => application.application_mnemonic),
      ...Object.keys(baseline),
      ...Object.keys(selected),
    ]);
    clientIds.delete(AGENT_APP);
    return [...clientIds]
      .map((clientId) => ({
        clientId,
        ...listDiff(baseline[clientId] || [], selected[clientId] || []),
      }))
      .filter((item) => item.added.length || item.removed.length);
  }, [applications, baseline, selected]);

  function toggle(clientId: string, role: string) {
    setSelected((current) => {
      const roles = current[clientId] || [];
      const next = roles.includes(role) ? roles.filter((item) => item !== role) : [...roles, role];
      return { ...current, [clientId]: next };
    });
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    const clientRoles: Record<string, string[]> = {};
    const policyRoles = selected[AGENT_APP] || [];
    if (policyRoles.length) clientRoles[AGENT_APP] = policyRoles;
    for (const application of applications) {
      const roles = selected[application.application_mnemonic] || [];
      if (roles.length) clientRoles[application.application_mnemonic] = roles;
    }
    setSaving(true);
    try {
      const response = editing
        ? await fetch("/api/users/roles", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ user_id: userId, client_roles: clientRoles }),
          })
        : await fetch("/api/users", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              first_name: firstName,
              last_name: lastName,
              email,
              client_roles: clientRoles,
            }),
          });
      const data = await response.json();
      if (!response.ok) {
        toast.error(errorMessage(data) || (editing ? t("updateFailed") : t("createFailed")));
        return;
      }
      toast.success(editing ? t("userUpdated") : t("userCreated"));
      router.push("/");
    } finally {
      setSaving(false);
    }
  }

  const fieldClass = "w-full rounded-[10px] border border-(--color-grey) px-3 py-2 text-[16px] disabled:bg-[#E8EDF1]";
  const tabs: { id: TabId; label: string }[] = [
    { id: "agency", label: t("navAgencyDataPolicies") },
    { id: "agent", label: t("navAgentDataPolicies") },
    { id: "roles", label: t("roles") },
  ];

  return (
    <form onSubmit={save} className="mb-6 flex flex-col gap-5">
      <div className="flex items-center justify-between gap-4 rounded-[10px] border border-[#D5DCE3] bg-white p-6">
        <div className="flex items-center gap-4">
          <button
            type="button"
            onClick={() => router.push("/")}
            className="flex h-9 w-9 items-center justify-center rounded-[10px] bg-[#E8EDF1] transition-colors hover:bg-[#D5DCE3]"
          >
            <Image src="/arrow_back_01.png" alt="Back" width={20} height={20} className="opacity-50" />
          </button>
          <h1 className="m-0 text-lg font-semibold text-[#1C2430]">{editing ? t("editUser") : t("addUser")}</h1>
        </div>
        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => router.push("/")}
            disabled={saving}
            className="h-8.5 rounded-[10px] bg-[#E8EDF1] px-5 text-sm font-semibold text-[#1C2430]"
          >
            {t("cancel")}
          </button>
          <button
            type="submit"
            disabled={saving || loading}
            className="h-8.5 rounded-[10px] bg-(--color-accent) px-5 text-sm font-semibold text-white disabled:opacity-50"
          >
            {saving ? t("saving") : t("save")}
          </button>
        </div>
      </div>

      <div className="rounded-[10px] border border-[#D5DCE3] bg-white p-6">
        <div className="grid max-w-3xl grid-cols-1 gap-4 md:grid-cols-2">
          <label className="grid gap-1 text-[16px] text-[#1C2430]">
            {t("firstName")}
            <input className={fieldClass} required disabled={editing} value={firstName} onChange={(event) => setFirstName(event.target.value)} />
          </label>
          <label className="grid gap-1 text-[16px] text-[#1C2430]">
            {t("lastName")}
            <input className={fieldClass} required disabled={editing} value={lastName} onChange={(event) => setLastName(event.target.value)} />
          </label>
          <label className="grid gap-1 text-[16px] text-[#1C2430] md:col-span-2">
            {t("email")}
            <input className={fieldClass} type="email" required disabled={editing} value={email} onChange={(event) => setEmail(event.target.value)} />
          </label>
        </div>
      </div>

      <div className="rounded-[10px] border border-[#D5DCE3] bg-white p-6">
        <div className="mb-5 flex items-center justify-between gap-4 border-b border-[#D5DCE3]">
          <div className="flex gap-6">
            {tabs.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setTab(item.id)}
                className={`-mb-px border-b-2 pb-3 text-[16px] font-medium ${
                  tab === item.id
                    ? "border-[#2A6FDB] text-[#2A6FDB]"
                    : "border-transparent text-[#5E6A78]"
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>
          {tab !== "agency" && (
            <button
              type="button"
              onClick={() => setChangesOpen(true)}
              className="mb-2 rounded-[10px] border border-[#2A6FDB] px-4 py-2 text-[16px] font-medium text-[#2A6FDB]"
            >
              {t("showChanges")}
            </button>
          )}
        </div>

        {tab === "agency" && (
          <RoleList
            empty={t("noAgencyDataPolicies")}
            loading={loading}
            items={agencyPolicies.map((policy) => ({
              id: policy.policy_mnemonic,
              label: policy.policy_mnemonic,
              detail: policy.policy_target,
            }))}
            selected={agencyPolicies.map((policy) => policy.policy_mnemonic)}
            onToggle={() => {}}
            readOnly
          />
        )}
        {tab === "agent" && (
          <RoleList
            empty={t("noAgentDataPolicies")}
            loading={loading}
            items={agentPolicies.map((policy) => ({
              id: policy.policy_mnemonic,
              label: policy.policy_mnemonic,
              detail: policy.policy_target,
            }))}
            selected={selected[AGENT_APP] || []}
            onToggle={(role) => toggle(AGENT_APP, role)}
          />
        )}
        {tab === "roles" && (
          <div className="grid gap-4">
            <div className="flex items-center gap-3">
              <span className="flex h-10 shrink-0 items-center text-[16px] font-medium leading-none text-[#1B2133]">
                {t("application")}
              </span>
              <div className="w-80">
                <CustomDropdown
                  triggerClassName="h-10 py-0"
                  options={applications.map((application) => ({
                    value: application.application_mnemonic,
                    label: application.application_description || application.application_mnemonic,
                  }))}
                  value={applicationId}
                  onChange={setApplicationId}
                  loading={loading}
                  placeholder={t("selectApplication")}
                />
              </div>
            </div>
            <RoleList
              empty={t("noRoles")}
              loading={loading}
              items={(currentApplication?.roles || []).map((role) => ({
                id: role.role_mnemonic,
                label: role.role_mnemonic,
                detail: role.role_description || "",
              }))}
              selected={selected[applicationId] || []}
              onToggle={(role) => toggle(applicationId, role)}
            />
          </div>
        )}
      </div>
      {changesOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" onClick={() => setChangesOpen(false)}>
          <div
            className="max-h-[80vh] w-full max-w-3xl overflow-y-auto rounded-[10px] border-4 border-[#000000] bg-white p-8 shadow-lg"
            onClick={(event) => event.stopPropagation()}
            role="dialog"
          >
            <div className="mb-6 flex items-center justify-between">
              <h2 className="text-[22px] font-bold text-[#000000]">{t("showChanges")}</h2>
              <button type="button" className="cursor-pointer text-[#1C2430]" aria-label="Close" onClick={() => setChangesOpen(false)}>
                <X size={22} strokeWidth={2.5} />
              </button>
            </div>
            <div className="grid gap-4">
              <ChangeGroup title={t("navAgentDataPolicies")} added={policyChanges.added} removed={policyChanges.removed} empty={t("noChanges")} />
              <div>
                <p className="mb-2 text-[16px] font-medium text-[#1B2133]">{t("roles")}</p>
                {roleChanges.length === 0 ? (
                  <p className="rounded-[10px] border border-[#D8DCE6] bg-[#F6F7FB] px-4 py-3 text-[16px] text-[#5C6478]">{t("noChanges")}</p>
                ) : (
                  <div className="grid gap-3">
                    {roleChanges.map((item) => (
                      <div key={item.clientId} className="rounded-[10px] border border-[#D8DCE6] bg-[#F6F7FB] px-4 py-3">
                        <p className="mb-2 text-[16px] font-medium text-[#2A6FDB]">{item.clientId}</p>
                        <ChangeLines added={item.added} removed={item.removed} />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </form>
  );
}

function listDiff(before: string[], after: string[]) {
  const beforeSet = new Set(before);
  const afterSet = new Set(after);
  return {
    added: after.filter((item) => !beforeSet.has(item)),
    removed: before.filter((item) => !afterSet.has(item)),
  };
}

function ChangeGroup({ title, added, removed, empty }: { title: string; added: string[]; removed: string[]; empty: string }) {
  return (
    <div>
      <p className="mb-2 text-[16px] font-medium text-[#1B2133]">{title}</p>
      {added.length === 0 && removed.length === 0 ? (
        <p className="rounded-[10px] border border-[#D8DCE6] bg-[#F6F7FB] px-4 py-3 text-[16px] text-[#5C6478]">{empty}</p>
      ) : (
        <div className="rounded-[10px] border border-[#D8DCE6] bg-[#F6F7FB] px-4 py-3">
          <ChangeLines added={added} removed={removed} />
        </div>
      )}
    </div>
  );
}

function ChangeLines({ added, removed }: { added: string[]; removed: string[] }) {
  return (
    <ul className="grid gap-1">
      {added.map((item) => (
        <li key={`add-${item}`} className="text-[16px] text-[#1B7A3A]">{item}</li>
      ))}
      {removed.map((item) => (
        <li key={`remove-${item}`} className="text-[16px] text-[#C0392B]">{item}</li>
      ))}
    </ul>
  );
}

function RoleList({
  empty,
  loading,
  items,
  selected,
  onToggle,
  readOnly = false,
}: {
  empty: string;
  loading: boolean;
  items: { id: string; label: string; detail?: string }[];
  selected: string[];
  onToggle: (id: string) => void;
  readOnly?: boolean;
}) {
  if (loading) return null;
  if (items.length === 0) return <p className="text-[16px] text-[#5E6A78]">{empty}</p>;
  return (
    <div className="grid gap-2">
      {items.map((item) => (
        <label
          key={item.id}
          className="flex items-center gap-3 rounded-[10px] border border-[#D5DCE3] bg-[#F7F9FA] px-4 py-3 text-[16px] text-[#1C2430]"
        >
          <input
            type="checkbox"
            className="accent-[#2A6FDB]"
            checked={selected.includes(item.id)}
            disabled={readOnly}
            onChange={() => {
              if (!readOnly) onToggle(item.id);
            }}
          />
          <span>{item.label}</span>
          {item.detail ? <span className="text-[#5E6A78]">{item.detail}</span> : null}
        </label>
      ))}
    </div>
  );
}
