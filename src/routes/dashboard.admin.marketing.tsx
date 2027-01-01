import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Loader2 } from "lucide-react";
import { request } from "@/lib/python-api";

export const Route = createFileRoute("/dashboard/admin/marketing")({
  head: () => ({ meta: [{ title: "Admin Marketing — RupeeOne" }] }),
  component: AdminMarketingPage,
});

type Asset = {
  id: string;
  kind: string;
  title: string;
  product: string;
  body: string;
  file_url: string;
  approved: boolean;
};

type Course = { slug: string; title: string; tagline: string; published: boolean };
type Product = { id: string; name: string; benefits: string[]; risks: string[]; published: boolean };
type Announcement = { id: string; title: string; body: string; audience: string; published: boolean };

function AdminMarketingPage() {
  const [loading, setLoading] = useState(true);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [courses, setCourses] = useState<Course[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [announcements, setAnnouncements] = useState<Announcement[]>([]);
  const [kind, setKind] = useState("brochure");
  const [title, setTitle] = useState("");
  const [product, setProduct] = useState("lap");
  const [body, setBody] = useState("");
  const [selectedAsset, setSelectedAsset] = useState("");
  const [approved, setApproved] = useState(false);
  const [courseSlug, setCourseSlug] = useState("");
  const [courseTitle, setCourseTitle] = useState("");
  const [courseTagline, setCourseTagline] = useState("");
  const [coursePublished, setCoursePublished] = useState(true);
  const [productSlug, setProductSlug] = useState("lap");
  const [productName, setProductName] = useState("");
  const [productPublished, setProductPublished] = useState(true);
  const [noticeTitle, setNoticeTitle] = useState("");
  const [noticeBody, setNoticeBody] = useState("");
  const [audience, setAudience] = useState("all");
  const [noticePublished, setNoticePublished] = useState(true);

  async function reload() {
    const [assetData, courseData, productData, noticeData] = await Promise.all([
      request<{ items: Asset[] }>("/api/marketing/assets"),
      request<{ items: Course[] }>("/api/learn/admin/courses"),
      request<{ items: Product[] }>("/api/catalogue/products"),
      request<{ items: Announcement[] }>("/api/announcements"),
    ]);
    setAssets(assetData.items);
    setCourses(courseData.items);
    setProducts(productData.items);
    setAnnouncements(noticeData.items);
  }

  useEffect(() => {
    reload()
      .catch((error) => toast.error(error instanceof Error ? error.message : "Could not load content desk"))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="py-16 grid place-items-center">
        <Loader2 className="size-5 animate-spin text-[#10662A]" />
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h2 className="font-display text-lg font-bold text-[#390A5D]">Mobile content desk</h2>
        <p className="text-xs text-[#5c4d72]">
          Publish approved marketing, academy courses, customer products and announcements. The mobile apps retrieve these through the same CRM APIs.
        </p>
      </div>

      <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4 space-y-3">
        <h3 className="font-semibold text-[#390A5D]">Marketing assets</h3>
        <select className="w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="brochure">Brochure</option>
          <option value="poster">Poster</option>
          <option value="video">Video</option>
          <option value="creative">Creative</option>
          <option value="whatsapp">WhatsApp</option>
        </select>
        <input className="w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" placeholder="Title" value={title} onChange={(e) => setTitle(e.target.value)} />
        <input className="w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" placeholder="Product" value={product} onChange={(e) => setProduct(e.target.value)} />
        <textarea className="w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" placeholder="Approved copy" value={body} onChange={(e) => setBody(e.target.value)} />
        <label className="flex items-center gap-2 text-sm text-[#5c4d72]">
          <input type="checkbox" checked={approved} onChange={(e) => setApproved(e.target.checked)} />
          Approved for partner and employee apps
        </label>
        <button
          type="button"
          className="rounded-xl bg-[#10662A] text-white px-4 py-2 text-sm font-semibold"
          onClick={async () => {
            try {
              const payload = { kind, title, product, body, file_url: "", approved };
              if (selectedAsset) {
                await request(`/api/marketing/assets/${selectedAsset}`, { method: "PUT", body: JSON.stringify(payload) });
              } else {
                await request("/api/marketing/assets", { method: "POST", body: JSON.stringify(payload) });
              }
              setSelectedAsset("");
              setTitle("");
              setBody("");
              await reload();
              toast.success("Marketing asset saved");
            } catch (error) {
              toast.error(error instanceof Error ? error.message : "Could not save asset");
            }
          }}
        >
          Save marketing asset
        </button>
        <ul className="space-y-2">
          {assets.map((row) => (
            <li key={row.id}>
              <button
                type="button"
                className="w-full rounded-xl border border-[#d8ecdd] px-4 py-3 text-left"
                onClick={() => {
                  setSelectedAsset(row.id);
                  setKind(row.kind);
                  setTitle(row.title);
                  setProduct(row.product);
                  setBody(row.body);
                  setApproved(row.approved);
                }}
              >
                <div className="font-semibold text-[#390A5D]">{row.title}</div>
                <div className="text-xs text-[#5c4d72]">
                  {row.kind} · {row.approved ? "approved" : "draft"}
                </div>
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4 space-y-3">
        <h3 className="font-semibold text-[#390A5D]">Academy courses</h3>
        <input className="w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" placeholder="Course title" value={courseTitle} onChange={(e) => setCourseTitle(e.target.value)} />
        <textarea className="w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" placeholder="Tagline" value={courseTagline} onChange={(e) => setCourseTagline(e.target.value)} />
        <label className="flex items-center gap-2 text-sm text-[#5c4d72]">
          <input type="checkbox" checked={coursePublished} onChange={(e) => setCoursePublished(e.target.checked)} />
          Published to partner and employee apps
        </label>
        <button
          type="button"
          className="rounded-xl bg-[#10662A] text-white px-4 py-2 text-sm font-semibold"
          onClick={async () => {
            if (!courseSlug) return;
            try {
              await request(`/api/learn/admin/courses/${courseSlug}`, {
                method: "PUT",
                body: JSON.stringify({ title: courseTitle, tagline: courseTagline, published: coursePublished }),
              });
              await reload();
              toast.success("Course updated");
            } catch (error) {
              toast.error(error instanceof Error ? error.message : "Could not update course");
            }
          }}
        >
          Save course
        </button>
        <ul className="space-y-2">
          {courses.map((row) => (
            <li key={row.slug}>
              <button
                type="button"
                className="w-full rounded-xl border border-[#d8ecdd] px-4 py-3 text-left"
                onClick={() => {
                  setCourseSlug(row.slug);
                  setCourseTitle(row.title);
                  setCourseTagline(row.tagline);
                  setCoursePublished(row.published);
                }}
              >
                <div className="font-semibold text-[#390A5D]">{row.title}</div>
                <div className="text-xs text-[#5c4d72]">{row.published ? "published" : "hidden"}</div>
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4 space-y-3">
        <h3 className="font-semibold text-[#390A5D]">Customer products</h3>
        <input className="w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" value={productName} onChange={(e) => setProductName(e.target.value)} />
        <label className="flex items-center gap-2 text-sm text-[#5c4d72]">
          <input type="checkbox" checked={productPublished} onChange={(e) => setProductPublished(e.target.checked)} />
          Published to the customer app
        </label>
        <button
          type="button"
          className="rounded-xl bg-[#10662A] text-white px-4 py-2 text-sm font-semibold"
          onClick={async () => {
            try {
              await request(`/api/catalogue/products/${productSlug}`, {
                method: "PUT",
                body: JSON.stringify({ name: productName, published: productPublished }),
              });
              await reload();
              toast.success("Product updated");
            } catch (error) {
              toast.error(error instanceof Error ? error.message : "Could not update product");
            }
          }}
        >
          Save product
        </button>
        <ul className="space-y-2">
          {products.map((row) => (
            <li key={row.id}>
              <button
                type="button"
                className="w-full rounded-xl border border-[#d8ecdd] px-4 py-3 text-left"
                onClick={() => {
                  setProductSlug(row.id);
                  setProductName(row.name);
                  setProductPublished(row.published);
                }}
              >
                <div className="font-semibold text-[#390A5D]">{row.name}</div>
                <div className="text-xs text-[#5c4d72]">{row.published ? "published" : "hidden"}</div>
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section className="rounded-2xl border border-[#d8ecdd] bg-white p-4 space-y-3">
        <h3 className="font-semibold text-[#390A5D]">Announcements</h3>
        <input className="w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" placeholder="Title" value={noticeTitle} onChange={(e) => setNoticeTitle(e.target.value)} />
        <textarea className="w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" placeholder="Notice" value={noticeBody} onChange={(e) => setNoticeBody(e.target.value)} />
        <select className="w-full rounded-lg border border-[#d8ecdd] px-3 py-2 text-sm" value={audience} onChange={(e) => setAudience(e.target.value)}>
          <option value="all">All apps</option>
          <option value="partner">Partners</option>
          <option value="employee">Employees</option>
          <option value="customer">Customers</option>
        </select>
        <label className="flex items-center gap-2 text-sm text-[#5c4d72]">
          <input type="checkbox" checked={noticePublished} onChange={(e) => setNoticePublished(e.target.checked)} />
          Published
        </label>
        <button
          type="button"
          className="rounded-xl bg-[#10662A] text-white px-4 py-2 text-sm font-semibold"
          onClick={async () => {
            try {
              await request("/api/announcements", {
                method: "POST",
                body: JSON.stringify({ title: noticeTitle, body: noticeBody, audience, published: noticePublished }),
              });
              setNoticeTitle("");
              setNoticeBody("");
              await reload();
              toast.success("Announcement saved");
            } catch (error) {
              toast.error(error instanceof Error ? error.message : "Could not save announcement");
            }
          }}
        >
          Publish announcement
        </button>
        <ul className="space-y-2">
          {announcements.map((row) => (
            <li key={row.id} className="rounded-xl border border-[#d8ecdd] px-4 py-3">
              <div className="font-semibold text-[#390A5D]">{row.title}</div>
              <div className="text-xs text-[#5c4d72]">
                {row.audience} · {row.published ? "published" : "draft"}
              </div>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
