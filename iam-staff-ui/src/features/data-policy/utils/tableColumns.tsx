import Can from "@/components/Can";
import DeleteButton from "@/components/DeleteButton";
import { statusLabel } from "@/shared/utils/statusLabel";
import { DataPolicy } from "../types";

export function getDataPolicyColumns(
  onDelete: (dp: DataPolicy) => void,
  t: any,
  readOnly = false,
) {
  const columns = [
    {
      key: "mnemonic",
      header: t("mnemonic"),
      render: (dp: DataPolicy) => dp.policy_mnemonic,
    },
    {
      key: "description",
      header: t("description"),
      render: (dp: DataPolicy) => dp.policy_description || "—",
    },
    {
      key: "policy_target",
      header: t("policy_target"),
      render: (dp: DataPolicy) => dp.policy_target || "—",
    },
    {
      key: "policy_type",
      header: t("policyType"),
      render: (dp: DataPolicy) => dp.policy_type || "—",
    },
    {
      key: "register_subject",
      header: t("register_subject"),
      render: (dp: DataPolicy) =>
        dp.policy_target === "REGISTER_RECORD" ? dp.register_subject || "—" : "",
    },
    {
      key: "status",
      header: t("clientStatus"),
      // header: t("status"),
      render: (dp: DataPolicy) => (
        <span title={dp.sync_error || undefined}>{statusLabel(t, dp.sync_status)}</span>
      ),
    },
  ];
  if (!readOnly) {
    columns.push({
      key: "actions",
      header: t("actions"),
      render: (dp: DataPolicy) => (
        <div className="flex gap-2" onClick={(event) => event.stopPropagation()}>
          {createDeleteButton(() => onDelete(dp), "dataPolicy:delete", t)}
        </div>
      ),
    });
  }
  return columns;
}

export function createDeleteButton(
  onDelete: () => void,
  action: string,
  t: any,
) {
  return (
    <Can action={action}>
      <DeleteButton onClick={onDelete}>
        {t("delete")}
      </DeleteButton>
    </Can>
  );
}
