from django.contrib.auth import authenticate
from rest_framework import serializers

from .models import AccessRequest, AdvisorProfile, User


class UserReferenceSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    display_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = ("id", "display_name", "role")


class CurrentUserSerializer(UserReferenceSerializer):
    username = serializers.CharField(read_only=True)
    email = serializers.EmailField(read_only=True)

    class Meta(UserReferenceSerializer.Meta):
        fields = UserReferenceSerializer.Meta.fields + ("username", "email")


class OwnProfileSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    display_name = serializers.CharField(read_only=True)
    phone = serializers.CharField(source="advisor_profile.phone", required=False, allow_blank=True, max_length=32, default="")
    license_number = serializers.CharField(source="advisor_profile.license_number", required=False, allow_blank=True, max_length=80, default="")

    class Meta:
        model = User
        fields = ("id", "username", "role", "display_name", "first_name", "last_name", "email", "phone", "license_number")
        read_only_fields = ("id", "username", "role", "display_name")

    def validate_email(self, email):
        if email and User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError("Este correo ya está asociado a otra cuenta.")
        return email

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["phone"] = data.get("phone") or ""
        data["license_number"] = data.get("license_number") or ""
        return data

    def update(self, instance, validated_data):
        profile_data = validated_data.pop("advisor_profile", {})
        instance = super().update(instance, validated_data)
        if profile_data:
            AdvisorProfile.objects.update_or_create(user=instance, defaults=profile_data)
        return instance


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(trim_whitespace=False, write_only=True)

    def validate(self, attrs):
        identifier = attrs["username"].strip()
        username = identifier
        if "@" in identifier:
            username = User.objects.filter(email__iexact=identifier).values_list("username", flat=True).first() or identifier
        user = authenticate(username=username, password=attrs["password"])
        if not user or not user.is_active:
            raise serializers.ValidationError("Credenciales inválidas.")
        attrs["user"] = user
        return attrs


class UserAdminSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    display_name = serializers.CharField(read_only=True)
    password = serializers.CharField(write_only=True, required=False, min_length=12)
    profile = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id", "username", "display_name", "first_name", "last_name", "email", "role", "is_active", "password", "profile")

    def get_profile(self, user):
        try:
            return {"phone": user.advisor_profile.phone, "license_number": user.advisor_profile.license_number, "active": user.advisor_profile.active}
        except AdvisorProfile.DoesNotExist:
            return None

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        user = User(**validated_data)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save()
        if user.role == User.Role.ADVISOR:
            AdvisorProfile.objects.get_or_create(user=user)
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        if password:
            instance.set_password(password)
        instance.save()
        if instance.role == User.Role.ADVISOR:
            AdvisorProfile.objects.get_or_create(user=instance)
        return instance


class PublicAccessRequestSerializer(serializers.ModelSerializer):
    privacy_accepted = serializers.BooleanField()

    class Meta:
        model = AccessRequest
        fields = ("name", "email", "phone", "requested_role", "comments", "privacy_accepted")

    def validate_privacy_accepted(self, value):
        if not value:
            raise serializers.ValidationError("Debes aceptar el aviso de privacidad.")
        return value


class AccessRequestSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(source="public_id", read_only=True)
    reviewed_by = UserReferenceSerializer(read_only=True)

    class Meta:
        model = AccessRequest
        fields = ("id", "name", "email", "phone", "requested_role", "comments", "status", "reviewed_at", "reviewed_by", "created_at", "updated_at")
        read_only_fields = fields
