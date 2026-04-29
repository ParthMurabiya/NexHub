AUTH_USER_MODEL = 'login.Account'
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = 'murabiyaparth@gmail.com'
EMAIL_HOST_PASSWORD = 'bkdzbykfefhiggly'   # <-- App Password here
SESSION_COOKIE_AGE = 60 * 60 * 24 * 7       # 10 minutes
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False  
CACHE_CONTROL_PRIVATE = True
# prevents js to steal cookie
SESSION_COOKIE_HTTPONLY = True
# SESSION_COOKIE_SAMESITE = 'Lax'
AUTH_USER_MODEL = 'login.Account'

#login url

LOGIN_URL = "login:login"
LOGIN_REDIRECT_URL = "store:index"
LOGOUT_REDIRECT_URL = "login:login"


# ✅ Custom user (no username)
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_SIGNUP_FIELDS = ['email*']

# ✅ Login using email only
ACCOUNT_LOGIN_METHODS = {'email'}

# ✅ Signup fields (ONLY email required)
ACCOUNT_SIGNUP_FIELDS = ['email*']

# ✅ Social login
SOCIALACCOUNT_LOGIN_ON_GET = True
SOCIALACCOUNT_AUTO_SIGNUP = True

# ✅ Use your custom adapter
SOCIALACCOUNT_ADAPTER = 'login.adapter.CustomSocialAccountAdapter'

# ✅ Redirect
LOGIN_REDIRECT_URL = '/'