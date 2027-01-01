import { request, requestBlob } from "@/lib/python-api";

export type AttStatus = "P" | "A" | "L" | "";

export type HrmsStaff = {
  id: string;
  full_name: string;
  email: string;
  role: string;
  department?: string | null;
};

export type LeaveRow = {
  id: string;
  user_id: string;
  name: string;
  from: string;
  to: string;
  reason: string;
  status: "pending" | "approved" | "rejected";
  created_at: string;
};

export type PayslipRow = {
  id: string;
  user_id: string;
  name: string;
  month: string;
  basic: number;
  allowances: number;
  deductions: number;
  net: number;
  created_at: string;
};

export function monthKey(d = new Date()) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

export async function listHrmsStaff(): Promise<HrmsStaff[]> {
  const data = await request<{ items: HrmsStaff[] }>("/api/hrms/staff");
  return data.items;
}

export async function loadAttendance(month: string): Promise<Record<string, Record<string, AttStatus>>> {
  const data = await request<{ grid: Record<string, Record<string, AttStatus>> }>(`/api/hrms/attendance?month=${month}`);
  return data.grid || {};
}

export async function saveAttendanceCell(userId: string, day: string, status: AttStatus): Promise<void> {
  await request("/api/hrms/attendance", {
    method: "PUT",
    body: JSON.stringify({ user_id: userId, day, status }),
  });
}

export async function loadLeaves(): Promise<LeaveRow[]> {
  const data = await request<{ items: LeaveRow[] }>("/api/hrms/leaves");
  return data.items;
}

export async function createLeave(body: { user_id?: string; start_on: string; end_on: string; reason: string }): Promise<LeaveRow> {
  return request("/api/hrms/leaves", { method: "POST", body: JSON.stringify(body) });
}

export async function reviewLeave(id: string, status: "approved" | "rejected"): Promise<LeaveRow> {
  return request(`/api/hrms/leaves/${id}/review`, { method: "POST", body: JSON.stringify({ status }) });
}

export async function loadPayslips(): Promise<PayslipRow[]> {
  const data = await request<{ items: PayslipRow[] }>("/api/hrms/payslips");
  return data.items;
}

export async function createPayslip(body: {
  user_id: string;
  month: string;
  basic: number;
  allowances: number;
  deductions: number;
}): Promise<PayslipRow> {
  return request("/api/hrms/payslips", { method: "POST", body: JSON.stringify(body) });
}

export async function downloadPayslipPdf(id: string): Promise<Blob> {
  return requestBlob(`/api/hrms/payslips/${id}/pdf`);
}
