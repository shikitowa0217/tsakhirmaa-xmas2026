import { redirect } from "next/navigation";

// Хуучин хаяг — «Санхүү» хуудсанд нэгтгэсэн.
export default function Page() {
  redirect("/admin/finance");
}
