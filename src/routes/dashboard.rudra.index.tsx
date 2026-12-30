import { createFileRoute } from "@tanstack/react-router";
import { RudraOverview } from "@/components/rudra/RudraOverview";

export const Route = createFileRoute("/dashboard/rudra/")({
  component: RudraOverview,
});
