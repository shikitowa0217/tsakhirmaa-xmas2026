import Background from "@/components/Background";
import Footer from "@/components/Footer";
import Header from "@/components/Header";
import Snowfall from "@/components/Snowfall";

export default function SiteLayout({ children }: LayoutProps<"/">) {
  return (
    <>
      <Background />
      <Snowfall />
      <Header />
      {children}
      <Footer />
    </>
  );
}
