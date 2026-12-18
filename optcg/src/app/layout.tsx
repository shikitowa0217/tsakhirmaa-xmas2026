import type { Metadata, Viewport } from "next";
import { Fira_Sans, Fira_Sans_Extra_Condensed } from "next/font/google";
import AuthModal from "@/components/AuthModal";
import LangSync from "@/components/LangSync";
import { AuthProvider } from "@/lib/auth";
import { LANG_SCRIPT } from "@/lib/langScript";
import "./globals.css";

// Нэг гэр бүлийн хоёр өргөн: гарчиг, тоо — шахмал; бичвэр — энгийн. Ө, Ү үсэгтэй.
const body = Fira_Sans({ weight: ["400", "700"], subsets: ["latin", "cyrillic", "cyrillic-ext"], variable: "--font-body" });
const display = Fira_Sans_Extra_Condensed({ weight: ["800", "900"], subsets: ["latin", "cyrillic", "cyrillic-ext"], variable: "--font-display" });

export const metadata: Metadata = {
  metadataBase: new URL("https://tsahirmaa-haru.com/optcg/"),
  title: "Tsakhirmaa Cup | One Piece Card Game",
  description: "Tsakhirmaa Cup: One Piece Card Game-ийн тэмцээн. Бүртгүүлж, суудлаа баталгаажуулаарай.",
};

export const viewport: Viewport = { themeColor: "#ffc81e" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    // LANG_SCRIPT нь lang, data-lang-pending-ийг hydrate-ээс өмнө өөрчилдөг.
    <html lang="mn" className={`${body.variable} ${display.variable}`} suppressHydrationWarning>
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
