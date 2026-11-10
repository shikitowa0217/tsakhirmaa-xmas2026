import styles from "./Background.module.css";

/** Бүх хуудсанд харагдах бүдгэрүүлсэн, бараан сүүдэртэй дэвсгэр. */
export default function Background() {
  return (
    <div className={styles.root} aria-hidden="true">
      <div className={styles.image} />
      <div className={styles.shade} />
    </div>
  );
}
