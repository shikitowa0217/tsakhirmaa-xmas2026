import { getImageProps } from "next/image";
import { COPYRIGHT, EVENT, img } from "@/lib/event";
import styles from "./Hero.module.css";

/** Эхний дэлгэц — зураг + лого + текст + copyright нийлээд нэг постер болно. */
export default function Hero() {
  const common = { alt: "", priority: true, quality: 85 };
  const {
    props: { srcSet: desktop },
  } = getImageProps({
    ...common,
    src: img("cosplay_xmas_wide_clean.jpg"),
    width: 1920,
    height: 1080,
    sizes: "(min-width: 1430px) 1400px, 100vw",
  });
  const {
    props: { srcSet: mobile, ...rest },
  } = getImageProps({
    ...common,
    src: img("cosplay_xmas_square_clean.jpg"),
    width: 1080,
    height: 1080,
    sizes: "100vw",
  });

  return (
    <section className={`container ${styles.hero}`}>
      <div className={styles.poster}>
        <picture>
          <source media="(min-width: 768px)" srcSet={desktop} />
          <img {...rest} srcSet={mobile} className={styles.image} alt="" />
        </picture>

        <div className={styles.overlay}>
          <h1 className={styles.title}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={img("badge.svg")} alt="" className={styles.badge} width={200} height={200} />
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={img("cosplay-xmas-text.png")} alt={EVENT.name} className={styles.text} width={1912} height={515} />
          </h1>
        </div>

        <p className={styles.copyright}>{COPYRIGHT}</p>
      </div>
    </section>
  );
}
