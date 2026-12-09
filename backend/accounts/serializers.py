import re
from django.contrib.auth import authenticate, get_user_model
from django.db import transaction
from rest_framework import serializers

from .models import UserProfile

User = get_user_model()

USERNAME_REGEX = re.compile(r'^[a-zA-Z0-9_.-]+$')


def serialize_user(user):
    """Return a consistent user dictionary for auth and profile responses."""
    profile, _ = UserProfile.objects.get_or_create(
        user=user,
        defaults={'full_name': user.get_full_name().strip() or user.username},
    )
    return {
        'user_id': user.id,
        'username': user.username,
        'email': user.email,
        'full_name': profile.full_name or user.get_full_name().strip() or user.username,
        'theme': profile.theme,
        'reminders_enabled': profile.reminders_enabled,
        'is_staff': user.is_staff,
        'created_at': user.date_joined,
    }


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(write_only=True, min_length=8)
    full_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default='')

    def validate_username(self, value):
        username = value.strip()
        if len(username) < 3:
            raise serializers.ValidationError('Username must contain at least 3 characters.')
        if not USERNAME_REGEX.match(username):
            raise serializers.ValidationError(
                'Username may only contain letters, numbers, underscores, dots, and hyphens.'
            )
        if User.objects.filter(username__iexact=username).exists():
            raise serializers.ValidationError('This username is already taken.')
        return username

    def validate_email(self, value):
        email = value.strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError('An account with this email already exists.')
        return email

    def validate_full_name(self, value):
        return value.strip()

    @transaction.atomic
    def create(self, validated_data):
        username = validated_data['username']
        email = validated_data['email']
        password = validated_data['password']
        full_name = validated_data.get('full_name') or username

        user = User.objects.create_user(
            username=username,
            email=email,
            password=password,
            first_name=full_name[:150],
        )
        profile, _ = UserProfile.objects.get_or_create(user=user)
        profile.full_name = full_name
        profile.save()
        return user


class LoginSerializer(serializers.Serializer):
    identifier = serializers.CharField(required=False, allow_blank=False)
    username = serializers.CharField(required=False, allow_blank=False)
    email = serializers.EmailField(required=False, allow_blank=False)
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        raw_identifier = (
            attrs.get('identifier')
            or attrs.get('username')
            or attrs.get('email')
            or ''
        ).strip()
        password = attrs.get('password') or ''

        if not raw_identifier:
            raise serializers.ValidationError({'identifier': 'Username or email is required.'})

        user_obj = (
            User.objects.filter(username__iexact=raw_identifier).first()
            or User.objects.filter(email__iexact=raw_identifier).first()
        )
        if not user_obj:
            raise serializers.ValidationError({'non_field_errors': ['Invalid username/email or password.']})

        user = authenticate(username=user_obj.username, password=password)
        if not user:
            raise serializers.ValidationError({'non_field_errors': ['Invalid username/email or password.']})
        if not user.is_active:
            raise serializers.ValidationError({'non_field_errors': ['This account is disabled.']})

        attrs['user'] = user
        return attrs


class UserProfileUpdateSerializer(serializers.Serializer):
    full_name = serializers.CharField(max_length=150, required=False)
    username = serializers.CharField(max_length=150, required=False)
    email = serializers.EmailField(max_length=254, required=False)
    theme = serializers.ChoiceField(choices=['light', 'dark', 'system'], required=False)
    reminders_enabled = serializers.BooleanField(required=False)

    def validate_username(self, value):
        username = value.strip()
        if len(username) < 3:
            raise serializers.ValidationError('Username must contain at least 3 characters.')
        if not USERNAME_REGEX.match(username):
            raise serializers.ValidationError(
                'Username may only contain letters, numbers, underscores, dots, and hyphens.'
            )
        user = self.context['user']
        if User.objects.filter(username__iexact=username).exclude(pk=user.pk).exists():
            raise serializers.ValidationError('This username is already taken.')
        return username

    def validate_email(self, value):
        email = value.strip().lower()
        user = self.context['user']
        if User.objects.filter(email__iexact=email).exclude(pk=user.pk).exists():
            raise serializers.ValidationError('This email address is already in use.')
        return email

    def validate_full_name(self, value):
        full_name = value.strip()
        if len(full_name) < 2:
            raise serializers.ValidationError('Full Name must contain at least 2 characters.')
        return full_name

    @transaction.atomic
    def save(self):
        user = self.context['user']
        profile, _ = UserProfile.objects.get_or_create(user=user)
        data = self.validated_data

        user_dirty = False
        if 'username' in data:
            user.username = data['username']
            user_dirty = True
        if 'email' in data:
            user.email = data['email']
            user_dirty = True
        if 'full_name' in data:
            profile.full_name = data['full_name']
            user.first_name = data['full_name'][:150]
            user_dirty = True
        if user_dirty:
            user.save()

        if 'theme' in data:
            profile.theme = data['theme']
        if 'reminders_enabled' in data:
            profile.reminders_enabled = data['reminders_enabled']
        profile.save()
        return user


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True)

    def validate_current_password(self, value):
        user = self.context['user']
        if not user.check_password(value):
            raise serializers.ValidationError('Current password is incorrect.')
        return value

    def validate(self, attrs):
        if attrs['new_password'] != attrs['confirm_password']:
            raise serializers.ValidationError({'confirm_password': 'New passwords do not match.'})
        if attrs['current_password'] == attrs['new_password']:
            raise serializers.ValidationError({'new_password': 'New password must differ from current password.'})
        return attrs
