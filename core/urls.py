from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("contact/", views.contact_page, name="contact"),
    path("newsletter/subscribe/", views.newsletter_subscribe, name="newsletter"),
    path("contact/send/", views.contact, name="contact_send"),
]
