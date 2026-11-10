import EventIntro from "@/components/EventIntro";
import Hero from "@/components/Hero";
import FaqSection from "@/components/landing/FaqSection";
import ProgramSection from "@/components/landing/ProgramSection";
import Separator from "@/components/landing/Separator";
import VenueSection from "@/components/landing/VenueSection";

export default function Home() {
  return (
    <main>
      <Hero />
      <EventIntro />
      <Separator />
      <ProgramSection />
      <Separator />
      <VenueSection />
      <Separator />
      <FaqSection />
    </main>
  );
}
