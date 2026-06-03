from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.conf import settings
from .serializers import (
    RegisterSerializer, OTPSerializer, UserSerializer,
    ResendOTPSerializer, ForgotPasswordSerializer, ResetPasswordSerializer,
    SiteFeedbackSerializer,
)
from .models import CustomUser, SiteFeedback
import threading

def send_async_mail(*args, **kwargs):
    def send_with_logging():
        try:
            recipients = args[3] if len(args) > 3 else kwargs.get('recipient_list', 'unknown')
            print(f"[mail] Sending to: {recipients}", flush=True)
            kwargs['fail_silently'] = False
            result = send_mail(*args, **kwargs)
            print(f"[mail] Sent successfully: {result}", flush=True)
        except Exception as e:
            print(f"[mail] ERROR: {e}", flush=True)
            import traceback
            traceback.print_exc()

    threading.Thread(target=send_with_logging).start()


def _feedback_reply_email(feedback):
    if feedback.user and feedback.user.email:
        return feedback.user.email.strip()
    if feedback.email:
        return feedback.email.strip()
    return None


def _send_feedback_admin_email(feedback):
    recipient = getattr(settings, 'FEEDBACK_RECIPIENT_EMAIL', 'prajwaldhital851@gmail.com')
    reply_to = _feedback_reply_email(feedback)
    sender = feedback.user.email if feedback.user else (feedback.email or 'Anonymous guest')

    context = {
        'title': 'Someone shared feedback',
        'message': 'A new note was submitted on StreamMux. Details are below.',
        'feedback_message': feedback.message,
        'category': feedback.get_category_display(),
        'rating': feedback.rating,
        'sender': sender,
        'reply_email': reply_to,
        'page_url': feedback.page_url or '',
    }
    html_message = render_to_string('emails/feedback_admin_email.html', context)
    plain_message = strip_tags(html_message)

    send_async_mail(
        f'StreamMux feedback — {feedback.get_category_display()}',
        plain_message,
        settings.DEFAULT_FROM_EMAIL if hasattr(settings, 'DEFAULT_FROM_EMAIL') else 'noreply@streammux.digital',
        [recipient],
        html_message=html_message,
    )


def _send_feedback_thankyou_email(feedback):
    to_email = _feedback_reply_email(feedback)
    if not to_email:
        return

    name = ''
    if feedback.user and feedback.user.email:
        name = feedback.user.email.split('@')[0].replace('.', ' ').title()

    context = {
        'title': f'Thanks{" " + name if name else ""}!',
        'message': 'We received your feedback and really appreciate you taking the time.',
        'note': (
            'Our team reads every message and we appreciate your feedback. grab the popcorn and enjoy your next watch on StreamMux!'
        ),
    }
    html_message = render_to_string('emails/feedback_thankyou_email.html', context)
    plain_message = strip_tags(html_message)

    send_async_mail(
        'Thanks for your feedback — StreamMux',
        plain_message,
        settings.DEFAULT_FROM_EMAIL if hasattr(settings, 'DEFAULT_FROM_EMAIL') else 'noreply@streammux.digital',
        [to_email],
        html_message=html_message,
    )

