import type { Metadata } from "next";

import { CandidatesContent } from "./candidates-content";

export const metadata: Metadata = {
  title: "Candidate triage",
  robots: { index: false, follow: false },
};

export default function CandidatesPage() {
  return <CandidatesContent />;
}
