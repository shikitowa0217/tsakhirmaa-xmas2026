import type { Metadata, Viewport } from "next";
import { Montserrat } from "next/font/google";
import AuthModal from "@/components/auth/AuthModal";
import { AuthProvider } from "@/lib/auth";
import "./globals.css";

// Сайт даяар нэг л фонт.
const font = Montserrat({
  subsets: ["latin", "cyrillic"],
  variable: "--font-body",
});

export const metadata: Metadata = {
  title: "Cosplay X-Mas with Tsakhirmaa",
  description: "Cosplay X-Mas with Tsakhirmaa — анимэ, поп соёл, косплэйн зул сарын өдөрлөг. 2027 оны 1 сарын 17. Байршил тун удахгүй.",
};

export const viewport: Viewport = {
  themeColor: "#021d45",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="mn" className={font.variable}>
      <body>
        <AuthProvider>
          {children}
          <AuthModal />
        </AuthProvider>
      </body>
    </html>
  );
}
