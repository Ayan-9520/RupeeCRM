import { createFileRoute, notFound } from "@tanstack/react-router";
import { RudraAnalytics } from "@/components/rudra/RudraAnalytics";
import { RudraApprovals } from "@/components/rudra/RudraApprovals";
import { RudraModulePlaceholder } from "@/components/rudra/RudraModulePlaceholder";
import { RudraSettings } from "@/components/rudra/RudraSettings";
import { rudraModuleBySlug } from "@/lib/rudra";

export const Route = createFileRoute("/dashboard/rudra/$slug")({
  loader: ({ params }) => {
    const module = rudraModuleBySlug(params.slug);
    if (!module || module.id === "overview") throw notFound();
    return { module };
  },
  head: ({ loaderData }) => ({
    meta: [{ title: loaderData?.module ? `${loaderData.module.title} — RUDRA AI` : "RUDRA AI — RupeeOne" }],
  }),
  component: RudraModulePage,
});

function RudraModulePage() {
  const { module } = Route.useLoaderData();
  if (module.id === "approvals") return <RudraApprovals />;
  if (module.id === "settings") return <RudraSettings />;
  if (module.id === "analytics") return <RudraAnalytics />;
  return <RudraModulePlaceholder module={module} />;
}
