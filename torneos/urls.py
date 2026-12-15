from django.urls import path
from . import views

urlpatterns = [
    path('', views.torneo_lista, name='torneo_lista'),
    path('nuevo/', views.torneo_crear, name='torneo_crear'),
    path('<int:pk>/', views.torneo_detalle, name='torneo_detalle'),
    path('<int:pk>/editar/', views.torneo_editar, name='torneo_editar'),
    path('<int:pk>/cancelar/', views.torneo_cancelar, name='torneo_cancelar'),

    path('<int:pk>/iniciar/', views.torneo_iniciar, name='torneo_iniciar'),
    path('<int:pk>/finalizar/', views.torneo_finalizar, name='torneo_finalizar'),
    
    path('<int:pk>/eliminar/', views.torneo_eliminar, name='torneo_eliminar'),
    path('juegos/', views.juego_lista, name='juego_lista'),
    path('juegos/nuevo/', views.juego_crear, name='juego_crear'),
    path('juegos/<int:pk>/editar/', views.juego_editar, name='juego_editar'),
    path('juegos/<int:pk>/eliminar/', views.juego_eliminar, name='juego_eliminar'),

    path('estadisticas/', views.estadisticas_torneos, name='estadisticas_torneos'),
    path('estadisticas/general/', views.estadisticas_generales, name='estadisticas_generales'),
    path('estadisticas/<int:pk>/', views.estadisticas_torneo, name='estadisticas_torneo'),
]