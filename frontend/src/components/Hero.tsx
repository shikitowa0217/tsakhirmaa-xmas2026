import { getImageProps } from "next/image";
import T from "@/components/T";
import { COPYRIGHT, COPYRIGHT_EN, EVENT_NAME, img } from "@/lib/event";
import { getEvent } from "@/lib/eventServer";
import HeroInfo from "./HeroInfo";
import styles from "./Hero.module.css";

/** Эхний дэлгэц — зураг + Цахирмаа лого + Cosplay X-Mas лого + огноо/байршил + copyright нийлээд нэг постер болно. */
export default async function Hero() {
  const event = await getEvent();
  const common = { alt: "", priority: true, quality: 85 };
  const {
    props: { srcSet: desktop },
  } = getImageProps({
    ...common,
    src: img("blue_background_v2_1920x1080.jpg"),
    width: 1920,
    height: 1080,
    sizes: "(min-width: 1430px) 1400px, 100vw",
  });
  const {
    props: { srcSet: mobile, ...rest },
  } = getImageProps({
    ...common,
    src: img("blue_background_v2_1080x1080.jpg"),
    width: 1080,
    height: 1080,
    sizes: "100vw",
  });

  return (
    <section className={styles.hero}>
      <div className={styles.poster}>
        <picture>
          <source media="(min-width: 768px)" srcSet={desktop} />
          <img {...rest} srcSet={mobile} className={styles.image} alt="" />
        </picture>

        {/* Постер шиг босоо дараалал: Цахирмаа лого → Cosplay X-Mas лого → огноо ✦ байршил */}
        <div className={styles.overlay}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={img("tsahirmaa-logo-white.webp")} alt="Цахирмаа" className={styles.badge} width={600} height={691} />

          <h1 className={styles.title}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={img("cosplay-xmas-full-logo-white.webp")} alt={EVENT_NAME} className={styles.text} width={1600} height={483} />
          </h1>

          <HeroInfo event={event} />
        </div>

        <p className={styles.copyright}><T mn={COPYRIGHT} en={COPYRIGHT_EN} /></p>
      </div>
    </section>
  );
}
