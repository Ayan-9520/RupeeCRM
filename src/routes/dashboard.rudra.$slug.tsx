import { createFileRoute, notFound } from "@tanstack/react-router";
import { RudraAnalytics } from "@/components/rudra/RudraAnalytics";
import { RudraApprovals } from "@/components/rudra/RudraApprovals";
import { RudraCampaigns } from "@/components/rudra/RudraCampaigns";
import { RudraConversations } from "@/components/rudra/RudraConversations";
import { RudraDirect } from "@/components/rudra/RudraDirect";
import { RudraDocuments } from "@/components/rudra/RudraDocuments";
import { RudraDsa } from "@/components/rudra/RudraDsa";
import { RudraEligibility } from "@/components/rudra/RudraEligibility";
import { RudraOnboarding } from "@/components/rudra/RudraOnboarding";
import { RudraTelecalling } from "@/components/rudra/RudraTelecalling";
import { RudraKnowledge } from "@/components/rudra/RudraKnowledge";
import { RudraLeads } from "@/components/rudra/RudraLeads";
import { RudraLenders } from "@/components/rudra/RudraLenders";
import { RudraMarketing } from "@/components/rudra/RudraMarketing";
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
  if (module.id === "campaigns") return <RudraCampaigns />;
  if (module.id === "marketing") return <RudraMarketing />;
  if (module.id === "leads") return <RudraLeads />;
  if (module.id === "knowledge") return <RudraKnowledge />;
  if (module.id === "conversations") return <RudraConversations />;
  if (module.id === "eligibility") return <RudraEligibility />;
  if (module.id === "documents") return <RudraDocuments />;
  if (module.id === "lenders") return <RudraLenders />;
  if (module.id === "direct-business") return <RudraDirect />;
  if (module.id === "telecalling") return <RudraTelecalling />;
  if (module.id === "partner-growth") return <RudraDsa />;
  if (module.id === "onboarding") return <RudraOnboarding />;
  return <RudraModulePlaceholder module={module} />;
}
