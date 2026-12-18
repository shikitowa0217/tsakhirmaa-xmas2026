"use client";

import { useCallback, useEffect, useState } from "react";
import { api, type Info, type Prize } from "@/lib/api";
import { dateTime, money } from "@/lib/format";
import { useLang, type Lang } from "@/lib/lang";
import Header from "./Header";
import Logo from "./Logo";
import Register from "./Register";
import s from "./Site.module.css";

/** Тэмцээний газар — админы тохиргооноос биш, энд тогтмол. */
const VENUE = { mn: "Улаанбаатар Театр", en: "Ulaanbaatar Theater", map: "https://maps.google.com/?cid=7906052956802146936" };

const WEEKDAYS_MN = ["Ням", "Даваа", "Мягмар", "Лхагва", "Пүрэв", "Баасан", "Бямба"];

function longDate(date: string, lang: Lang) {
  const d = new Date(`${date}T00:00:00Z`);
  return lang === "en"
    ? new Intl.DateTimeFormat("en-US", { dateStyle: "full", timeZone: "UTC" }).format(d)
    : `${d.getUTCFullYear()} оны ${d.getUTCMonth() + 1} сарын ${d.getUTCDate()}, ${WEEKDAYS_MN[d.getUTCDay()]}`;
}

export default function Site() {
  const { lang, t } = useLang();
  const [info, setInfo] = useState<Info | null>(null);
  const [failed, setFailed] = useState(false);

  const load = useCallback(
    () => api<Info>("/optcg/").then(setInfo).catch(() => setFailed(true)),
    [],
  );
  useEffect(() => {
    void load();
  }, [load]);

  const soon = t("Тун удахгүй", "Coming soon");
  const left = info?.max_players ? Math.max(0, info.max_players - info.registered) : null;

  return (
    <>
      <Header />
      <main>
        <section className={s.hero}>
          <div className={s.heroText}>
            <h1>
              <Logo />
            </h1>
            <p className={s.when}>
              {info && (
                <>
                  <strong>{info.date ? longDate(info.date, lang) : soon}</strong>
                  <a href={VENUE.map} target="_blank" rel="noreferrer">{t(VENUE.mn, VENUE.en)}</a>
                </>
              )}
            </p>
            {/* Бүртгэл хаалттай үед товч гарахгүй */}
            {info?.is_accepting && (
              <a href="#register" className={`btn btn-primary ${s.cta}`}>{t("Тэмцээнд бүртгүүлэх", "Enter the tournament")}</a>
            )}
          </div>
        </section>

        {info && (
          <dl className={s.facts}>
            <div>
              <dt>{t("Хураамж", "Entry fee")}</dt>
              <dd>{info.fee > 0 ? money(info.fee) : soon}</dd>
            </div>
            <div>
              <dt>{t("Бүртгүүлсэн", "Registered")}</dt>
              <dd>{info.registered}{info.max_players ? ` / ${info.max_players}` : ""}</dd>
            </div>
            <div>
              <dt>{t("Бүртгэл хаагдах", "Registration closes")}</dt>
              <dd>{info.registration_deadline ? dateTime(info.registration_deadline) : soon}</dd>
            </div>
          </dl>
        )}

        <section id="register" className={s.register}>
          {failed ? (
            <p className={s.loading}>{t("Мэдээлэл ачаалж чадсангүй. Хуудсаа дахин ачаална уу.", "Could not load the information. Please reload the page.")}</p>
          ) : info ? (
            <Register info={info} left={left} onChanged={load} />
          ) : (
            <p className={s.loading}>{t("Ачаалж байна...", "Loading...")}</p>
          )}
        </section>

        <section className={s.rules}>
          <h2>{t("Тэмцээний дүрэм", "Tournament rules")}</h2>
          <BaseRules />
          {info && <ExtraRules info={info} />}
        </section>
      </main>

      <footer className={s.footer}>
        <div>
          <strong>{t("Цахирмаа Хавар НҮТББ", "Tsakhirmaa Haru NGO")}</strong>
          <p>
            <a href="tel:85951760">8595-1760</a>
            <a href="mailto:tsakhirmaa.haru@gmail.com">tsakhirmaa.haru@gmail.com</a>
          </p>
        </div>
        <small>
          {t(
            "One Piece Card Game-ийн нэр, лого нь эрх эзэмшигчдийн өмч. ©Eiichiro Oda/Shueisha, Toei Animation, Bandai. Нүүрний зураг: Eiichiro Oda, өнгийг Eschbach Olivier.",
            "The One Piece Card Game name and logo belong to their rights holders. ©Eiichiro Oda/Shueisha, Toei Animation, Bandai. Cover art: Eiichiro Oda, colors by Eschbach Olivier.",
          )}
        </small>
      </footer>
    </>
  );
}

