"use client";

import { useEffect, useState } from "react";
import { useTranslations } from "next-intl";
import { toast } from "react-toastify";
import { Button, Card } from "@/components";
import { useFetch } from "@/shared/hooks/useFetch";

interface AgencyApplication {
  id: number;
  application_mnemonic: string;
  application_description?: string | null;
  granted: boolean;
}

export default function AgencyApplicationsTab({
  agencyId,
  isActive,
}: {
  agencyId: string;
  isActive: boolean;
}) {
  const t = useTranslations();
  const { execute } = useFetch<{ items?: AgencyApplication[] }>();
  const [items, setItems] = useState<AgencyApplication[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!isActive) return;
    let cancelled = false;
    setLoading(true);
    execute("/api/agencies/applications", {
      method: "POST",
      body: JSON.stringify({ agency_id: agencyId }),
    }).then((data) => {
      if (cancelled) return;
      const list = data?.items ?? [];
      setItems(list);
      setSelected(list.filter((item) => item.granted).map((item) => item.application_mnemonic));
      setLoading(false);
    });
    return () => {
      cancelled = true;
    };
  }, [agencyId, isActive]);

  function toggle(mnemonic: string) {
    setSelected((current) =>
      current.includes(mnemonic) ? current.filter((item) => item !== mnemonic) : [...current, mnemonic],
    );
  }

  async function save() {
    setSaving(true);
    const data = await execute("/api/agencies/applications/set", {
      method: "POST",
      body: JSON.stringify({ agency_id: agencyId, application_mnemonics: selected }),
    });
    setSaving(false);
    if (!data?.items) {
      toast.error(t("genericErrorDescription"));
      return;
    }
    setItems(data.items);
    setSelected(data.items.filter((item) => item.granted).map((item) => item.application_mnemonic));
    toast.success(t("agencyStatusUpdated"));
  }

  return (
    <Card padding="none" className="pb-6">
      <div className="px-9 pt-6 pb-4">
        <h2 className="m-0 text-[20px] font-medium text-black">{t("tabAgencyApplications")}</h2>
        <p className="mt-2 mb-0 text-[14px] text-gray-600">{t("agencyApplicationsHint")}</p>
      </div>
      {loading ? (
        <p className="px-9 text-gray-500">{t("loading")}</p>
      ) : (
        <div className="px-9 flex flex-col gap-3">
          {items.length === 0 && <p className="text-gray-500">{t("noData")}</p>}
          {items.map((item) => (
            <label key={item.id} className="flex items-center gap-3 text-[16px]">
              <input
                type="checkbox"
                checked={selected.includes(item.application_mnemonic)}
                onChange={() => toggle(item.application_mnemonic)}
              />
              <span>
                {item.application_description
                  ? `${item.application_mnemonic} — ${item.application_description}`
                  : item.application_mnemonic}
              </span>
            </label>
          ))}
          <div>
            <Button type="button" onClick={save} disabled={saving || items.length === 0}>
              {t("save")}
            </Button>
          </div>
        </div>
      )}
    </Card>
  );
}