class RegisterView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.save()
            otp = user.generate_otp()
            
            # Send HTML Email
            context = {
                'title': 'Welcome to StreamMux!',
                'message': 'Thank you for joining us. Please use the following verification code to activate your account.',
                'otp': otp
            }
            html_message = render_to_string('emails/otp_email.html', context)
            plain_message = strip_tags(html_message)
            
            send_async_mail(
                'StreamMux - Your OTP Code',
                plain_message,
                settings.DEFAULT_FROM_EMAIL if hasattr(settings, 'DEFAULT_FROM_EMAIL') else 'noreply@streammux.digital',
                [user.email],
                html_message=html_message,
            )
            
            return Response({
                "message": "User registered. Please verify your OTP to activate account.",
                "email": user.email
            }, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class VerifyOTPView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = OTPSerializer(data=request.data)
        if serializer.is_valid():
            try:
                user = CustomUser.objects.get(email=serializer.validated_data['email'])
                if user.verify_otp(serializer.validated_data['otp_code']):
                    refresh = RefreshToken.for_user(user)
                    return Response({
                        "message": "Account activated successfully.",
                        "access": str(refresh.access_token),
                        "refresh": str(refresh),
                        "user": UserSerializer(user).data
                    }, status=status.HTTP_200_OK)
                return Response({"error": "Invalid or expired OTP."}, status=status.HTTP_400_BAD_REQUEST)
            except CustomUser.DoesNotExist:
                return Response({"error": "User not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class ResendOTPView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ResendOTPSerializer(data=request.data)
        if serializer.is_valid():
            try:
                user = CustomUser.objects.get(email=serializer.validated_data['email'])
                if user.is_active:
                    return Response({"message": "Account already active."}, status=status.HTTP_400_BAD_REQUEST)
                
                otp = user.generate_otp()
                
                # Send HTML Email
                context = {
                    'title': 'New Verification Code',
                    'message': 'You requested a new verification code. Please use the following code to activate your account.',
                    'otp': otp
                }
                html_message = render_to_string('emails/otp_email.html', context)
                plain_message = strip_tags(html_message)

                send_async_mail(
                    'StreamMux - Your New OTP Code',
                    plain_message,
                    settings.DEFAULT_FROM_EMAIL if hasattr(settings, 'DEFAULT_FROM_EMAIL') else 'noreply@streammux.digital',
                    [user.email],
                    html_message=html_message,
                )
                return Response({"message": "OTP resent successfully."}, status=status.HTTP_200_OK)
            except CustomUser.DoesNotExist:
                return Response({"error": "User not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        email = request.data.get('email')
        password = request.data.get('password')
        
        try:
            user = CustomUser.objects.get(email=email)
            if not user.is_active:
                return Response({"error": "Account not verified. Please verify OTP first."}, status=status.HTTP_401_UNAUTHORIZED)
            
            if user.check_password(password):
                refresh = RefreshToken.for_user(user)
                return Response({
                    "access": str(refresh.access_token),
                    "refresh": str(refresh),
                    "user": UserSerializer(user).data
                }, status=status.HTTP_200_OK)
            return Response({"error": "Invalid credentials."}, status=status.HTTP_401_UNAUTHORIZED)
        except CustomUser.DoesNotExist:
            return Response({"error": "User not found."}, status=status.HTTP_404_NOT_FOUND)

class ForgotPasswordView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ForgotPasswordSerializer(data=request.data)
        if serializer.is_valid():
            try:
                user = CustomUser.objects.get(email=serializer.validated_data['email'])
                otp = user.generate_otp()
                
                # Send HTML Email
                context = {
                    'title': 'Password Reset Request',
                    'message': 'We received a request to reset your password. Use the following code to proceed. If you did not request this, please ignore this email.',
                    'otp': otp
                }
                html_message = render_to_string('emails/otp_email.html', context)
                plain_message = strip_tags(html_message)

                send_async_mail(
                    'StreamMux - Password Reset OTP',
                    plain_message,
                    settings.DEFAULT_FROM_EMAIL if hasattr(settings, 'DEFAULT_FROM_EMAIL') else 'noreply@streammux.digital',
                    [user.email],
                    html_message=html_message,
                )
                return Response({"message": "Password reset OTP sent."}, status=status.HTTP_200_OK)
            except CustomUser.DoesNotExist:
                # We return 200 even if user doesn't exist for security
                return Response({"message": "If this email exists, a reset code has been sent."}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class ResetPasswordView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ResetPasswordSerializer(data=request.data)
        if serializer.is_valid():
            try:
                user = CustomUser.objects.get(email=serializer.validated_data['email'])
                if user.otp_code == serializer.validated_data['otp_code'] and user.otp_expiry > timezone.now():
                    user.set_password(serializer.validated_data['new_password'])
                    user.is_active = True # Ensure they are active if they reset password
                    user.otp_code = None
                    user.otp_expiry = None
                    user.save()
                    return Response({"message": "Password reset successful."}, status=status.HTTP_200_OK)
                return Response({"error": "Invalid or expired OTP."}, status=status.HTTP_400_BAD_REQUEST)
            except CustomUser.DoesNotExist:
                return Response({"error": "User not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class UserProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserSerializer(request.user)
        return Response(serializer.data)


class SiteFeedbackView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = SiteFeedbackSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        feedback = serializer.save(
            user=request.user if request.user.is_authenticated else None,
        )

        _send_feedback_admin_email(feedback)
        _send_feedback_thankyou_email(feedback)

        return Response(
            {'message': 'Thank you so much! Your feedback was submitted successfully. We truly appreciate you taking the time to share your thoughts—it helps us improve and serve you better.'},
            status=status.HTTP_201_CREATED,
        )


from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.utils.decorators import method_decorator
from django.http import JsonResponse

@method_decorator(ensure_csrf_cookie, name='dispatch')
class GetCSRFToken(APIView):
    permission_classes = [AllowAny]
    
    def get(self, request):
        return JsonResponse({'detail': 'CSRF cookie set'})

