import BusinessPage from "@/components/business/BusinessPage";

/** The online build needs to know every business's page in advance; website.py passes them in. */
export function generateStaticParams() {
  return (process.env.BUSINESS_IDS ?? "").split(",").filter(Boolean).map((business) => ({ business }));
}

export default function Page() {
  return <BusinessPage />;
}
