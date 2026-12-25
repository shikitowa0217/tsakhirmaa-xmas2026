from django.conf import settings
from django.urls import path, re_path

from . import oauth, views

p = f"{settings.URL_PREFIX}api/mcp"

urlpatterns = [
    # Claude-д "/"-гүй хаягийг өгнө; "/"-тэй бичсэн ч ажиллана.
    path(p, views.McpView.as_view(), name="mcp"),
    path(f"{p}/", views.McpView.as_view()),
    path(f"{p}/oauth/register/", oauth.RegisterView.as_view()),
    path(f"{p}/oauth/authorize/", oauth.AuthorizeView.as_view()),
    path(f"{p}/oauth/token/", oauth.TokenView.as_view()),
    # OAuth тохиргоог олох хаягууд. Стандарт нь домэйны үндэс дээр (nginx дамжуулна), нөөц нь API-ийн доор.
    path(f"{p}/.well-known/oauth-protected-resource", oauth.protected_resource),
    path(f"{p}/oauth/.well-known/openid-configuration", oauth.server_metadata),
    re_path(rf"^\.well-known/oauth-protected-resource(/{p}/?)?$", oauth.protected_resource),
    re_path(rf"^\.well-known/oauth-authorization-server(/{p}/oauth)?$", oauth.server_metadata),
]
