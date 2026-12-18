import type { Metadata } from "next";

import { DiseaseContent } from "./disease-content";

export const metadata: Metadata = {
  title: "Disease explorer",
  robots: { index: false, follow: false },
};

export default async function DiseasePage({
  searchParams,
}: {
  searchParams: Promise<{ q?: string | string[] }>;
}) {
  const params = await searchParams;
  const query = Array.isArray(params.q) ? params.q[0] : params.q;

  return <DiseaseContent initialQuery={query} />;
}
