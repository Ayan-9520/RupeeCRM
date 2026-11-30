import { useEffect, useState } from "react";
import { BadgeCheck, Loader2, Users } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { getMyDesk, saveHrProfile, type DeskNode, type DeskPerson } from "@/lib/python-api";
import { departmentLabel } from "@/lib/login-door";
import { toast } from "sonner";

const LEVEL: Record<string, string> = {
  rm: "RM",
  manager: "Manager",
  business_head: "Business head",
  accounts: "Accounts",
};

const TABS = ["Profile", "Bank & Statutory", "Agent Details", "Documents", "Visa", "My team"] as const;

const BLANK: Record<string, string> = {
  personal_email: "",
  birthday: "",
  gender: "",
  address: "",
  employment_status: "",
  biometric_code: "",
  office: "",
  whatsapp: "",
  facebook: "",
  linkedin: "",
  skype: "",
  twitter: "",
  about: "",
  base_location: "",
  region: "",
  line_name: "",
  regional_head: "",
  confirmation_status: "",
  blood_group: "",
  father_name: "",
  spouse_name: "",
  marital_status: "",
  marriage_date: "",
  nationality: "",
  bank_name: "",
  account_number: "",
  ifsc: "",
  pan: "",
  uan: "",
  agent_code: "",
  visa_country: "",
  visa_type: "",
  visa_expiry: "",
  weekly_off: "",
  shift_timing: "",
  employee_type: "",
  esic_eligible: "",
  induction: "",
  email_quota: "",
  pf_eligible: "",
  probation_period: "",
  notice_period: "",
  qualification: "",
  institute: "",
  aadhaar: "",
  specially_abled: "",
  emergency_phone: "",
  emergency_person: "",
  emergency_relation: "",
  education_lines: "",
  language_lines: "",
  photo: "",
};

function linesOf(value: string) {
  return value.split("\n").map((line) => line.trim()).filter(Boolean);
}

function shown(value: string | null | undefined) {
  const text = (value || "").trim();
  return text || "—";
}

function when(value: string | null | undefined) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="grid grid-cols-[140px_1fr] gap-3 border-b border-dashed border-[#eef3ef] py-1.5 text-[13px] last:border-0">
      <div className="text-[#6b5f80]">{label}</div>
      <div className={value === "—" ? "text-slate-300" : "font-semibold text-[#390A5D]"}>{value}</div>
    </div>
  );
}

function Field({
  label,
  name,
  form,
  editing,
  onChange,
}: {
  label: string;
  name: string;
  form: Record<string, string>;
  editing: boolean;
  onChange: (name: string, value: string) => void;
}) {
  return (
    <label className="grid grid-cols-1 items-center gap-1 border-b border-dashed border-[#eef3ef] py-1.5 text-[13px] last:border-0 sm:grid-cols-[140px_1fr] sm:gap-3">
      <span className="text-[#6b5f80]">{label}</span>
      {editing ? (
        <input
          value={form[name] || ""}
          onChange={(event) => onChange(name, event.target.value)}
          className="h-9 w-full rounded-xl border border-[#d8ecdd] bg-[#F4FBF6] px-3 text-sm text-[#14281c] outline-none focus:border-[#10662A] focus:bg-white"
        />
      ) : (
        <span className={shown(form[name]) === "—" ? "text-slate-300" : "font-semibold text-[#390A5D]"}>{shown(form[name])}</span>
      )}
    </label>
  );
}

function countTeam(nodes: DeskNode[]): number {
  return nodes.reduce((sum, node) => sum + 1 + countTeam(node.children), 0);
}

function TeamBranch({ node }: { node: DeskNode }) {
  const title = [node.sales_title, departmentLabel(node.department)].filter(Boolean).join(" · ");
  return (
    <li className="mt-2">
      <div className="rounded-xl border border-[#d8ecdd] bg-[#F4FBF6] px-3 py-2">
        <div className="font-semibold text-[#390A5D]">
          {node.full_name}
          {node.sales_grade ? <span className="ml-1 text-xs text-[#5c4d72]">({node.sales_grade})</span> : null}
        </div>
        <div className="text-xs text-[#5c4d72]">{title || "Employee"} · {node.email}</div>
      </div>
      {node.children.length > 0 ? (
        <ul className="ml-4 border-l border-[#d8ecdd] pl-3">
          {node.children.map((child) => (
            <TeamBranch key={child.id} node={child} />
          ))}
        </ul>
      ) : null}
    </li>
  );
}

