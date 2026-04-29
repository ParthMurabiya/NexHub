from django.shortcuts import redirect, render
from .models import *
from django.contrib.auth.hashers import make_password, check_password
from django.core.mail import send_mail
import random
from django.utils import timezone
from datetime import timedelta
from functools import wraps
from django.views.decorators.cache import never_cache
import secrets
from django.contrib.auth import authenticate
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth import get_user_model

from django.contrib.auth.decorators import login_required

User = get_user_model()

def register(request):
    if request.user.is_authenticated:
        return redirect("store:index")
    return render(request, "register.html")


def login_view(request):
    if request.session.get("user_email"):
        return redirect("store:index")
    return render(request, "login.html")

def logout_view(request):
    auth_logout(request)
    return redirect("login:login")

@never_cache
def create_user(request):
    if request.method == "POST":

        name = request.POST.get("name")
        email = request.POST.get("email")
        mobile = request.POST.get("mobile")
        password = request.POST.get("password")

        # 🔎 Check duplicate email
        if User.objects.filter(email=email).exists():
            return render(request, "register.html", {
                "error": "Email already registered."
            })

        # 🔎 Check duplicate mobile
        if User.objects.filter(mobile=mobile).exists():
            return render(request, "register.html", {
                "error": "Mobile number already registered."
            })

        # 🔥 Create user properly (auto password hashing)
        user = User.objects.create_user(
            email=email,
            password=password,
            mobile=mobile,
            name=name,  # optional (instead of custom name field)
        )

        
        user.save()

        return redirect("login:login")

    return redirect("login:register")


@never_cache
def login_user(request):

    # If already logged in → redirect by role
    if request.user.is_authenticated:

        if request.user.is_superuser or request.user.is_staff or hasattr(request.user, "seller"):
            return redirect("store:admin_dashboard")
        else:
            return redirect("store:index")

    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("password")

        user = User.objects.filter(email=email).first()

        # ❌ User not found
        if not user:
            return render(request, "login.html", {
                "error": "Invalid credentials."
            })

        # 🔒 Account locked check
        if user.is_locked:
            if user.locked_at and timezone.now() > user.locked_at + timedelta(minutes=15):
                # Unlock after 15 min
                user.is_locked = False
                user.failed_attempts = 0
                user.locked_at = None
                user.save()
            else:
                return render(request, "login.html", {
                    "error": "Account locked. Try again after 15 minutes."
                })

        # 🔐 Authenticate user
        auth_user = authenticate(request, username=email, password=password)

        if auth_user is not None:
            # ✅ Reset failed attempts
            user.failed_attempts = 0
            user.save()

            # ✅ Login
            auth_login(request, auth_user)

            # 🔥 ROLE-BASED REDIRECT
            if auth_user.is_superuser or auth_user.is_staff or hasattr(auth_user, "seller"):
                return redirect("store:admin_dashboard")
            else:
                return redirect("store:index")

        else:
            # ❌ Wrong password
            user.failed_attempts += 1

            if user.failed_attempts >= 5:
                user.is_locked = True
                user.locked_at = timezone.now()

            user.save()

            return render(request, "login.html", {
                "error": "Invalid credentials."
            })

    return render(request, "login.html")
from django.contrib import messages
from django.utils import timezone
from datetime import timedelta
import random

@login_required(login_url="login:login")
@never_cache
def profile(request):
    user = request.user

    # session flag for verification
    is_verified = request.session.get("email_verified_for_edit", False)

    # ================================
    # 🔁 SEND OTP
    # ================================
    if request.method == "POST" and "send_otp" in request.POST:

        # ⛔ Prevent spam (30 sec cooldown)
        last_otp = EmailVerificationOTP.objects.filter(user=user).last()
        if last_otp and timezone.now() - last_otp.created_at < timedelta(seconds=30):
            messages.warning(request, "Please wait 30 seconds before requesting new OTP ⏳")
            return redirect("login:profile")

        otp = str(random.randint(100000, 999999))

        # delete old OTPs
        EmailVerificationOTP.objects.filter(user=user).delete()

        # create new OTP
        EmailVerificationOTP.objects.create(user=user, otp=otp)

        send_mail(
            "Verify Your Email",
            f"Your OTP is: {otp}",
            "yourgmail@gmail.com",
            [user.email],
            fail_silently=False,
        )

        messages.success(request, "OTP sent to your email 📩")
        return redirect("login:profile")

    # ================================
    # 🔐 VERIFY OTP
    # ================================
    if request.method == "POST" and "verify_otp" in request.POST:
        otp_input = request.POST.get("otp")
        otp_obj = EmailVerificationOTP.objects.filter(user=user).last()

        # ❌ No OTP
        if not otp_obj:
            messages.error(request, "No OTP found ❌")
            return redirect("login:profile")

        # ⏰ Expired (5 min)
        if timezone.now() - otp_obj.created_at > timedelta(minutes=5):
            otp_obj.delete()
            messages.error(request, "OTP expired ⏰ Please request again")
            return redirect("login:profile")

        # ❌ Wrong OTP
        if otp_input != otp_obj.otp:
            messages.error(request, "Invalid OTP ❌")
            return redirect("login:profile")

        # ✅ Correct OTP
        request.session["email_verified_for_edit"] = True
        otp_obj.delete()

        messages.success(request, "Email verified ✅ Now you can edit profile")
        return redirect("login:profile")

    # ================================
    # ✅ SAVE PROFILE
    # ================================
    if request.method == "POST" and "save_profile" in request.POST:

        if not is_verified:
            messages.error(request, "Please verify email first 🔐")
            return redirect("login:profile")

        name = request.POST.get("name")
        mobile = request.POST.get("mobile")

        # update fields
        user.name = name

        # only allow mobile if not already set
        if not user.mobile and mobile:
            user.mobile = mobile

        # profile completion logic
        user.is_profile_complete = bool(user.name and user.mobile)

        user.save()

        # 🔄 reset verification session after save
        request.session["email_verified_for_edit"] = False

        messages.success(request, "Profile updated successfully ✅")
        return redirect("login:profile")

    # ================================
    # 🎯 GET REQUEST
    # ================================
    return render(request, "profile.html", {
        "user": user,
        "is_verified": is_verified
    })
