import Image from "next/image";
import card1 from "./cards/card1.webp";
import card2 from "./cards/card2.webp";
import s from "./FloatingCards.module.css";

/**
 * Бүртгэлийн хэсгийн хоёр талд хөвөх картууд (зөвхөн чимэглэл).
 * Картаа солихдоо cards/card1.webp, card2.webp файлыг ижил нэрээр дарж хуулна: босоо, налуугүй, 5:7 орчим харьцаатай.
 */
export default function FloatingCards() {
  return (
    <div className={s.cards} aria-hidden="true">
      {[card1, card2].map((card, i) => (
        <div key={card.src} className={`${s.card} ${i === 0 ? s.left : s.right}`}>
          <Image src={card} alt="" unoptimized className={s.face} />
        </div>
      ))}
    </div>
  );
}