export function StaffProfile() {
  const { role } = useAuth();
  const admin = role === "admin" || role === "ceo" || role === "super_admin";
  const staff = admin || role === "coordinator";
  const showTeam = staff || role === "caller";
  const [desk, setDesk] = useState<{ me: DeskPerson; chain: DeskPerson[]; team: DeskNode[] } | null>(null);
  const [form, setForm] = useState(BLANK);
  const [tab, setTab] = useState<(typeof TABS)[number]>("Profile");
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(true);
  const [photoOpen, setPhotoOpen] = useState(false);
  const [photoFile, setPhotoFile] = useState<File | null>(null);

  useEffect(() => {
    let alive = true;
    getMyDesk()
      .then((row) => {
        if (!alive) return;
        setDesk(row);
        setForm({ ...BLANK, ...(row.me.hr_profile || {}) });
      })
      .catch(() => {
        if (alive) setDesk(null);
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  const savePhoto = async (source: ImageBitmap | null) => {
    const photo = source
      ? (() => {
          const scale = Math.min(1, 320 / Math.max(source.width, source.height));
          const canvas = document.createElement("canvas");
          canvas.width = Math.max(1, Math.round(source.width * scale));
          canvas.height = Math.max(1, Math.round(source.height * scale));
          canvas.getContext("2d")?.drawImage(source, 0, 0, canvas.width, canvas.height);
          return canvas.toDataURL("image/jpeg", 0.82);
        })()
      : "";
    setSaving(true);
    try {
      const saved = await saveHrProfile({ ...form, photo });
      setForm({ ...BLANK, ...saved });
      setPhotoOpen(false);
      setPhotoFile(null);
      toast.success(photo ? "Photo updated" : "Photo removed");
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not update the photo");
    } finally {
      setSaving(false);
    }
  };
  const uploadPhoto = async () => {
    if (!photoFile) return;
    await savePhoto(await createImageBitmap(photoFile));
  };
  const pickIcon = async (name: string) => {
    const response = await fetch(`/profile-avatars/${name}.jpg`);
    if (!response.ok) {
      toast.error("Icon was not found");
      return;
    }
    await savePhoto(await createImageBitmap(await response.blob()));
  };

  const save = async () => {
    setSaving(true);
    try {
      const saved = await saveHrProfile(form);
      setForm({ ...BLANK, ...saved });
      setEditing(false);
      toast.success("Profile saved");
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Could not save");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="grid place-items-center py-16">
        <Loader2 className="size-5 animate-spin text-[#10662A]" />
      </div>
    );
  }
  if (!desk) return <p className="text-sm text-red-700">Could not load profile</p>;

  const me = desk.me;
  const boss = desk.chain[0];
  const initial = (me.full_name || "?").trim().charAt(0).toUpperCase();
  const set = (name: string, value: string) => setForm((current) => ({ ...current, [name]: value }));
  const keyFields = ["personal_email", "birthday", "gender", "address", "whatsapp", "base_location", "blood_group", "father_name", "qualification", "emergency_phone", "emergency_person", "education_lines", "language_lines", "photo"];
  const completion = Math.round((keyFields.filter((key) => (form[key] || "").trim()).length / keyFields.length) * 100);

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <section className="overflow-hidden rounded-3xl border border-[#d8ecdd] bg-white shadow-[0_12px_32px_rgba(16,102,42,0.06)]">
        <div className="h-1.5 bg-gradient-to-r from-[#10662A] to-[#390A5D]" />
        <div className="flex flex-wrap items-center gap-4 px-5 py-4">
          <div className="flex flex-col items-start gap-2">
            <button type="button" onClick={() => setPhotoOpen(true)} className="grid size-20 place-items-center overflow-hidden rounded-full bg-[#E8F7EC] font-display text-2xl font-bold text-[#10662A] shadow-[0_0_0_3px_#390A5D] ring-4 ring-white" aria-label="Update profile picture">
              {form.photo ? <img src={form.photo} alt="" className="h-full w-full object-cover" /> : initial}
            </button>
            <button type="button" onClick={() => setPhotoOpen(true)} className="text-xs font-semibold text-[#10662A]">Change photo</button>
          </div>
          <div className="min-w-0 flex-1">
            <h1 className="font-display text-xl font-bold text-[#390A5D]">
              {me.full_name}
              {me.sales_grade ? <span className="ml-2 text-sm font-semibold text-[#5c4d72]">({me.sales_grade})</span> : null}
            </h1>
            <p className="text-sm text-[#5c4d72]">{me.sales_title || "Employee"} · {departmentLabel(me.department) || "RupeeDial"}</p>
            <p className="mt-1 truncate font-mono text-xs text-[#10662A]">{me.employee_code || "—"} · joined {when(me.joined_at)} · profile {completion}%</p>
          </div>
          <span className="inline-flex items-center gap-1 rounded-full bg-[#efe7f7] px-3 py-1 text-[11px] font-semibold text-[#390A5D]">
            <BadgeCheck className="size-3.5" /> {admin ? "Admin" : departmentLabel(me.department) || "Team"}
          </span>
        </div>
        <div className="grid grid-cols-2 gap-x-4 gap-y-1 border-t border-[#d8ecdd] px-5 py-3 text-xs md:grid-cols-4">
          {(
            [
              ["Email", me.email],
              ["Phone", shown(me.phone)],
              ["Reports to", boss ? `${boss.full_name}${boss.sales_grade ? ` (${boss.sales_grade})` : ""}` : "—"],
              ["Team size", String(countTeam(desk.team))],
            ] as [string, string][]
          ).map(([label, value]) => (
            <p key={label} className="truncate">
              <span className="text-[#5c4d72]">{label} · </span>
              <span className="font-semibold text-[#390A5D]">{value}</span>
            </p>
          ))}
        </div>
      </section>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-2">
          {TABS.filter((item) => (item === "Bank & Statutory" || item === "Agent Details" || item === "Visa" ? staff : item === "My team" ? showTeam : true)).map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => setTab(item)}
              className={`rounded-full px-3 py-1.5 text-sm font-semibold ${tab === item ? "bg-[#10662A] text-white" : "border border-[#d8ecdd] bg-white text-[#390A5D]"}`}
            >
              {item}
            </button>
          ))}
        </div>
        {tab !== "My team" && tab !== "Documents" ? (
          editing ? (
            <button type="button" onClick={() => void save()} disabled={saving} className="h-9 rounded-full bg-[#10662A] px-4 text-sm font-semibold text-white disabled:opacity-60">
              {saving ? "Saving…" : "Save"}
            </button>
          ) : (
            <button type="button" onClick={() => setEditing(true)} className="h-9 rounded-full border border-[#d8ecdd] bg-white px-4 text-sm font-semibold text-[#10662A]">
              Edit details
            </button>
          )
        ) : null}
      </div>

      {tab === "Profile" ? (
        <div className="grid gap-4 lg:grid-cols-2">
          <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4 shadow-[0_6px_20px_rgba(16,102,42,0.05)] transition hover:shadow-[0_10px_28px_rgba(16,102,42,0.08)]">
            <h2 className="mb-1 flex items-center gap-2 border-b border-[#eef6f0] pb-2 text-sm font-bold text-[#390A5D] before:h-4 before:w-1 before:rounded-full before:bg-gradient-to-b before:from-[#087A35] before:to-[#390A5D] before:content-['']">Contact details</h2>
            <Field label="Personal email" name="personal_email" form={form} editing={editing} onChange={set} />
            <Field label="Current address" name="address" form={form} editing={editing} onChange={set} />
            <Row label="Phone" value={shown(me.phone)} />
            <Field label="WhatsApp" name="whatsapp" form={form} editing={editing} onChange={set} />
          </section>
          <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4 shadow-[0_6px_20px_rgba(16,102,42,0.05)] transition hover:shadow-[0_10px_28px_rgba(16,102,42,0.08)]">
            <h2 className="mb-1 flex items-center gap-2 border-b border-[#eef6f0] pb-2 text-sm font-bold text-[#390A5D] before:h-4 before:w-1 before:rounded-full before:bg-gradient-to-b before:from-[#087A35] before:to-[#390A5D] before:content-['']">Social</h2>
            <Field label="Facebook" name="facebook" form={form} editing={editing} onChange={set} />
            <Field label="LinkedIn" name="linkedin" form={form} editing={editing} onChange={set} />
            <Field label="Skype" name="skype" form={form} editing={editing} onChange={set} />
            <Field label="Twitter" name="twitter" form={form} editing={editing} onChange={set} />
            <Field label="About me" name="about" form={form} editing={editing} onChange={set} />
          </section>
          <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4 shadow-[0_6px_20px_rgba(16,102,42,0.05)] transition hover:shadow-[0_10px_28px_rgba(16,102,42,0.08)]">
            <h2 className="mb-1 flex items-center gap-2 border-b border-[#eef6f0] pb-2 text-sm font-bold text-[#390A5D] before:h-4 before:w-1 before:rounded-full before:bg-gradient-to-b before:from-[#087A35] before:to-[#390A5D] before:content-['']">Employment</h2>
            <Row label="Department" value={departmentLabel(me.department) || "—"} />
            <Row label="Designation" value={me.sales_title || "—"} />
            <Row label="Seat" value={me.finance_level ? LEVEL[me.finance_level] || me.finance_level : "—"} />
            <Field label="Base location" name="base_location" form={form} editing={editing} onChange={set} />
            {admin ? <Field label="Line" name="line_name" form={form} editing={editing} onChange={set} /> : null}
            {admin ? <Field label="Region" name="region" form={form} editing={editing} onChange={set} /> : null}
            {admin ? <Field label="Regional head" name="regional_head" form={form} editing={editing} onChange={set} /> : null}
            {admin ? <Field label="Confirmation" name="confirmation_status" form={form} editing={editing} onChange={set} /> : null}
            {admin ? <Field label="Weekly off" name="weekly_off" form={form} editing={editing} onChange={set} /> : null}
            {admin ? <Field label="Shift timing" name="shift_timing" form={form} editing={editing} onChange={set} /> : null}
            {admin ? <Field label="Employee type" name="employee_type" form={form} editing={editing} onChange={set} /> : null}
            {admin ? <Field label="ESIC eligible" name="esic_eligible" form={form} editing={editing} onChange={set} /> : null}
            {admin ? <Field label="Induction" name="induction" form={form} editing={editing} onChange={set} /> : null}
            {admin ? <Field label="Email quota" name="email_quota" form={form} editing={editing} onChange={set} /> : null}
            {admin ? <Field label="PF eligible" name="pf_eligible" form={form} editing={editing} onChange={set} /> : null}
            {admin ? <Field label="Probation period" name="probation_period" form={form} editing={editing} onChange={set} /> : null}
            {admin ? <Field label="Notice period" name="notice_period" form={form} editing={editing} onChange={set} /> : null}
            {admin ? <Field label="Biometric code" name="biometric_code" form={form} editing={editing} onChange={set} /> : null}
            <Field label="Office" name="office" form={form} editing={editing} onChange={set} />
            <Field label="Birthday" name="birthday" form={form} editing={editing} onChange={set} />
            <Field label="Gender" name="gender" form={form} editing={editing} onChange={set} />
            {admin ? <Field label="Employment status" name="employment_status" form={form} editing={editing} onChange={set} /> : null}
          </section>
          <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4 shadow-[0_6px_20px_rgba(16,102,42,0.05)] transition hover:shadow-[0_10px_28px_rgba(16,102,42,0.08)]">
            <h2 className="mb-1 flex items-center gap-2 border-b border-[#eef6f0] pb-2 text-sm font-bold text-[#390A5D] before:h-4 before:w-1 before:rounded-full before:bg-gradient-to-b before:from-[#087A35] before:to-[#390A5D] before:content-['']">Personal</h2>
            <Field label="Blood group" name="blood_group" form={form} editing={editing} onChange={set} />
            <Field label="Father's name" name="father_name" form={form} editing={editing} onChange={set} />
            <Field label="Spouse name" name="spouse_name" form={form} editing={editing} onChange={set} />
            <Field label="Marital status" name="marital_status" form={form} editing={editing} onChange={set} />
            <Field label="Date of marriage" name="marriage_date" form={form} editing={editing} onChange={set} />
            <Field label="Nationality" name="nationality" form={form} editing={editing} onChange={set} />
            <Field label="Qualification" name="qualification" form={form} editing={editing} onChange={set} />
            <Field label="Institute" name="institute" form={form} editing={editing} onChange={set} />
            {staff ? <Field label="Aadhaar" name="aadhaar" form={form} editing={editing} onChange={set} /> : null}
            <Field label="Specially abled" name="specially_abled" form={form} editing={editing} onChange={set} />
          </section>
          <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4 shadow-[0_6px_20px_rgba(16,102,42,0.05)] transition hover:shadow-[0_10px_28px_rgba(16,102,42,0.08)]">
            <h2 className="mb-1 flex items-center gap-2 border-b border-[#eef6f0] pb-2 text-sm font-bold text-[#390A5D] before:h-4 before:w-1 before:rounded-full before:bg-gradient-to-b before:from-[#087A35] before:to-[#390A5D] before:content-['']">Emergency contact</h2>
            <Field label="Phone" name="emergency_phone" form={form} editing={editing} onChange={set} />
            <Field label="Contact person" name="emergency_person" form={form} editing={editing} onChange={set} />
            <Field label="Relation" name="emergency_relation" form={form} editing={editing} onChange={set} />
          </section>
          <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4 shadow-[0_6px_20px_rgba(16,102,42,0.05)] transition hover:shadow-[0_10px_28px_rgba(16,102,42,0.08)]">
            <h2 className="mb-1 flex items-center gap-2 border-b border-[#eef6f0] pb-2 text-sm font-bold text-[#390A5D] before:h-4 before:w-1 before:rounded-full before:bg-gradient-to-b before:from-[#087A35] before:to-[#390A5D] before:content-['']">Education</h2>
            {editing ? (
              <textarea value={form.education_lines} onChange={(event) => set("education_lines", event.target.value)} placeholder={"Course | College | Year | Percent"} className="mt-3 min-h-24 w-full rounded-xl border border-[#d8ecdd] p-3 text-sm" />
            ) : (
              <table className="mt-3 w-full text-sm">
                <thead className="bg-[#0D4F20] text-left text-white">
                  <tr><th className="px-2 py-1.5">Course</th><th className="px-2 py-1.5">College</th><th className="px-2 py-1.5">Year</th><th className="px-2 py-1.5">%</th></tr>
                </thead>
                <tbody>
                  {linesOf(form.education_lines).length === 0 ? (
                    <tr><td className="px-2 py-2 text-[#5c4d72]" colSpan={4}>—</td></tr>
                  ) : linesOf(form.education_lines).map((line) => {
                    const [course, college, year, percent] = line.split("|").map((part) => part.trim());
                    return <tr key={line} className="border-b border-[#f3f6f4]"><td className="px-2 py-1.5">{course || "—"}</td><td className="px-2 py-1.5">{college || "—"}</td><td className="px-2 py-1.5">{year || "—"}</td><td className="px-2 py-1.5">{percent || "—"}</td></tr>;
                  })}
                </tbody>
              </table>
            )}
          </section>
          <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4 shadow-[0_6px_20px_rgba(16,102,42,0.05)] transition hover:shadow-[0_10px_28px_rgba(16,102,42,0.08)] lg:col-span-2">
            <h2 className="mb-1 flex items-center gap-2 border-b border-[#eef6f0] pb-2 text-sm font-bold text-[#390A5D] before:h-4 before:w-1 before:rounded-full before:bg-gradient-to-b before:from-[#087A35] before:to-[#390A5D] before:content-['']">Languages</h2>
            {editing ? (
              <textarea value={form.language_lines} onChange={(event) => set("language_lines", event.target.value)} placeholder={"English | Fluent"} className="mt-3 min-h-20 w-full rounded-xl border border-[#d8ecdd] p-3 text-sm" />
            ) : (
              <table className="mt-3 w-full text-sm">
                <thead className="bg-[#0D4F20] text-left text-white">
                  <tr><th className="px-2 py-1.5">Language</th><th className="px-2 py-1.5">Level</th></tr>
                </thead>
                <tbody>
                  {linesOf(form.language_lines).length === 0 ? (
                    <tr><td className="px-2 py-2 text-[#5c4d72]" colSpan={2}>—</td></tr>
                  ) : linesOf(form.language_lines).map((line) => {
                    const [language, level] = line.split("|").map((part) => part.trim());
                    return <tr key={line} className="border-b border-[#f3f6f4]"><td className="px-2 py-1.5">{language || "—"}</td><td className="px-2 py-1.5">{level || "—"}</td></tr>;
                  })}
                </tbody>
              </table>
            )}
          </section>
        </div>
      ) : null}

      {tab === "Bank & Statutory" && staff ? (
        <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4 shadow-[0_6px_20px_rgba(16,102,42,0.05)] transition hover:shadow-[0_10px_28px_rgba(16,102,42,0.08)]">
          <h2 className="mb-1 flex items-center gap-2 border-b border-[#eef6f0] pb-2 text-sm font-bold text-[#390A5D] before:h-4 before:w-1 before:rounded-full before:bg-gradient-to-b before:from-[#087A35] before:to-[#390A5D] before:content-['']">Bank & statutory</h2>
          <Field label="Bank name" name="bank_name" form={form} editing={editing} onChange={set} />
          <Field label="Account number" name="account_number" form={form} editing={editing} onChange={set} />
          <Field label="IFSC" name="ifsc" form={form} editing={editing} onChange={set} />
          <Field label="PAN" name="pan" form={form} editing={editing} onChange={set} />
          <Field label="UAN" name="uan" form={form} editing={editing} onChange={set} />
        </section>
      ) : null}

      {tab === "Agent Details" && staff ? (
        <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4 shadow-[0_6px_20px_rgba(16,102,42,0.05)] transition hover:shadow-[0_10px_28px_rgba(16,102,42,0.08)]">
          <h2 className="mb-1 flex items-center gap-2 border-b border-[#eef6f0] pb-2 text-sm font-bold text-[#390A5D] before:h-4 before:w-1 before:rounded-full before:bg-gradient-to-b before:from-[#087A35] before:to-[#390A5D] before:content-['']">Agent details</h2>
          <Row label="Employee code" value={me.employee_code} />
          {admin ? <Field label="Agent code" name="agent_code" form={form} editing={editing} onChange={set} /> : <Row label="Agent code" value={shown(form.agent_code)} />}
          <Row label="Department" value={departmentLabel(me.department) || "—"} />
          <Row label="Designation" value={me.sales_title || "—"} />
        </section>
      ) : null}

      {tab === "Documents" ? (
        <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4 shadow-[0_6px_20px_rgba(16,102,42,0.05)] transition hover:shadow-[0_10px_28px_rgba(16,102,42,0.08)]">
          <h2 className="mb-1 flex items-center gap-2 border-b border-[#eef6f0] pb-2 text-sm font-bold text-[#390A5D] before:h-4 before:w-1 before:rounded-full before:bg-gradient-to-b before:from-[#087A35] before:to-[#390A5D] before:content-['']">Documents</h2>
          <p className="mt-3 text-sm text-[#5c4d72]">No documents on this profile yet.</p>
        </section>
      ) : null}

      {tab === "Visa" && staff ? (
        <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4 shadow-[0_6px_20px_rgba(16,102,42,0.05)] transition hover:shadow-[0_10px_28px_rgba(16,102,42,0.08)]">
          <h2 className="mb-1 flex items-center gap-2 border-b border-[#eef6f0] pb-2 text-sm font-bold text-[#390A5D] before:h-4 before:w-1 before:rounded-full before:bg-gradient-to-b before:from-[#087A35] before:to-[#390A5D] before:content-['']">Visa</h2>
          <Field label="Country" name="visa_country" form={form} editing={editing} onChange={set} />
          <Field label="Visa type" name="visa_type" form={form} editing={editing} onChange={set} />
          <Field label="Valid till" name="visa_expiry" form={form} editing={editing} onChange={set} />
        </section>
      ) : null}

      {photoOpen ? (
        <div className="fixed inset-0 z-50 grid place-items-center bg-[#0D4F20]/45 p-4">
          <div className="w-full max-w-lg overflow-hidden rounded-3xl bg-white shadow-[0_24px_60px_rgba(13,79,32,0.28)]">
            <div className="flex items-center justify-between bg-[#0D4F20] px-5 py-4 text-white">
              <h2 className="font-display text-lg font-bold">Update profile picture</h2>
              <button type="button" onClick={() => setPhotoOpen(false)} className="grid size-8 place-items-center rounded-full text-white hover:bg-white/10" aria-label="Close">✕</button>
            </div>
            <div className="max-h-[70vh] overflow-y-auto p-5">
              <label className="flex cursor-pointer flex-col items-center rounded-2xl border border-dashed border-[#10662A] bg-[#F4FBF6] px-4 py-6 text-center">
                <span className="text-sm font-semibold text-[#10662A]">Choose a photo</span>
                <span className="mt-1 text-xs text-[#5c4d72]">{photoFile ? photoFile.name : "JPG or PNG, square looks best"}</span>
                <input type="file" accept="image/*" onChange={(event) => setPhotoFile(event.target.files?.[0] || null)} className="mt-3 text-sm text-[#14281c]" />
              </label>
              <p className="mb-2 mt-4 text-xs font-semibold text-[#390A5D]">Or pick an icon</p>
              <div className="grid grid-cols-4 gap-2 sm:grid-cols-6">
                {["caller01", "caller02", "caller03", "caller04", "caller05", "caller06", "caller07", "caller08", "caller09", "caller10", "caller11", "caller12"].map((name) => (
                  <button key={name} type="button" disabled={saving} onClick={() => void pickIcon(name)} className="overflow-hidden rounded-xl bg-white ring-1 ring-[#d8ecdd] hover:ring-2 hover:ring-[#10662A] disabled:opacity-50">
                    <img src={`/profile-avatars/${name}.jpg`} alt="" className="aspect-square w-full object-cover" />
                  </button>
                ))}
              </div>
              <div className="mt-5 flex justify-end gap-2">
                {form.photo ? (
                  <button type="button" disabled={saving} onClick={() => void savePhoto(null)} className="mr-auto h-10 rounded-full border border-[#d8ecdd] px-5 text-sm font-semibold text-[#390A5D] disabled:opacity-60">Remove</button>
                ) : null}
                <button type="button" onClick={() => setPhotoOpen(false)} className="h-10 rounded-full border border-[#10662A] bg-white px-5 text-sm font-semibold text-[#10662A]">Close</button>
                <button type="button" onClick={() => void uploadPhoto()} disabled={!photoFile || saving} className="h-10 rounded-full bg-[#10662A] px-5 text-sm font-semibold text-white disabled:opacity-60">
                  {saving ? "Uploading…" : "Upload"}
                </button>
              </div>
            </div>
          </div>
        </div>
      ) : null}

      {tab === "My team" && showTeam ? (
        <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4 shadow-[0_6px_20px_rgba(16,102,42,0.05)] transition hover:shadow-[0_10px_28px_rgba(16,102,42,0.08)]">
          <div className="flex items-center gap-2 font-semibold text-[#390A5D]">
            <Users className="size-4 text-[#10662A]" /> My team
          </div>
          {desk.team.length === 0 ? (
            <p className="mt-3 text-sm text-[#5c4d72]">Nobody reports to you yet.</p>
          ) : (
            <ul className="mt-3">
              {desk.team.map((node) => (
                <TeamBranch key={node.id} node={node} />
              ))}
            </ul>
          )}
        </section>
      ) : null}
    </div>
  );
}