/** Үндсэн дүрэм — тогтмол. Нэмэлт дүрэм, шагналыг /optcg/admin-аас оруулна. */
function BaseRules() {
  const { t } = useLang();
  return (
    <dl className={s.base}>
      <div>
        <dt>{t("Формат", "Format")}</dt>
        <dd>
          <strong>Swiss + Top 4</strong>
          <p>
            {t(
              "Эхлээд Swiss тойргууд тоглоно. Дараа нь эхний 4 байр эзэлсэн тоглогч top cut-д үлдэж, хожигдсон нь хасагдах журмаар үргэлжлүүлнэ.",
              "Swiss rounds come first. The top 4 players then advance to a single-elimination top cut.",
            )}
          </p>
        </dd>
      </div>
      <div>
        <dt>{t("Тоглолт", "Battle")}</dt>
        <dd>
          <strong>Standard battle</strong>
          <p>{t("Бүх тоглолт Standard battle-ийн дүрмээр явагдана.", "All matches follow the Standard battle rules.")}</p>
        </dd>
      </div>
      <div className={s.banned}>
        <dt>{t("Хориотой", "Not allowed")}</dt>
        <dd>
          <strong>{t("Block 1 карт, proxy карт", "Block 1 cards and proxy cards")}</strong>
          <p>
            {t(
              "Багцад Block 1-ийн карт болон хэвлэсэн, хуулбарласан (proxy) карт оруулж болохгүй.",
              "Your deck may not contain Block 1 cards or proxies (printed or copied cards).",
            )}
          </p>
        </dd>
      </div>
    </dl>
  );
}

function ExtraRules({ info }: { info: Info }) {
  const { lang, t } = useLang();
  const mn = info.rules;
  const en = info.rules_en;
  // Мөрийн тоо таарсан үед л англи жагсаалтыг харуулна.
  const requirements =
    lang === "en" && en.requirements.length === mn.requirements.length ? en.requirements : mn.requirements;
  const format = t(mn.format_title, en.format_title);
  const formatSub = t(mn.format_sub, en.format_sub);
  const lead = t(mn.lead, en.lead);
  const hasText = !!(lead || format || formatSub || requirements.length);
  if (!hasText && !mn.prizes.length) return null;
  return (
    <div className={s.extra}>
      {hasText && (
        <div className={s.rulesText}>
          {lead && <p className={s.lead}>{lead}</p>}
          {(format || formatSub) && (
            <p>
              {format && <strong>{format}</strong>} {formatSub}
            </p>
          )}
          {requirements.length > 0 && (
            <ul>
              {requirements.map((r) => (
                <li key={r}>{r}</li>
              ))}
            </ul>
          )}
        </div>
      )}
      {mn.prizes.length > 0 && (
        <div className={s.prizes}>
          <h2>{t("Шагнал", "Prizes")}</h2>
          <ol>
            {mn.prizes.map((p: Prize) => (
              <li key={p.place} value={p.place}>
                <span>{t(`${p.place}-р байр`, ["1st place", "2nd place", "3rd place"][p.place - 1] ?? `${p.place}th place`)}</span>
                <strong>{p.amount > 0 ? money(p.amount) : p.extras.join(", ")}</strong>
                {p.amount > 0 && p.extras.length > 0 && <small>{p.extras.join(", ")}</small>}
              </li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}
