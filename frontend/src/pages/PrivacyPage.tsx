import { useState } from "react";
import { Download, Shield, Trash2 } from "lucide-react";
import { apiFetch } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { CreativeLoader } from "../components/CreativeLoader";

export function PrivacyPage() {
  const { user, logout } = useAuth();
  const [exported, setExported] = useState<string | null>(null);
  const [status, setStatus] = useState<string | null>(null);
  const [loadingExport, setLoadingExport] = useState(false);

  async function handleExport() {
    setLoadingExport(true);
    try {
      const data = await apiFetch<Record<string, unknown>>("/privacy/export");
      setExported(JSON.stringify(data, null, 2));
      setStatus("Your complete career dossier export is ready below.");
    } finally {
      setLoadingExport(false);
    }
  }

  async function handleDeleteAccount() {
    await apiFetch("/privacy/account", { method: "DELETE" });
    logout();
  }

  return (
    <div className="max-w-3xl mx-auto space-y-6 animate-fade-up">
      <div className="surface-card rounded-xl p-6 space-y-4">
        <div className="flex items-start gap-3">
          <div className="w-9 h-9 rounded-lg bg-[#E8DBC6] border border-[#CBB79B] flex items-center justify-center shrink-0">
            <Shield className="w-4 h-4 text-[#3B3124]" />
          </div>
          <div>
            <h1 className="font-display text-2xl font-semibold text-[#1E1F21]">Privacy and data ledger</h1>
            <p className="text-sm text-[#5C4F3E] mt-1 leading-relaxed">
              Account: <span className="font-medium text-[#1E1F21]">{user?.email}</span>. Export a full machine-readable record or permanently delete your stored profile.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap gap-3 pt-1">
          <button
            type="button"
            onClick={() => void handleExport()}
            disabled={loadingExport}
            className="h-10 px-4 rounded-lg bg-[#3B3124] hover:bg-[#1E1F21] disabled:opacity-60 text-sm font-medium text-[#F9F5EA] inline-flex items-center gap-2 transition-colors"
          >
            <Download className="w-4 h-4" />
            {loadingExport ? "Exporting dossier..." : "Export my career data (JSON)"}
          </button>

          <button
            type="button"
            onClick={() => void handleDeleteAccount()}
            className="h-10 px-4 rounded-lg border border-[#991B1B]/30 bg-[#FEF2F2] hover:bg-[#FEE2E2] text-sm font-medium text-[#991B1B] inline-flex items-center gap-2 transition-colors"
          >
            <Trash2 className="w-4 h-4" />
            Delete my account and data
          </button>
        </div>

        {loadingExport && <CreativeLoader variant="inline" label="Compiling encrypted dossier export..." />}
        {status && <p className="text-xs text-[#2F5E41] font-medium">{status}</p>}
      </div>

      {exported && (
        <div className="surface-card rounded-xl p-5 space-y-2">
          <div className="text-xs font-medium text-[#5C4F3E]">Exported JSON payload</div>
          <pre className="p-4 rounded-lg bg-[#F9F5EA] border border-[#CBB79B] text-xs font-mono text-[#1E1F21] overflow-x-auto max-h-96 leading-relaxed">
            {exported}
          </pre>
        </div>
      )}
    </div>
  );
}
