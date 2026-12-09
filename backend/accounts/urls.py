from django.urls import path

from . import views

urlpatterns = [
    path('register/', views.register_view, name='auth_register'),
    path('login/', views.login_view, name='auth_login'),
    path('logout/', views.logout_view, name='auth_logout'),
    path('profile/', views.profile_view, name='auth_profile'),
    path('change-password/', views.change_password_view, name='auth_change_password'),
]
