import type { Metadata, Viewport } from "next";
import { Montserrat } from "next/font/google";
import AuthModal from "@/components/auth/AuthModal";
import LangSync from "@/components/LangSync";
import { AuthProvider } from "@/lib/auth";
import { BASE_PATH, EVENT_NAME, SITE_URL, type EventInfo } from "@/lib/event";
import { getEvent } from "@/lib/eventServer";
import { LANG_SCRIPT } from "@/lib/langScript";
import { OPEN_GRAPH } from "@/lib/openGraph";
import "./globals.css";

// Сайт даяар нэг л фонт.
const font = Montserrat({
  subsets: ["latin", "cyrillic"],
  variable: "--font-body",
});

/** Огноо нь админаас, газар нь VENUE-ээс — текстэд давхар бичвэл хуучирдаг. */
const describeEvent = ({ dateTBA, dateLong, venue }: EventInfo) =>
  `${EVENT_NAME} — анимэ, поп соёл, косплейн зул сарын өдөрлөг. ${dateTBA ? venue : `${dateLong}, ${venue}`}.`;

export async function generateMetadata(): Promise<Metadata> {
  const description = describeEvent(await getEvent());
  return {
    metadataBase: new URL(`${SITE_URL}${BASE_PATH}/`),
    title: EVENT_NAME,
    description,
    // "./" — тухайн хуудасны өөрийнх нь хаяг.
    openGraph: { ...OPEN_GRAPH, url: "./" },
  };
}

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
