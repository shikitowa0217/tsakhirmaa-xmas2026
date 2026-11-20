import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Тэмцээний бүртгэл | Cosplay X-Mas with Tsakhirmaa",
  robots: { index: false, follow: false },
};

export default function DeskLayout({ children }: LayoutProps<"/desk">) {
  return children;
}
