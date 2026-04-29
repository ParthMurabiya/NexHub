from .models import Account

def logged_in_user(request):
    email = request.session.get("user_email")
    user = None

    if email:
        user = Account.objects.filter(email=email).first()

    return {"logged_user": user}
