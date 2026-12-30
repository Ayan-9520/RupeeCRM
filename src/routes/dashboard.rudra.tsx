import { createFileRoute, Outlet } from "@tanstack/react-router";
import { RudraShell } from "@/components/rudra/RudraShell";

export const Route = createFileRoute("/dashboard/rudra")({
  head: () => ({ meta: [{ title: "RUDRA AI — RupeeOne" }] }),
  component: RudraLayout,
});

function RudraLayout() {
  return (
    <RudraShell>
      <Outlet />
    </RudraShell>
  );
}
