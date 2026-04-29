from allauth.socialaccount.signals import social_account_added, social_account_updated
from django.dispatch import receiver
from django.contrib.auth import get_user_model

User = get_user_model()

@receiver(social_account_added)
@receiver(social_account_updated)
def google_user_handler(request, sociallogin, **kwargs):
    user = sociallogin.user

    # ✅ Mark as Google user
    user.is_google_user = True

    # ✅ Check profile completion
    if user.name and user.mobile:
        user.is_profile_complete = True
    else:
        user.is_profile_complete = False

    user.save()