from django.db import models


class Event(models.Model):
    name = models.CharField("Нэр", max_length=200)
    slug = models.SlugField(unique=True)
    date = models.DateField("Огноо")
    start_time = models.TimeField("Эхлэх цаг")
    end_time = models.TimeField("Дуусах цаг")
    venue = models.CharField("Байршил", max_length=200)
    address = models.CharField("Дэлгэрэнгүй хаяг", max_length=300, blank=True)
    # Google Maps-ийн «Embed a map» iframe-ийн src (https://www.google.com/maps/embed?pb=...).
    map_embed = models.URLField("Газрын зургийн embed", max_length=1000, blank=True)
    # Зарлагдаагүй үед сайт болон имэйлд «Тун удахгүй» гэж харагдана.
    date_tba = models.BooleanField("Огноо зарлагдаагүй", default=False)
    venue_tba = models.BooleanField("Байршил зарлагдаагүй", default=False)

    class Meta:
        verbose_name = "Арга хэмжээ"
        verbose_name_plural = "Арга хэмжээнүүд"

    def __str__(self):
        return self.name


class ProgramItem(models.Model):
    """Өдөрлөгийн хөтөлбөрийн нэг хэсэг."""

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="program")
    start_time = models.TimeField("Эхлэх")
    end_time = models.TimeField("Дуусах", null=True, blank=True)
    title = models.CharField("Гарчиг", max_length=200)
    description = models.TextField("Тайлбар", blank=True)
    stage = models.CharField("Тайз / Байршил", max_length=100, blank=True)
    is_published = models.BooleanField("Нийтлэх", default=True)

    class Meta:
        ordering = ["start_time", "id"]
        verbose_name = "Хөтөлбөр"
        verbose_name_plural = "Хөтөлбөр"

    def __str__(self):
        return f"{self.start_time:%H:%M} {self.title}"


class FaqItem(models.Model):
    """Landing хуудасны «Асуулт хариулт» хэсэг."""

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="faq")
    question = models.CharField("Асуулт", max_length=300)
    answer = models.TextField("Хариулт")
    position = models.PositiveSmallIntegerField("Дараалал", default=0)
    is_published = models.BooleanField("Нийтлэх", default=True)

    class Meta:
        ordering = ["position", "id"]
        verbose_name = "Асуулт хариулт"
        verbose_name_plural = "Асуулт хариулт"

    def __str__(self):
        return self.question
