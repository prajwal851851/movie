from rest_framework import serializers
from .models import CustomUser, SiteFeedback

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = ('id', 'email', 'date_joined', 'is_active')
        read_only_fields = ('id', 'date_joined', 'is_active')

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)

    class Meta:
        model = CustomUser
        fields = ('email', 'password')

    def create(self, validated_data):
        user = CustomUser.objects.create_user(
            email=validated_data['email'],
            password=validated_data['password']
        )
        return user

class OTPSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp_code = serializers.CharField(max_length=6)

class ResendOTPSerializer(serializers.Serializer):
    email = serializers.EmailField()

class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()

class ResetPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp_code = serializers.CharField(max_length=6)
    new_password = serializers.CharField(write_only=True)


class SiteFeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model = SiteFeedback
        fields = ('message', 'category', 'rating', 'email', 'page_url')
        extra_kwargs = {
            'category': {'required': False},
            'rating': {'required': False, 'allow_null': True},
            'email': {'required': False, 'allow_blank': True},
            'page_url': {'required': False, 'allow_blank': True},
        }

    def validate_message(self, value):
        text = value.strip()
        if len(text) < 3:
            raise serializers.ValidationError('Say a bit more — at least a few characters.')
        if len(text) > 5000:
            raise serializers.ValidationError('Feedback is too long (max 5000 characters).')
        return text

    def validate_rating(self, value):
        if value is not None and value not in range(1, 6):
            raise serializers.ValidationError('Rating must be between 1 and 5.')
        return value

    def validate_email(self, value):
        return value.strip() if value else ''