# def profile(request):
#     if not request.session.get("user_email"):
#         return redirect("login:login")
#     return render(request, "profile.html")

@never_cache
def reset_password(request):
    if request.method == 'POST':
        email = request.POST.get('email')

        try:
            user = User.objects.get(email=email)

            # 🔐 Generate secure OTP
            otp = secrets.randbelow(900000) + 100000

            # 🗑 Delete old OTPs
            PasswordResetOTP.objects.filter(user=user).delete()

            PasswordResetOTP.objects.create(user=user, otp=str(otp))

            send_mail(
                'Your OTP for Password Reset',
                f'Your OTP is: {otp}',
                'yourgmail@gmail.com',
                [email],
                fail_silently=False,
            )

            request.session['reset_user'] = user.id
            return redirect('login:verify_otp')

        except User.DoesNotExist:
            return render(request, 'reset.html', {
                'error': 'Email not registered'
            })

    return render(request, 'reset.html')
@never_cache
def verify_otp(request):
    user_id = request.session.get('reset_user')

    if not user_id:
        return redirect('login:reset_password')

    user = User.objects.get(id=user_id)

    if request.method == 'POST':

        # 🔁 RESEND OTP
        if "resend_otp" in request.POST:

            last_otp = PasswordResetOTP.objects.filter(user=user).last()

            if last_otp and timezone.now() - last_otp.created_at < timedelta(seconds=30):
                return render(request, 'verify_otp.html', {
                    'error': 'Please wait 30 seconds before resending OTP.'
                })

            PasswordResetOTP.objects.filter(user=user).delete()

            otp = secrets.randbelow(900000) + 100000

            PasswordResetOTP.objects.create(user=user, otp=str(otp))

            send_mail(
                'Your New OTP',
                f'Your new OTP is: {otp}',
                'yourgmail@gmail.com',
                [user.email],
                fail_silently=False,
            )

            return render(request, 'verify_otp.html', {
                'message': 'New OTP sent successfully.'
            })

        # 🔐 VERIFY OTP
        otp_input = request.POST.get('otp')
        otp_obj = PasswordResetOTP.objects.filter(user=user).last()

        if not otp_obj:
            return redirect('login:reset_password')

        # 🚫 Max 5 Attempts
        if otp_obj.attempts >= 5:
            otp_obj.delete()
            request.session.flush()
            return render(request, 'verify_otp.html', {
                'error': 'Too many attempts. Please reset again.'
            })

        # ⏰ Expiry (5 minutes)
        if timezone.now() - otp_obj.created_at > timedelta(minutes=5):
            return render(request, 'verify_otp.html', {
                'error': 'OTP expired. Please resend.'
            })

        # ❌ WRONG OTP
        if otp_input != otp_obj.otp:
            otp_obj.attempts += 1
            otp_obj.save()

            return render(request, 'verify_otp.html', {
                'error': 'Invalid OTP.'
            })

        # ✅ CORRECT OTP
        otp_obj.delete()
        request.session['otp_verified'] = True
        return redirect('login:set_new_password')

    return render(request, 'verify_otp.html')

@never_cache
def set_new_password(request):
    user_id = request.session.get('reset_user')
    otp_verified = request.session.get('otp_verified')

    if not user_id or not otp_verified:
        request.session.flush()
        return redirect('login:reset_password')

    user = User.objects.get(id=user_id)

    if request.method == 'POST':
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')

        # 🔹 Match Check
        if password != confirm_password:
            return render(request, 'set_new_password.html', {
                'error': 'Passwords do not match.'
            })

        # 🔹 Not Same As Old
        if user.check_password(password):
            return render(request, 'set_new_password.html', {
                'error': 'New password cannot be same as old password.'
            })

        # 🔥 Proper Django Way
        user.set_password(password)
        user.save()

        # Cleanup
        PasswordResetOTP.objects.filter(user=user).delete()
        request.session.flush()

        return redirect('login:login')

    return render(request, 'set_new_password.html')

from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from login.models import Account

@login_required
def complete_profile(request):
    user = request.user  # Account instance

    if request.method == "POST":
        # Update mobile only if not set
        if not user.mobile:
            mobile = request.POST.get("mobile")
            if mobile:
                user.mobile = mobile

        # Update name and email
        user.name = request.POST.get("name")
        user.email = request.POST.get("email")
        
        if user.name and user.mobile:
            user.is_profile_complete = True
        else:
            user.is_profile_complete = False

        user.save()

        messages.success(request, "Profile updated successfully!")
        return redirect("complete_profile")  # reload page

    return render(request, "profile.html", {"user": user})

def home(request):
    show_profile_msg = False

    if request.user.is_authenticated:
        user = request.user

        if user.is_google_user and not user.is_profile_complete:
            show_profile_msg = True

    return render(request, "index.html", {
        "show_profile_msg": show_profile_msg
    })