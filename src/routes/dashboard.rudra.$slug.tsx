import { createFileRoute, notFound } from "@tanstack/react-router";
import { RudraModulePlaceholder } from "@/components/rudra/RudraModulePlaceholder";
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
  return <RudraModulePlaceholder module={module} />;
}
