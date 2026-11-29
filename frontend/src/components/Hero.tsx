import { getImageProps } from "next/image";
import { COPYRIGHT, EVENT_NAME, img } from "@/lib/event";
import { getEvent } from "@/lib/eventServer";
import HeroInfo from "./HeroInfo";
import styles from "./Hero.module.css";

/** Эхний дэлгэц — зураг + лого + огноо/байршил + copyright нийлээд нэг постер болно. */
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

        <div className={styles.overlay}>
          {/* Цахирмаагийн шинэ жилийн лого */}
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={img("badge.svg")} alt="" className={styles.badge} width={270} height={270} />

          {/* Cosplay X-Mas лого | огноо·байршил·хаяг */}
          <div className={styles.row}>
            <h1 className={styles.title}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={img("cosplay-xmas-full-logo-white.webp")} alt={EVENT_NAME} className={styles.text} width={1600} height={483} />
            </h1>
            <span className={styles.divider} aria-hidden="true" />
            <HeroInfo event={event} />
          </div>
        </div>

        <p className={styles.copyright}>{COPYRIGHT}</p>
      </div>
    </section>
  );
}
