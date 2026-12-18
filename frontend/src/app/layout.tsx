import type { Metadata, Viewport } from "next";
import { Montserrat } from "next/font/google";
import AuthModal from "@/components/auth/AuthModal";
import LangSync from "@/components/LangSync";
import { AuthProvider } from "@/lib/auth";
import { BASE_PATH, SITE_URL } from "@/lib/event";
import { LANG_SCRIPT } from "@/lib/langScript";
import "./globals.css";

// Сайт даяар нэг л фонт.
const font = Montserrat({
  subsets: ["latin", "cyrillic"],
  variable: "--font-body",
});

export const metadata: Metadata = {
  metadataBase: new URL(`${SITE_URL}${BASE_PATH}/`),
  title: "Cosplay X-Mas with Tsakhirmaa",
  description: "Cosplay X-Mas with Tsakhirmaa — анимэ, поп соёл, косплейн зул сарын өдөрлөг. 2027 оны 1 сарын 17, МҮЭ-ийн соёлын төв ордон.",
};

export const viewport: Viewport = {
  themeColor: "#021d45",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // LANG_SCRIPT нь lang, data-lang-pending-ийг hydrate-ээс өмнө өөрчилдөг.
    <html lang="mn" className={font.variable} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: LANG_SCRIPT }} />
      </head>
      <body>
        <LangSync />
        <AuthProvider>
          {children}
          <AuthModal />
        </AuthProvider>
      </body>
    </html>
  );
}
