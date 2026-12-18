import type { ContestRules } from "./api";

/** Косплей тэмцээний URL нэр (backend apps/contest/models.py COSPLAY_SLUG). */
export const COSPLAY_SLUG = "cosplay";

/**
 * Косплей тэмцээний удирдамж — кодонд тогтмол бичсэн, админ панелаас өөрчлөгдөхгүй. Текстийг эндээс засна.
 * Текстэд **тод** бичиж болно. Бүлгийн болон нийт оноог мөрүүдийн нийлбэрээс тооцно.
 * Хураамж, хугацаа, багийн тоо, материалын файлууд бүртгэлтэй холбоотой тул админы тохиргооноос ирнэ.
 */
export const COSPLAY_RULES: ContestRules = {
  lead:
    "Зул сар, шинэ оны баярыг тохиолдуулан **КОСПЛЭЙ** уран бүтээлчдэд багаар хамтран нэгэн бүтээл туурвих, ур чадвараа сорих, чөлөөт цагаа бүтээлчээр өнгөрүүлэх боломж олгох тэмцээн.",
  audience:
    "Косплэй, анимэ, дүрслэх болон тайзны урлагт дуртай уран бүтээлч, шинэ сонирхогч хэн бүхэнд нээлттэй.",
  format_title: "Нэг шаттай",
  format_sub: "тайзны үзүүлбэр",
  requirements: [
    "Хувцас хэрэглэлийн **60-аас дээш хувийг** гараар урласан байна.",
    "Дүр нь заавал олон нийтэд хүрсэн **албан ёсны дүр** байна.",
    "Уран бүтээлийн сэдэв **чөлөөтэй**.",
    "Дэлгэцийн хэмжээ: **Урт 8м, Өндөр 5м**",
  ],
  criteria: [
    {
      title: "Хувцас",
      items: [
        {
          name: "Эх дүртэй төстэй байдал",
          description: "Хувцас, үс, нүүр будалт, хэрэгсэл нь эх дүртэйгээ хэр ижил байгаа",
          points: 15,
        },
        {
          name: "Хийц ба нарийн деталь",
          description: "Оёдол, будалт, материал зэрэг хийцийн чанар, жижиг деталийн нямбай байдал",
          points: 15,
        },
        {
          name: "Бүрэн гүйцэд байдал",
          description: "Дүрийн бүх хэсэг (хувцас, хиймэл үс, нүүр будалт, хэрэгсэл) бүрэн хийгдсэн эсэх",
          points: 10,
        },
        {
          name: "Бат бөх ба хөдөлгөөнд тохирох байдал",
          description: "Хувцас үзүүлбэрийн туршид эвдрэлгүй тэсэж, хөдөлгөөнд саад болохгүй байгаа эсэх",
          points: 10,
        },
      ],
    },
    {
      title: "ҮЗҮҮЛБЭР",
      items: [
        {
          name: "Бэлтгэл ба гүйцэтгэл",
          description: "Сайн бэлтгэсэн, тайзан дээр цэгцтэй, алдаагүй гүйцэтгэсэн байдал",
          points: 15,
        },
        {
          name: "Зохиол ба түүнийг хэрэгжүүлсэн байдал",
          description: "Зохиол тодорхой эсэх, түүнийхээ дагуу тоглосон эсэх",
          points: 10,
        },
        {
          name: "Багийн уялдаа ба жүжиглэлт",
          description: "Гишүүдийн хоорондын уялдаа, бие биедээ хариу үйлдэл үзүүлэх, дүрдээ орж жүжиглэх ур чадвар",
          points: 15,
        },
        {
          name: "Шинэлэг санаа",
          description: "Бүтээлч, өвөрмөц, үзэгчдийн анхаарлыг татсан санаа",
          points: 10,
        },
      ],
    },
  ],
  scoring_note:
    "Нийт шүүгчдийн өгсөн онооны дунджаар эцсийн оноо гарна. Хэрэв хоёр баг тэнцвэл Б хэсгийн (үзүүлбэрийн) оноогоор байрыг шалгаруулна.",
  prizes: [
    { place: 1, amount: 1800000, extras: ["Цом", "Өргөмжлөл"] },
    { place: 2, amount: 1300000, extras: ["Өргөмжлөл"] },
    { place: 3, amount: 900000, extras: ["Өргөмжлөл"] },
  ],
  prize_note: "Шагналт байр багаар тооцогдоно.",
  organizer: "Цахирмаа Хавар НҮТББ",
};

/** Англи орчуулга. Дээрх монголыг өөрчилбөл энд мөн засна (оноо, мөнгөн дүн нь монголоос авагдана). */
export const COSPLAY_RULES_EN: ContestRules = {
  lead:
    "To celebrate Christmas and the New Year, this contest gives **COSPLAY** creators a chance to make something together as a team, put their skills to the test and spend their free time creatively.",
  audience:
    "Open to everyone who loves cosplay, anime, visual arts and the performing arts — experienced creators and newcomers alike.",
  format_title: "Single round",
  format_sub: "stage performance",
  requirements: [
    "**At least 60%** of the costume and props must be handmade.",
    "Each character must be an **official, publicly released character**.",
    "The theme is **open**.",
    "Screen size: **8 m long, 5 m high**",
  ],
  criteria: [
    {
      title: "Costume",
      items: [
        {
          name: "Likeness to the original character",
          description: "How closely the costume, hair, makeup and props match the original character",
          points: 15,
        },
        {
          name: "Craftsmanship and fine detail",
          description: "Quality of the sewing, painting and materials, and the neatness of small details",
          points: 15,
        },
        {
          name: "Completeness",
          description: "Whether every part of the character (costume, wig, makeup, props) is fully finished",
          points: 10,
        },
        {
          name: "Durability and ease of movement",
          description: "Whether the costume holds up throughout the performance without restricting movement",
          points: 10,
        },
      ],
    },
    {
      title: "PERFORMANCE",
      items: [
        {
          name: "Preparation and execution",
          description: "How well rehearsed, organized and free of mistakes the performance is on stage",
          points: 15,
        },
        {
          name: "Script and its realization",
          description: "Whether the script is clear and the performance follows it",
          points: 10,
        },
        {
          name: "Teamwork and acting",
          description: "Coordination between members, how they respond to each other, and how well they act in character",
          points: 15,
        },
        {
          name: "Originality",
          description: "Creative, distinctive ideas that capture the audience's attention",
          points: 10,
        },
      ],
    },
  ],
  scoring_note:
    "The final score is the average of the scores given by all judges. If two teams are tied, the score in section B (performance) decides the ranking.",
  prizes: [
    { place: 1, amount: 1800000, extras: ["Trophy", "Certificate"] },
    { place: 2, amount: 1300000, extras: ["Certificate"] },
    { place: 3, amount: 900000, extras: ["Certificate"] },
  ],
  prize_note: "Prizes are awarded per team.",
  organizer: "Tsakhirmaa Haru NGO",
};
