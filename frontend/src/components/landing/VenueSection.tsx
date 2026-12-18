import T from "@/components/T";
import { localizeEvent } from "@/lib/event";
import { getEvent } from "@/lib/eventServer";
import s from "./Section.module.css";
import v from "./VenueSection.module.css";

const Pin = () => (
  <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="2"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M12 21s-7-6.2-7-11.5a7 7 0 0114 0C19 14.8 12 21 12 21z" />
    <circle cx="12" cy="9.5" r="2.5" />
  </svg>
);

export default async function VenueSection() {
  const event = await getEvent();
  const en = localizeEvent(event, "en");
  const { map } = event;
  return (
    <section id="venue" className={`${s.section} ${v.section}`} aria-labelledby="venue-title">
      <span className={s.eyebrow}><T mn="Байршил" en="Location" /></span>
      <h2 id="venue-title" className={`${s.title} ${v.title}`}>
        <T mn={event.venue} en={en.venue} />
      </h2>

      {event.venueTBA ? (
        <p className={v.address}><T mn="Өдөрлөг болох газрыг удахгүй зарлана." en="The location will be announced soon." /></p>
      ) : (
        <>
          {event.address && (
            <p className={v.address}>
              <Pin />
              <T mn={event.address} en={en.address} />
            </p>
          )}

          {/* Газрын зураг зөвхөн харагдана (хөдөлгөх/томруулах боломжгүй); дарахад Google Maps нээгдэнэ. */}
          {map && (
            <>
              <a href={map.link} target="_blank" rel="noopener noreferrer" className={v.map} aria-label="Google Maps">
                <iframe
                  src={map.embed}
                  title="Google Maps"
                  loading="lazy"
                  referrerPolicy="strict-origin-when-cross-origin"
                  tabIndex={-1}
                  aria-hidden="true"
                />
              </a>

              <a href={map.link} target="_blank" rel="noopener noreferrer" className={`btn btn-ghost ${v.button}`}>
                <Pin />
                <T mn="Google Maps-д нээх" en="Open in Google Maps" />
              </a>
            </>
          )}
        </>
      )}
    </section>
  );
}
