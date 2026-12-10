import { Suspense } from "react";
import Background from "@/components/Background";
import Footer from "@/components/Footer";
import Header from "@/components/Header";
import LiveUpdates from "@/components/LiveUpdates";
import Snowfall from "@/components/Snowfall";
import TicketBanner from "@/components/TicketBanner";
import { getEvent } from "@/lib/eventServer";

export default async function SiteLayout({ children }: LayoutProps<"/">) {
  const event = await getEvent();
  return (
    <>
      <Background />
      <Snowfall />
      <Header event={event} />
      {children}
      <Footer event={event} />
      {/* usePathname() ашигладаг тул динамик замуудад (жишээ нь /contest/[slug]) prerender-ийг хаахгүйн тулд */}
      <Suspense>
        <TicketBanner />
      </Suspense>
      <Suspense>
        <LiveUpdates />
      </Suspense>
    </>
  );
}
