from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from civic import views
from civic.auth_views import LoginView, RegisterView
# from civic.graphql_view import BaladiyaGraphQLView   # étape 10
# from civic.schema import schema                      # étape 10

router = DefaultRouter()
router.register("municipalities", views.MunicipalityViewSet)
router.register("proposals", views.ProposalViewSet)
router.register("projects", views.PublicWorksProjectViewSet)
router.register("tranches", views.BudgetTrancheViewSet)
router.register("telemetry", views.ProgressReadingViewSet)
router.register("anomalies", views.AnomalyEventViewSet)
router.register("zk-receipts", views.ZKReceiptViewSet)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/register/", RegisterView.as_view()),
    path("api/auth/login/", LoginView.as_view()),
    path("api/auth/refresh/", TokenRefreshView.as_view()),
    path("api/v1/darja-intent/", views.DarjaIntentView.as_view()),
    path("api/v1/", include(router.urls)),
    # path("graphql/", BaladiyaGraphQLView.as_view(schema=schema)),   # étape 10
]
