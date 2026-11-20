import ipaddress


class RealIpMiddleware:
    """Клиентийн жинхэнэ IP-г nginx-ийн тавьдаг `X-Real-IP`-ээс авч REMOTE_ADDR болгоно.

    nginx (deploy/nginx) `X-Real-IP`-г клиентийн илгээсэн утгаар биш, холболтын IP-гаар дарж тавьдаг тул
    хуурах боломжгүй. Харин `X-Forwarded-For`-т клиент өөрөө хуурамч IP бичиж чаддаг — DRF throttle
    түүнд итгэхгүйн тулд REST_FRAMEWORK["NUM_PROXIES"] = 0 (зөвхөн REMOTE_ADDR-ийг ашиглана).
    Backend нь зөвхөн nginx-ээр дамжиж хүрэх боломжтой (docker-compose-д порт нээгдээгүй).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        real = request.META.get("HTTP_X_REAL_IP", "").strip()
        if real:
            try:
                request.META["REMOTE_ADDR"] = str(ipaddress.ip_address(real))
            except ValueError:
                pass
        return self.get_response(request)
