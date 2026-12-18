import Image from "next/image";
import small from "./logo-small.webp";
import large from "./logo.webp";

/** Tsakhirmaa Cup-ийн лого (тунгалаг дэвсгэртэй). small нь толгой хэсэгт. */
export default function Logo({ size = "large" }: { size?: "large" | "small" }) {
  return (
    <Image src={size === "small" ? small : large} alt="Tsakhirmaa Cup, One Piece Card Game" unoptimized loading="eager" />
  );
}
