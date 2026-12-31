import { createFileRoute, Navigate } from "@tanstack/react-router";

export const Route = createFileRoute("/dashboard/hrms/billing")({
  head: () => ({ meta: [{ title: "HRMS Billing — RupeeOne" }] }),
  component: () => <Navigate to="/dashboard/billing" />,
});
