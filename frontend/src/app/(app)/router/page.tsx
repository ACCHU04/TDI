import type { Metadata } from "next";

import { RouterContent } from "./router-content";

export const metadata: Metadata = {
  title: "Evidence router",
  robots: { index: false, follow: false },
};

export default function RouterPage() {
  return <RouterContent />;
}
