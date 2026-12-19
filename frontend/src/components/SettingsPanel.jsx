import React, { useState } from "react";
import { CheckCircle2, Save, Settings, User } from "lucide-react";
import CustomSelect from "./CustomSelect.jsx";

export default function SettingsPanel({ user, onUpdateUser }) {
  const [fullName, setFullName] = useState(user?.name || "");
  const [age, setAge] = useState(user?.age || "");
  const [dob, setDob] = useState(user?.dob || "");
  const [sensoryMode, setSensoryMode] = useState(user?.sensoryMode || "calm");
  const [alertThreshold, setAlertThreshold] = useState(user?.alertThreshold || "50");
  const [saved, setSaved] = useState(false);
  const [saving, setSaving] = useState(false);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setSaved(false);
    try {
      await fetch("/api/profile/update", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: user?.email,
          full_name: fullName,
          age,
          dob,
          sensory_mode: sensoryMode,
          alert_threshold: alertThreshold,
        }),
      }).catch(() => {});

      onUpdateUser({
        ...user,
        name: fullName,
        age,
        dob,
        sensoryMode,
        alertThreshold,
      });
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="dashboard-card p-6 max-w-2xl mx-auto space-y-6 animate-fade-in">
      <div className="flex items-center gap-3 pb-4 border-b border-slate-100">
        <Settings className="w-5 h-5 text-blue-600" />
        <div>
          <h2 className="text-lg font-bold text-slate-900">Profile &amp; Preferences</h2>
          <p className="text-xs text-slate-500">
            Manage your personal details and {user?.role} dashboard settings
          </p>
        </div>
      </div>

      <form onSubmit={handleSave} className="space-y-4">
        <div className="grid sm:grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-700 block">Full Name</label>
            <div className="relative">
              <User className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full pl-9 pr-3 py-2 rounded-xl border border-slate-200 text-sm"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-700 block">Email Address</label>
            <input
              type="email"
              disabled
              value={user?.email || ""}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-slate-50 text-sm text-slate-500"
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-700 block">Age (Auto from DOB)</label>
            <input
              type="number"
              min="3"
              max="100"
              value={age}
              onChange={(e) => setAge(e.target.value)}
              placeholder="Auto-calculated"
              className="w-full px-3 py-2 rounded-xl border border-slate-200 bg-slate-50 text-sm"
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-700 block">Date of Birth</label>
            <input
              type="date"
              value={dob}
              onChange={(e) => {
                const val = e.target.value;
                setDob(val);
                if (val) {
                  const birth = new Date(val);
                  const today = new Date();
                  let calcAge = today.getFullYear() - birth.getFullYear();
                  const m = today.getMonth() - birth.getMonth();
                  if (m < 0 || (m === 0 && today.getDate() < birth.getDate())) {
                    calcAge -= 1;
                  }
                  if (calcAge >= 0 && calcAge <= 120) {
                    setAge(String(calcAge));
                  }
                }
              }}
              className="w-full px-3 py-2 rounded-xl border border-slate-200 text-sm"
            />
          </div>
        </div>

        <div className="pt-2 border-t border-slate-100 grid sm:grid-cols-2 gap-4">
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-700 block">Sensory / Sound Mode</label>
            <CustomSelect
              value={sensoryMode}
              onChange={setSensoryMode}
              options={[
                { value: "calm", label: "Calm Visuals (Low Sensory)" },
                { value: "playful", label: "Playful Sounds & Animations" },
              ]}
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-700 block">
              Engagement Alert Threshold
            </label>
            <CustomSelect
              value={alertThreshold}
              onChange={setAlertThreshold}
              options={[
                { value: "40", label: "40% (Relaxed)" },
                { value: "50", label: "50% (Standard)" },
                { value: "65", label: "65% (Strict)" },
              ]}
            />
          </div>
        </div>

        <div className="flex items-center justify-between pt-3">
          {saved ? (
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-700">
              <CheckCircle2 className="w-4 h-4" /> Settings saved!
            </span>
          ) : (
            <span />
          )}
          <button type="submit" disabled={saving} className="btn-primary">
            <Save className="w-4 h-4" />
            {saving ? "Saving..." : "Save Settings"}
          </button>
        </div>
      </form>
    </div>
  );
}
