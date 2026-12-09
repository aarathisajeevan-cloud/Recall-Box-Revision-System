from django.urls import path

from . import views

urlpatterns = [
    path('summary/', views.dashboard_summary, name='dashboard_summary'),
    path('performance/', views.dashboard_performance, name='dashboard_performance'),
]
