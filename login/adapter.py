from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.shortcuts import redirect

class CustomSocialAccountAdapter(DefaultSocialAccountAdapter):

    def is_open_for_signup(self, request, sociallogin):
        return True

    def populate_user(self, request, sociallogin, data):
        user = super().populate_user(request, sociallogin, data)

        user.email = data.get('email')
        user.name = data.get('name', '')

        return user

    def get_login_redirect_url(self, request):
        user = request.user

        # 👉 If mobile not filled → redirect to complete profile
        if not user.mobile:
            return '/complete-profile/'

        return '/'