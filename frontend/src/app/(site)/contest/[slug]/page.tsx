import { Suspense } from "react";
import type { Metadata } from "next";
import ContestOverview from "@/components/contest/ContestOverview";
import styles from "../cosplay/page.module.css";

/*
 * Админаас нэмсэн бусад тэмцээний (карт тоглоом, дуу гэх мэт) удирдамжийн хуудас: /contest/<URL нэр>.
 * Косплей тэмцээн өөрийн /contest/cosplay хуудастай (бүртгэлийн дэд хуудсуудтай).
 */
export const metadata: Metadata = {
  title: "Тэмцээн | Cosplay X-Mas with Tsakhirmaa",
};

async function Overview({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  return <ContestOverview slug={slug} />;
}

export default function ContestPage({ params }: { params: Promise<{ slug: string }> }) {
  return (
    <main className={`container ${styles.page}`}>
      <Suspense>
        <Overview params={params} />
      </Suspense>
    </main>
  );
}
