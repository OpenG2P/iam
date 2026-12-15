"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import Image from "next/image";
import { useParams, useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { toast } from "react-toastify";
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
          setSelected({ [AGENT_APP]: [], ...assigned });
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
        <div className="mb-5 flex gap-6 border-b border-[#D5DCE3]">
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

        {tab === "agency" && (
          <RoleList
            empty={t("noAgencyDataPolicies")}
            loading={loading}
            items={agencyPolicies.map((policy) => ({
              id: policy.policy_mnemonic,
              label: policy.policy_mnemonic,
              detail: policy.policy_target,
            }))}
            selected={selected[AGENT_APP] || []}
            onToggle={(role) => toggle(AGENT_APP, role)}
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
    </form>
  );
}

function RoleList({
  empty,
  loading,
  items,
  selected,
  onToggle,
}: {
  empty: string;
  loading: boolean;
  items: { id: string; label: string; detail?: string }[];
  selected: string[];
  onToggle: (id: string) => void;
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
            onChange={() => onToggle(item.id)}
          />
          <span>{item.label}</span>
          {item.detail ? <span className="text-[#5E6A78]">{item.detail}</span> : null}
        </label>
      ))}
    </div>
  );
}
