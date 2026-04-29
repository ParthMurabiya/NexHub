from django.urls import path
from .views import *

app_name = "login"   # ⭐ important

urlpatterns = [
    path("register/",register, name="register"),
    path("create/", create_user, name="create"),
    path("login-user/", login_user, name="login_user"),
    path("", login_view, name="login"),
    path("logout/", logout_view, name="logout"),
    path("profile/", profile, name="profile"),
    path('reset/', reset_password, name='reset_password'),
    path('verify-otp/', verify_otp, name='verify_otp'),
    
    path('set-password/', set_new_password, name='set_new_password'),

   

]
