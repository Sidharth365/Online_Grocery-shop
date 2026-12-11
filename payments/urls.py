from django.urls import path

from . import views

app_name = "payments"

urlpatterns = [
    path("start/<str:number>/", views.start, name="start"),
    path("create/<str:number>/", views.create_order, name="create"),
    path("verify/<str:number>/", views.verify, name="verify"),
    path("webhook/", views.webhook, name="webhook"),
    path("support/whatsapp/", views.whatsapp_support, name="whatsapp"),
]
